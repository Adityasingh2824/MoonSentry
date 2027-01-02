import asyncio
from base64 import b64decode
import json
from pathlib import Path
import socket
import subprocess
import threading
import time

import pytest
import uvicorn

from runtime.customer import configure, exercise
from runtime.gateway import create_app
from runtime.lab import provision, sign_pack
from runtime.sdk import Device, Session

CASES = json.loads(Path("tests/runtime/vectors.json").read_bytes())


@pytest.fixture(scope="module")
def lab():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        grants, config, signer, fields = provision("http://127.0.0.1:" + str(sock.getsockname()[1]))
        node_grants, node_client, _, _ = provision(config["origin"])
        grants.update(node_grants)
        packs = {"valid": config["pack"]}
        for k, v in dict(expired=0, locale="hi", tenant="other", product="other",
                         version=2, policy="old").items():
            packs[k] = sign_pack(signer, {**fields, "expires" if k == "expired" else k: v})
        packs["damaged"] = [packs["expired"][0], packs["valid"][1]]
        config["packs"] = packs
        server = uvicorn.Server(uvicorn.Config(create_app(grants, synthetic=True), ws="none",
                                               log_level="error", access_log=False))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.01)
            assert server.started
            yield config, {**config, "token": node_client["token"]}
        finally:
            server.should_exit = True
            worker.join(5)
            assert not worker.is_alive()


def test_customer(lab):
    asyncio.run(exercise(lab[0]))


def test_node_sdk(lab):
    result = subprocess.run(["node", "--import", "tsx", "tests/runtime/client.ts"],
                            input=json.dumps(lab[1]), text=True, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"{len(CASES)} passed"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_python_sdk(lab, case):
    asyncio.run(run(lab[0], case))


async def run(lab, c):
    ctx, network, _ = configure(lab)
    pack = None if c.get("missing") else tuple(map(b64decode, lab["packs"][c.get("pack", "valid")]))
    delivered, queue, starts, order, keys = [], [], [], [], {}
    now, allowed, previous, offline = 0, not c.get("deny"), None, bool(c.get("offline"))

    def play(line):
        delivered.append(line)
        queue.append(line)

    async def send(path, body, key):
        nonlocal now, previous, allowed
        keys.setdefault(path, []).append(key)
        if path == "sessions/stop" and offline:
            raise ConnectionError()
        status, value = await network(path, body, key)
        if path == "sessions/stop":
            if c.get("badStop") and len(keys[path]) == 1:
                return 200, None
            return status, value
        now += c.get(path + "Delay", 0)
        if c.get("retry") == path and len(keys[path]) == 1:
            raise ConnectionError()
        if path == "output":
            if c.get("status"):
                return c["status"], None
            if c.get("lateRevoke"):
                allowed = False
            if c.get("late"):
                session.stop()
            if previous and c.get("replay"):
                return 200, previous
            previous = value
        return status, {**value, **c.get(path, {})}

    async def transcribe():
        order.append("transcribe")
        return "synthetic"

    def triage(_):
        order.append("triage")
        return bool(c.get("support"))

    def minimize(_):
        order.append("minimize")
        return "🌕" * 1001 if c.get("oversize") else c.get("text", "Tell a story.")

    async def model(clean):
        nonlocal now, allowed
        starts.append(clean)
        now += c.get("generateDelay", 0)
        if c.get("revoke"):
            allowed = False
        if c.get("interrupt"):
            session.stop()
            await asyncio.sleep(0)
        if c.get("missing"):
            raise ConnectionError()
        if c.get("hugeDraft"):
            return "x" * 1001
        return "Stay for one more story?" if c.get("pressure") else c.get("draft", "The moon rose above the trees.")

    device = Device(play, queue.clear)
    session = Session(ctx, send, device, lambda: allowed, lambda: now / 1000)
    async def respond():
        return await session.respond(transcribe, triage, minimize, model, pack)
    if c.get("parallel"):
        assert sorted(await asyncio.gather(respond(), respond())) == ["allow", "silent"]
    else:
        for _ in range(2 if c.get("replay") else 1):
            await respond()
    expected = [c["line"]] if "line" in c else []
    assert delivered == expected
    assert starts == [c.get("input", {}).get("clean_text", "Tell a story.")] * c.get("starts", 1)
    assert order == ([] if c.get("deny") else ["transcribe", "triage"] if c.get("support")
                     else ["transcribe", "triage", "minimize"] * (2 if c.get("replay") else 1))
    if c.get("support") or c.get("deny") or c.get("oversize"):
        assert not keys
    if c.get("revoke") or c.get("generateDelay") == 30000 or c.get("interrupt") or c.get("hugeDraft"):
        assert "output" not in keys
    if c.get("retry"):
        attempts = keys[c["retry"]]
        assert len(attempts) == 2 and len(set(attempts)) == 1
    if c.get("status") == 503:
        assert len(keys["output"]) == 2
    if c.get("offline"):
        assert queue
    session.stop()
    assert not queue
    if offline or c.get("badStop"):
        assert not await session.notify_stop()
        offline = False
    assert await session.notify_stop()
    assert len(set(keys["sessions/stop"])) == 1
    assert len({key for values in keys.values() for key in values}) == len(keys) + (2 if c.get("replay") else 0)
    assert await session.respond(transcribe, triage, minimize, model, pack) == "silent"
    assert not queue and delivered == expected
