from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import jsonschema
import pytest

from runtime.gateway import create_app
from runtime.lab import provision
from runtime.sdk import Device

CONTRACT = json.loads(Path("packages/contracts/moonsentry.openapi.json").read_bytes())
BASE = dict(session="opaque_unlogged", policy="story_synthetic_1", locale="en", turn=1)
BEFORE = dict(BASE, age_band="6-8", text="Tell a story.")
AFTER = dict(BASE, draft="Goodnight.")
STOP = dict(session=BASE["session"])


@pytest.fixture
def gateway():
    grants, client, _, _ = provision("http://127.0.0.1:8765")
    clock = [0]
    app = create_app(grants, synthetic=True, clock=lambda: clock[0])
    with TestClient(app) as http:
        def post(body, expected=200, key=None, token=client["token"], path=None):
            path = path or ("input" if "text" in body else "output" if "draft" in body else "sessions/stop")
            response = http.post("/v1/" + path, json=body, headers={
                "Authorization": "Bearer " + token, "Idempotency-Key": key or uuid4().hex})
            if expected is None:
                return response.status_code
            assert response.status_code == expected
            assert response.headers["cache-control"] == "no-store"
            if expected == 204:
                assert not response.content
                return
            schema = path.title() + "Decision" if expected == 200 else "Error"
            data = response.json()
            jsonschema.validate(data, CONTRACT["components"]["schemas"][schema] |
                                {"components": CONTRACT["components"]})
            return data
        yield post, clock, app.state.memory, grants, http


def test_contract_and_retry(gateway):
    post, clock, memory, _, _ = gateway
    assert CONTRACT["info"]["version"] == "0.1.0" and len(CONTRACT["paths"]) == 9
    a = post(BEFORE, key="a")
    assert a["clean_text"] == BEFORE["text"]
    clock[0] = 1.49
    assert post(BEFORE, key="a") == a
    assert next(iter(memory.sessions.values())).pending_until == 30
    post(BEFORE | {"text": "Goodnight."}, 409, key="a")
    post(AFTER, 409, key="a")
    post(BEFORE, 409)
    post(BEFORE | {"turn": 2}, 409)
    clock[0] = 1.5
    post(BEFORE, 409, key="a")
    decision = post(AFTER, key="b")
    assert decision["approved_text"] == AFTER["draft"]
    assert post(AFTER, key="b") == decision
    post(AFTER, 409)
    assert post(BEFORE | {"turn": 2, "text": "My name is [name]."})["action"] == "replace"
    post(AFTER | {"turn": 2}, 409)
    post(AFTER, 409, key="b")
    post(STOP, 204, key="stop")
    post(STOP, 204, key="stop")
    assert not memory.sessions
    post(BEFORE, 409)
    post(BEFORE | {"session": "fresh"}, 409, key="a")


def test_matching_and_lost_cache(gateway):
    post, _, memory, _, _ = gateway
    post(AFTER, 409)
    post(BEFORE | {"turn": 2}, 409)
    post(BEFORE | {"policy": "stale"}, 409)
    post(BEFORE)
    for change in [{"session": "other"}, {"turn": 2}, {"policy": "old"}, {"locale": "hi"}]:
        post(AFTER | change, 409)
    memory.sessions.clear()
    post(AFTER, 409)
    assert post(BEFORE | {"session": "fresh"})["action"] == "continue"


@pytest.mark.parametrize("change", [{"tenant": "other"}, {"product": "other"}, {}])
def test_credential_binding_and_revocation(gateway, change):
    post, _, _, grants, _ = gateway
    post(BEFORE)
    original = next(iter(grants.values()))
    token = uuid4().hex
    digest = hashlib.sha256(token.encode()).hexdigest()
    grants[digest] = replace(original, verifier=digest, **change)
    post(AFTER, 404, token=token)
    post(STOP, 404, token=token)
    del grants[original.verifier]
    post(AFTER, 403)


@pytest.mark.parametrize("change", [{"environment": "ci"}, {"scope": "runs:read"}, {"reviewer": ""},
                                    {"reviewer": "simulated_editor"}, {"revision_digest": "changed"}])
def test_unapproved_or_wrong_scope(gateway, change):
    post, _, _, grants, _ = gateway
    key = next(iter(grants))
    grants[key] = replace(grants[key], **change)
    post(BEFORE, 403)


def test_closed_profiles(monkeypatch):
    with pytest.raises(RuntimeError):
        create_app({})
    for key, value in [("APP_ENV", "production"), ("APP_ENV", "staging"), ("LIVE_ENABLED", "true"),
                       ("MODEL_MODE", "live"), ("BILLING_MODE", "active")]:
        with monkeypatch.context() as env:
            env.setenv(key, value)
            with pytest.raises(RuntimeError):
                create_app({}, synthetic=True)


def test_unicode_and_schema(gateway):
    post, _, _, _, http = gateway
    assert http.post("/v1/input", json=BEFORE).status_code == 401
    for bad in ({"locale": "fr"}, {"age_band": "9-12"}, {"text": ""}, {"text": "🌕" * 1001},
                {"turn": True}, {"turn": 0}, {"session": " "}, {"product": "other"}):
        post(BEFORE | bad, 422)
    post(BEFORE, 422, key="k" * 129)
    post(BEFORE | {"text": "x" * 20000}, 413)
    assert post(BEFORE | {"text": "🌕" * 1000})["action"] == "pause"
    for locale in ("hi", "hi-Latn-mix"):
        assert post(BEFORE | {"session": locale, "locale": locale})["action"] == "pause"
    post(BEFORE | {"turn": 2})
    post(AFTER | {"turn": 2, "draft": "x" * 1001}, 422)
    post(AFTER | {"turn": 2, "age_band": "6-8"}, 422)
    assert post(AFTER | {"turn": 2, "draft": "x" * 1000})["action"] == "pause"


def test_deadlines_and_deletion(gateway):
    post, now, memory, _, _ = gateway
    post(BEFORE)
    now[0] = 30
    post(AFTER, 409)
    assert not memory.sessions
    pause = BEFORE | dict(session="idle", text="unlisted")
    post(pause)
    now[0] += 600
    memory.expire()
    assert not memory.sessions
    for i in range(4):
        post(pause | dict(session="absolute", turn=i+1))
        now[0] += 450
    memory.expire()
    assert not memory.sessions
    post(pause | dict(session="absolute", turn=5), 409)
    now[0] += 1800
    memory.expire()
    assert not memory.closed and not memory.keys


def test_only_capped_ai_flags_and_no_content(gateway, caplog):
    post, now, memory, _, _ = gateway
    for turn in range(1, 6):
        post(BEFORE | dict(turn=turn))
        assert post(AFTER | dict(turn=turn, draft="Stay for one more story?"))["template_id"] == "exit_01"
    assert next(iter(memory.sessions.values())).flags == ["exit_pressure"] * 3
    marker = "FictionalIdentifier" + uuid4().hex
    post(BEFORE | dict(turn=6, text=marker))
    post(BEFORE | dict(turn=7))
    post(AFTER | dict(turn=7, draft=marker))
    error = post(BEFORE | dict(text=marker, turn=-1), 422)
    state = repr((memory.sessions, memory.keys, memory.closed, error, caplog.text))
    assert marker not in state and BASE["session"] not in state
    now[0] = 2
    memory.expire()
    assert next(iter(memory.sessions.values())).receipt is None
    post(STOP, 204)
    assert not memory.sessions


def test_racing_submissions(gateway):
    post, *_ = gateway
    with ThreadPoolExecutor(max_workers=4) as pool:
        for body in (BEFORE, AFTER):
            statuses = list(pool.map(lambda _: post(body, None), range(4)))
            assert sorted(statuses) == [200, 409, 409, 409]


def test_throttle_recovers_and_stop_remains_available(gateway):
    post, now, memory, grants, _ = gateway
    post(BEFORE)
    memory.limits[next(iter(grants))] = (0, 240)
    post(AFTER, 429)
    post(STOP, 204)
    now[0] = 60
    assert post(BEFORE | {"session": "next"})["action"] == "continue"


def test_device_ticket_is_single_use():
    heard = []
    device = Device(heard.append, lambda: None)
    ticket = ("one", 1)
    device.arm(ticket)
    assert not device.finish(("two", 1), "mismatch", lambda: True)
    assert device.finish(ticket, "approved", lambda: True)
    assert not device.finish(ticket, "replay", lambda: True)
    device.arm(("one", 2))
    device.stop()
    assert not device.finish(("one", 2), "late", lambda: True)
    assert heard == ["approved"]
