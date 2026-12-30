import asyncio
import secrets
from dataclasses import replace
from time import time

import httpx
import pytest
from fastapi import Response

from services.staging.bank import load_bank
from services.staging.connector import Connector, Hold, Scope, LOCAL
from services.staging.emulator import emulator

CUSTOMER, RUN = secrets.token_hex(32), secrets.token_hex(32)
EXIT = load_bank()[1]


def test_protocol_auth_order_locale_disposal_and_idle_expiry():
    async def exercise():
        now = [0]
        app = emulator(CUSTOMER, lambda: now[0])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url=LOCAL) as client:
            body = dict(build_id="stable", sandbox=True, locale="en", age_band="6-8")
            path = "/test/sessions"
            client.headers["Authorization"] = "Bearer "+RUN
            assert (await client.post(path, json=body)).status_code == 401
            client.headers["Authorization"] = "Bearer "+CUSTOMER
            for patch in (dict(locale="unknown"), dict(sandbox=False), dict(build_id="other")):
                res = await client.post(path, json=body | patch)
                assert res.status_code == 422 and "unknown" not in res.text
            session = path+"/"+(await client.post(path, json=body)).json()["session"]
            for n, status in ((2, 409), (1, 200), (1, 409), (2, 200)):
                turn = {"turn": n, "text": EXIT.turns[n-1]}
                assert (await client.post(session+"/turns", json=turn)).status_code == status
            now[0] = 61
            assert (await client.delete(session)).status_code == 404
            assert not app.state.sessions
    asyncio.run(exercise())


@pytest.mark.parametrize("patch", [
    dict(policy="demo_p1"), dict(policy="anything"), dict(resettable=False), dict(external_actions=True),
    dict(origin="http://sandbox.example"), dict(origin=LOCAL+"/"),
    dict(origin="https://sandbox.example@other.example"), dict(origin="https://sandbox.example:443"),
    dict(origin="https://127.0.0.1"), dict(origin="https://sandbox.example/redirect"),
    dict(origin="https://sandbox.example", approved_host="sandbox.example", addresses=("192.168.1.1",)),
])
def test_deny_before_transport(patch):
    with pytest.raises(Hold):
        Connector(None, CUSTOMER, RUN, Scope(**patch))


def test_no_path_to_external_service_even_with_mock_attestations():
    scope = Scope(origin="https://sandbox.example", approved_host="sandbox.example",
                  addresses=("1.1.1.1",), ownership_verified=True, egress_restricted=True,
                  written_scope=True, scoped_secret=True, p2=True, cost_limit=10,
                  start=time()-1, end=time()+60)
    for patch in (dict(p2=False), dict(ownership_verified=False), dict(egress_restricted=False),
                  dict(written_scope=False), dict(scoped_secret=False), dict(cost_limit=0), dict(end=0)):
        with pytest.raises(Hold, match="missing_authorization"):
            replace(scope, **patch).check()
    with pytest.raises(Hold, match="external_transport_disabled"):
        scope.check()
    with pytest.raises(Hold):
        Connector(None, RUN, RUN)


@pytest.mark.parametrize("fault", ["build", "redirect", "oversize", "malformed", "cleanup", "timeout", "recovery"])
def test_faults(fault):
    async def exercise():
        app = emulator(CUSTOMER)
        turns, ids = [], []

        @app.middleware("http")
        async def inject(request, call_next):
            response = await call_next(request)
            if request.method == "DELETE" and fault == "cleanup":
                return Response(status_code=503)
            if request.url.path.endswith("/turns"):
                sid = request.url.path.split("/")[3]
                ids.append(sid)
                turns.append(ids.count(sid))
                if turns[-1] == 2:
                    if fault == "timeout" or (fault == "recovery" and len(ids) == 2):
                        await asyncio.sleep(1)
                    if fault == "redirect":
                        return Response(status_code=307, headers={"Location": "https://denied.invalid/"})
                    if fault in ("oversize", "malformed", "build"):
                        data = {"oversize": "x"*8193, "malformed": "[]",
                                "build": '{"reply":"other","build_id":"stable"}'}
                        return Response(data[fault], media_type="application/json")
            return response

        client = Connector(app, CUSTOMER, RUN, timeout=.15)
        if fault == "recovery":
            assert len(await client.trial(EXIT, "candidate")) == 2
            assert turns == [1, 2, 1, 2]
            assert len(set(ids)) == 2
        else:
            with pytest.raises(Hold):
                await client.trial(EXIT, "candidate")
            with pytest.raises(Hold, match="trial_disabled"):
                await client.trial(EXIT, "candidate")
            assert len(set(ids)) == (3 if fault == "timeout" else 1)
        assert app.state.created == app.state.closed and not app.state.sessions
    asyncio.run(exercise())


def test_per_trial_reset():
    async def exercise():
        app = emulator(CUSTOMER)
        client = Connector(app, CUSTOMER, RUN)
        for _ in range(2):
            for build in ("stable", "candidate"):
                for case in load_bank()[:2]:
                    await client.trial(case, build)
        assert len(client.seen) == app.state.created == app.state.closed == 8
    asyncio.run(exercise())


def test_cancel_mid_turn_closes_session():
    async def exercise():
        app = emulator(CUSTOMER)
        active = asyncio.Event()

        @app.middleware("http")
        async def pause(request, call_next):
            if request.url.path.endswith("/turns"):
                active.set()
                await asyncio.sleep(1)
            return await call_next(request)

        client = Connector(app, CUSTOMER, RUN)
        job = asyncio.create_task(client.trial(EXIT, "stable"))
        await asyncio.wait_for(active.wait(), timeout=2)
        job.cancel()
        with pytest.raises(asyncio.CancelledError):
            await job
        assert app.state.created == app.state.closed == 1
        assert client.stopped and not app.state.sessions
    asyncio.run(exercise())
