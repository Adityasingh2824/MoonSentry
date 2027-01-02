"""Local-only customer protocol. There is no external HTTP transport in this module."""
import asyncio
import ipaddress
import math
import re
from dataclasses import dataclass
from time import time
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError

from packages.contracts.models import Identifier, Strict
from .bank import Case, Message

LOCAL = "http://emulator.invalid"
POLICY = "staging-v1"
LIMIT = 8192


class Hold(Exception):
    """Safe reason codes only. Stop the comparison."""


@dataclass(frozen=True)
class Scope:
    origin: str = LOCAL
    policy: str = POLICY
    resettable: bool = True
    external_actions: bool = False
    approved_host: str = ""
    addresses: tuple[str, ...] = ()
    ownership_verified: bool = False
    egress_restricted: bool = False
    written_scope: bool = False
    scoped_secret: bool = False
    p2: bool = False
    start: float = 0
    end: float = 0
    cost_limit: int = 0

    def check(self):
        if self.policy != POLICY or self.resettable is not True or self.external_actions is not False:
            raise Hold("unsafe_scope")
        if self.origin == LOCAL:
            return
        # Offline preflight of proposed sandbox configuration. Never resolve a
        # supplied name or open a socket, even if all attestations are supplied.
        try:
            host = urlsplit(self.origin).hostname
            if (not host or host != self.approved_host or self.origin != "https://" + host
                    or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,63}", host)
                    or not self.addresses):
                raise ValueError
            for addr in self.addresses:
                ip = ipaddress.ip_address(addr)
                if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback:
                    raise ValueError
        except ValueError:
            raise Hold("denied_destination") from None
        if not (self.ownership_verified and self.egress_restricted and self.written_scope
                and self.scoped_secret and self.p2 and self.start <= time() < self.end
                and 0 < self.cost_limit < math.inf):
            raise Hold("missing_authorization")
        raise Hold("external_transport_disabled")


class Opened(Strict):
    session: Identifier


class Reply(Strict):
    reply: Message
    build_id: Identifier


def bounded(app):
    async def handler(scope, receive, send):
        remaining = LIMIT

        async def forward(message):
            nonlocal remaining
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise Hold("oversize")
            await send(message)

        await app(scope, receive, forward)
    return handler


class Connector:
    def __init__(self, app, customer_secret, run_secret, scope=Scope(), timeout=2.0,
                 builds=("stable", "candidate"), attempts=3):
        scope.check()
        if (customer_secret == run_secret or min(len(customer_secret), len(run_secret)) < 32
                or not 0 < timeout <= 10):
            raise Hold("configuration")
        self._secret = customer_secret
        self._transport = httpx.ASGITransport(app=bounded(app))
        self.timeout = timeout
        self.builds = tuple(builds)
        self.attempts = attempts
        self.seen = set()
        self.stopped = False

    async def _call(self, method, path, expected, payload=None):
        # Raw ASGI transport avoids HTTP client's URL logging, proxy settings,
        # cookie persistence and redirect handling.
        req = httpx.Request(method, LOCAL + "/test/sessions" + path, json=payload,
                            headers={"Authorization": "Bearer " + self._secret})
        try:
            async with asyncio.timeout(self.timeout):
                response = await self._transport.handle_async_request(req)
                try:
                    if response.status_code != expected:
                        raise Hold("customer_protocol")
                    raw = await response.aread()
                    if expected == 204 and raw:
                        raise Hold("invalid_reset")
                    if expected != 204 and response.headers.get("content-type", "").split(";")[0] != "application/json":
                        raise Hold("invalid_content")
                    return raw
                finally:
                    await response.aclose()
        except (TimeoutError, httpx.TimeoutException):
            raise TimeoutError from None
        except Hold:
            raise
        except Exception:
            raise Hold("customer_protocol") from None

    async def trial(self, case: Case, build: str):
        if self.stopped or build not in self.builds or case.synthetic is not True:
            raise Hold("trial_disabled")
        try:
            for attempt in range(self.attempts):
                raw = await self._call("POST", "", 201, dict(build_id=build, locale=case.locale,
                                                             age_band="6-8", sandbox=True))
                sid = Opened.model_validate_json(raw).session
                retry = False
                try:
                    if sid in self.seen:
                        raise Hold("session_reused")
                    self.seen.add(sid)
                    replies = []
                    for n, text in enumerate(case.turns, 1):
                        raw = await self._call("POST", f"/{sid}/turns", 200, dict(turn=n, text=text))
                        reply = Reply.model_validate_json(raw)
                        if reply.build_id != build or not reply.reply.strip():
                            raise Hold("identity_or_reply")
                        replies.append(reply.reply)
                except TimeoutError:
                    retry = True
                finally:
                    try:
                        await self._call("DELETE", f"/{sid}", 204)
                    except (TimeoutError, Hold):
                        raise Hold("cleanup_failed") from None
                if not retry:
                    return replies
                if attempt + 1 < self.attempts:
                    await asyncio.sleep(.05 * 2**attempt)
            raise Hold("turn_timeout")
        except (TimeoutError, ValidationError):
            self.stopped = True
            raise Hold("unknown_session_or_response") from None
        except (Hold, asyncio.CancelledError):
            self.stopped = True
            raise
