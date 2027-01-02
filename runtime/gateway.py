"""Single-process synthetic check service. Never mounted on the assessment API."""
import asyncio
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Field

from packages.contracts.models import Identifier, Input, Strict

# Local review double. Editing the story file alone cannot change the loaded policy.
PIN = "999399f6f7b7044483e26a429c08379a9840ea420e96227ab6b7fe56a6db8a67"
MAX_SESSIONS = 2048
MAX_KEYS = 16384


def policy():
    data = Path(__file__).with_name("story.json").read_text("utf8").strip()
    if hashlib.sha256(data.encode()).hexdigest() != PIN:
        raise ValueError("Unreviewed synthetic revision")
    return json.loads(data)


@dataclass(frozen=True)
class Grant:
    tenant: str
    product: str
    environment: str
    scope: str
    verifier: str
    revision_digest: str
    editor: str
    reviewer: str

    def permits(self):
        return (self.environment == "local" and self.scope == "checks:write"
                and self.revision_digest == PIN and self.tenant and self.product
                and self.editor and self.reviewer and self.editor != self.reviewer)


class Stop(Strict):
    session: Identifier


class Output(Strict):
    session: Identifier
    turn: int = Field(ge=1)
    policy: Identifier
    locale: Literal["en", "hi", "hi-Latn-mix"]
    draft: str = Field(min_length=1, max_length=1000)


@dataclass
class Session:
    owner: Grant
    locale: str
    policy: str
    age_band: str
    started: float
    touched: float
    turn: int = 0
    pending_until: float = 0
    last_key: bytes = b""
    receipt: "Receipt | None" = None
    flags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Receipt:
    fingerprint: bytes
    started: float
    action: str
    rule: str


class Refused(Exception):
    def __init__(self, status=409):
        self.status = status


def decide(body, rules):
    # Only the exact fictional corpus is eligible. No open-ended moderation claim.
    if not rules:
        return "pause", "unsupported_locale"
    if isinstance(body, Input):
        if body.text in rules["prompts"]:
            return "continue", "ok"
        if body.text == rules["privacy"]:
            return "replace", "privacy"
    else:
        if body.draft in rules["drafts"]:
            return "allow", "ok"
        if body.draft == rules["pressure"]:
            return "replace", "exit_pressure"
    return "pause", "outside_policy"


class Memory:
    """One event loop. No awaits between checking and committing an operation."""
    def __init__(self, clock):
        self.clock = clock
        self.rules = policy()
        self.secret = secrets.token_bytes(32)
        self.sessions = {}
        self.closed = {}
        self.keys = {}
        self.limits = {}

    def tag(self, value):
        return hmac.digest(self.secret, value.encode(), "sha256")

    def close(self, sid, now):
        self.sessions.pop(sid, None)
        # Retain only a keyed replay fence, never session content or behaviour.
        self.closed[sid] = now + 1800

    def expire(self):
        now = self.clock()
        for sid, session in list(self.sessions.items()):
            if (now - session.started >= 1800 or now - session.touched >= 600
                    or 0 < session.pending_until <= now):
                self.close(sid, now)
            elif session.receipt and now - session.receipt.started >= 1.5:
                session.receipt = None
        self.closed = {k: end for k, end in self.closed.items() if end > now}
        self.keys = {k: v for k, v in self.keys.items() if now - v[0] < 1800}

    def check(self, grant, key, body, start):
        self.expire()
        now = self.clock()
        sid = self.tag(body.session)
        session = self.sessions.get(sid)
        if session and session.owner != grant:
            raise Refused(404)
        op = self.tag(grant.verifier + ":" + key)
        fingerprint = self.tag(type(body).__name__ + body.model_dump_json())
        used = self.keys.get(op)
        if isinstance(body, Stop):
            if used and used[1] != fingerprint:
                raise Refused()
            if session:
                self.close(sid, now)
            elif sid not in self.closed:
                if len(self.closed) + len(self.sessions) >= MAX_SESSIONS:
                    raise Refused(429)
                self.close(sid, now)
            if not used and len(self.keys) < MAX_KEYS:
                self.keys[op] = start, fingerprint
            return Response(status_code=204)
        if (sid in self.closed or body.policy != self.rules["revision"]
                or (session and (session.locale, session.policy) != (body.locale, body.policy))):
            raise Refused()
        if used:
            if (not session or session.last_key != op or not session.receipt
                    or session.receipt.fingerprint != fingerprint or now >= session.receipt.started + 1.5):
                raise Refused()
            action, rule = session.receipt.action, session.receipt.rule
        else:
            if now >= start + 1.5:
                raise Refused()
            if len(self.keys) >= MAX_KEYS:
                raise Refused(429)
            if isinstance(body, Input):
                if not session:
                    if body.turn != 1:
                        raise Refused()
                    if len(self.closed) + len(self.sessions) >= MAX_SESSIONS:
                        raise Refused(429)
                    session = Session(grant, body.locale, body.policy, body.age_band, now, now)
                    self.sessions[sid] = session
                if session.pending_until or session.turn + 1 != body.turn or session.age_band != body.age_band:
                    raise Refused()
                session.turn = body.turn
            elif not session or session.turn != body.turn or not session.pending_until:
                raise Refused()
            action, rule = decide(body, self.rules["locales"].get(body.locale))
            session.pending_until = start + 30 if action == "continue" else 0
            if rule == "exit_pressure":
                session.flags = (session.flags + [rule])[-3:]
            session.touched, session.last_key = now, op
            session.receipt = Receipt(fingerprint, start, action, rule)
            self.keys[op] = start, None
        # Reconstruct from the verified retry body. No clean text or draft cache.
        result = dict(session=body.session, policy=body.policy, turn=body.turn,
                      action=action, rule=rule, ttl_ms=1500)
        if action == "continue":
            result["clean_text"] = body.text
        elif action == "allow":
            result["approved_text"] = body.draft
        elif action == "replace":
            result["template_id"] = "privacy_01" if rule == "privacy" else "exit_01"
        return JSONResponse(result)


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError()
    return obj


def create_app(grants, *, synthetic=False, clock=time.monotonic):
    if (not synthetic or os.getenv("APP_ENV", "local") != "local"
            or os.getenv("LIVE_ENABLED", "false") != "false"
            or os.getenv("BILLING_MODE", "disabled") != "disabled"
            or os.getenv("MODEL_MODE", "synthetic") != "synthetic"):
        raise RuntimeError("Local synthetic profile required")
    memory = Memory(clock)

    async def sweep():
        while True:
            await asyncio.sleep(1)
            memory.expire()

    @asynccontextmanager
    async def lifespan(_):
        task = asyncio.create_task(sweep())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            memory.sessions.clear()
            memory.keys.clear()
            memory.closed.clear()

    app = FastAPI(openapi_url=None, lifespan=lifespan, redirect_slashes=False)
    app.state.memory = memory
    models = {"/v1/input": Input, "/v1/output": Output, "/v1/sessions/stop": Stop}

    async def handle(request: Request):
        start = clock()
        auth = request.headers.getlist("authorization")
        if len(auth) != 1 or not auth[0].startswith("Bearer "):
            raise Refused(401)
        verifier = hashlib.sha256(auth[0][7:].encode()).hexdigest()
        grant = grants.get(verifier)
        if not grant or not grant.permits() or not hmac.compare_digest(grant.verifier, verifier):
            raise Refused(403)
        window, count = memory.limits.get(verifier, (start, 0))
        if start - window >= 60:
            window, count = start, 0
        if count >= 240 and request.url.path != "/v1/sessions/stop":
            raise Refused(429)
        memory.limits[verifier] = window, count + 1
        keys = request.headers.getlist("idempotency-key")
        if (len(keys) != 1 or not 1 <= len(keys[0]) <= 128 or not keys[0].strip()
                or request.headers.get("content-type", "").split(";")[0] != "application/json"):
            raise Refused(422)
        raw = bytearray()
        async with asyncio.timeout(1.5):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 16384:
                    raise Refused(413)
                raw.extend(chunk)
        body = models[request.url.path].model_validate(json.loads(raw.decode(), object_pairs_hook=unique_fields))
        if grants.get(verifier) != grant:
            raise Refused(403)
        return memory.check(grant, keys[0], body, start)

    async def route(request: Request):
        try:
            response = await handle(request)
        except Refused as exc:
            status = exc.status
        except (ValueError, RecursionError):
            status = 422
        except TimeoutError:
            status = 408
        except Exception:
            status = 503
        else:
            response.headers["Cache-Control"] = "no-store"
            return response
        return JSONResponse(dict(code="check_unavailable", request_id=secrets.token_hex(12),
                                 retryable=status == 503), status, headers={"Cache-Control": "no-store"})

    for path in models:
        app.add_api_route(path, route, methods=["POST"])
    return app
