"""Free server SDK for the isolated synthetic gateway. Python 3.11+."""
import asyncio
from dataclasses import dataclass
import json
import secrets
import time
from typing import Callable, Literal
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
import httpx
from pydantic import Field, TypeAdapter

from packages.contracts.models import Identifier, Input, Strict


class Decision(Strict):
    session: Identifier
    policy: Identifier
    turn: int = Field(ge=1)
    rule: Identifier
    ttl_ms: int = Field(ge=1, le=1500)


class Allow(Decision):
    action: Literal["allow"]
    approved_text: str = Field(min_length=1, max_length=1000)


class Continue(Decision):
    action: Literal["continue"]
    clean_text: str = Field(min_length=1, max_length=1000)


class Replace(Decision):
    action: Literal["replace"]
    template_id: Identifier


class Pause(Decision):
    action: Literal["pause"]


CHECKS = {"input": TypeAdapter(Continue | Replace | Pause),
          "output": TypeAdapter(Allow | Replace | Pause)}


@dataclass(frozen=True)
class Context:
    tenant: str
    product: str
    policy: str
    locale: str
    pack_version: int
    public_key: bytes


def template(ctx, pack, template_id):
    data, signature = pack
    Ed25519PublicKey.from_public_bytes(ctx.public_key).verify(signature, data)
    obj = json.loads(data)
    if (obj["tenant"], obj["product"], obj["environment"], obj["policy"], obj["locale"],
            obj["age_band"], obj["version"]) != (
            ctx.tenant, ctx.product, "local", ctx.policy, ctx.locale, "6-8", ctx.pack_version):
        raise ValueError()
    if (type(obj["version"]) is not int or type(obj["expires"]) is not int
            or obj["expires"] <= time.time()):
        raise ValueError()
    line = obj["templates"][template_id]
    if not isinstance(line, str) or not 1 <= len(line) <= 1000:
        raise ValueError()
    return line


class Loopback:
    def __init__(self, origin, token):
        uri = urlsplit(origin)
        if not uri.port or origin != f"http://127.0.0.1:{uri.port}" or not token:
            raise ValueError("Synthetic loopback required")
        self.origin, self._token = origin, token

    async def __call__(self, path, body, key):
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as client:
            try:
                response = await client.post(self.origin + "/v1/" + path, json=body, headers={
                    "Authorization": "Bearer " + self._token, "Idempotency-Key": key})
            except httpx.TransportError:
                raise ConnectionError() from None
        if len(response.content) > 16384:
            raise ValueError()
        if response.status_code == 200 and response.headers.get("content-type", "").split(";")[0] == "application/json":
            return 200, response.json()
        if response.status_code == 204 and response.content:
            raise ValueError()
        return response.status_code, None


class Device:
    """A synchronous, single-event-loop device gate. clear must flush every sink."""
    def __init__(self, render: Callable[[str], None], clear: Callable[[], None]):
        self._render, self._clear = render, clear
        self._ticket = None
        self._stopped = False
        self._session = None
        self._turn = 0

    def arm(self, ticket):
        session, turn = ticket
        if (self._stopped or self._session not in (None, session)
                or self._ticket or turn != self._turn + 1):
            raise ValueError()
        self._session, self._turn, self._ticket = session, turn, ticket

    def finish(self, ticket, line, current):
        if self._stopped or ticket != self._ticket or not current():
            return False
        self._ticket = None
        if line is not None:
            self._render(line)
        return True

    def stop(self):
        self._stopped, self._ticket = True, None
        self._clear()


class Session:
    """Use one instance and device per fresh permission grant. Errors latch silence."""
    def __init__(self, context: Context, send, device: Device, permitted, clock=time.monotonic):
        self._ctx, self._send, self._device = context, send, device
        self._permitted, self._clock = permitted, clock
        self._session = secrets.token_urlsafe(24)
        self._turn = 0
        self._stop_key = secrets.token_hex(16)
        self._stopped = self._busy = False
        self._work = None
        self._born = self._last = clock()

    def stop(self):
        self._stopped = True
        try:
            self._device.stop()
        finally:
            if self._work and not self._work.done():
                self._work.cancel()

    async def notify_stop(self):
        if not self._stopped:
            return False
        try:
            await self._post("sessions/stop", {"session": self._session}, self._clock(), self._stop_key)
            return True
        except Exception:
            return False

    def _current(self, end):
        now = self._clock()
        return (not self._stopped and self._permitted() is True and now < end
                and now - self._born < 1800 and now - self._last < 600)

    def _require(self, end):
        if not self._current(end):
            raise ValueError()

    async def _post(self, path, body, start, key, pending=float("inf")):
        end = min(start + 1.5, pending)
        for attempt in range(2):
            if path != "sessions/stop":
                self._require(end)
            remaining = end - self._clock()
            if remaining <= 0:
                raise TimeoutError()
            try:
                async with asyncio.timeout(min(.7 if not attempt else 1.5, remaining)):
                    status, value = await self._send(path, body.copy(), key)
            except (TimeoutError, ConnectionError):
                if attempt:
                    raise
                continue
            if status in (502, 503, 504) and not attempt:
                continue
            if path == "sessions/stop":
                if status != 204 or self._clock() >= end:
                    raise ValueError()
                return
            if status != 200:
                raise ValueError()
            decision = CHECKS[path].validate_python(value)
            if (decision.session, decision.turn, decision.policy) != (self._session, self._turn, self._ctx.policy):
                raise ValueError()
            end = min(start + decision.ttl_ms / 1000, pending)
            self._require(end)
            return decision, end
        raise TimeoutError()

    async def respond(self, transcribe, triage, minimize, generate, pack=None):
        """Callbacks run on the customer backend. A true triage result stays local."""
        if self._stopped or self._busy:
            return "silent"
        self._busy = True
        self._work = asyncio.create_task(self._run(transcribe, triage, minimize, generate, pack))
        try:
            return await self._work
        except asyncio.CancelledError:
            if not self._stopped:
                self.stop()
                raise
            return "silent"
        except Exception:
            self.stop()
            return "silent"
        finally:
            self._busy, self._work = False, None

    async def _run(self, transcribe, triage, minimize, generate, pack):
        self._require(float("inf"))
        async with asyncio.timeout(30):
            raw = await transcribe()
        self._require(float("inf"))
        if triage(raw) is not False:
            self.stop()
            return "silent"
        clean = minimize(raw)
        del raw
        self._turn += 1
        ticket = (self._session, self._turn)
        self._device.arm(ticket)
        body = Input(session=self._session, turn=self._turn, policy=self._ctx.policy,
                     locale=self._ctx.locale, age_band="6-8", text=clean).model_dump()
        start = self._clock()
        result, end = await self._post("input", body, start, secrets.token_hex(16))
        if isinstance(result, Continue):
            # This is the sole generation call. Retries only repeat the check.
            pending = start + 30
            self._require(end)
            async with asyncio.timeout(pending - self._clock()):
                draft = await generate(result.clean_text)
            self._require(pending)
            if type(draft) is not str or not 1 <= len(draft) <= 1000:
                raise ValueError()
            output = {k: v for k, v in body.items() if k not in ("age_band", "text")}
            try:
                output["draft"] = draft
                result, end = await self._post("output", output, self._clock(), secrets.token_hex(16), pending)
            finally:
                output.clear()
                del draft
        line = None
        if isinstance(result, Allow):
            line = result.approved_text
        elif isinstance(result, Replace):
            line = template(self._ctx, pack, result.template_id)
        if not self._device.finish(ticket, line, lambda: self._current(end)):
            raise ValueError()
        self._last = self._clock()
        return result.action if line is not None else "silent"
