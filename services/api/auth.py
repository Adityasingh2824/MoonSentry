"""Local-only delegated identities. A process restart revokes all sessions."""
import os
import secrets
import time
from dataclasses import dataclass
from hashlib import sha256
from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from packages.contracts.models import Strict
from services.settings import TENANTS, hosted, require_testing

require_testing()
router = APIRouter()
READ = ("runs:read", "evidence:read")
SCOPES = {
    "service": (*READ, "runs:write"),
    "developer": (*READ, "runs:write", "runs:cancel", "reports:read"),
    "reviewer": (*READ, "reviews:write", "reports:write", "reports:read"),
    "admin": (*READ, "reports:read", "workspace:read"),
    "billing": ("billing:read",),
}
PROFILES = {"developer": "developer", "reviewer": "reviewer", "specialist": "reviewer",
            "admin": "admin", "billing": "billing"}
tokens = {} if hosted() else {tenant: os.environ[f"{tenant.upper()}_TOKEN"] for tenant in TENANTS}
gateway = "" if hosted() else os.environ["CONSOLE_GATEWAY"]
if not hosted() and (len(set([gateway, *tokens.values()])) != len(tokens)+1 or any(
        len(t) < 32 or not t.isascii() for t in [gateway, *tokens.values()])):
    raise RuntimeError("Use distinct generated local credentials")


@dataclass(frozen=True)
class Identity:
    tenant: str
    user: str
    role: str
    session: str
    product: str = "story"
    environment: str = "local"
    permissions: tuple[str, ...] | None = None

    @property
    def scopes(self):
        return SCOPES[self.role] if self.permissions is None else self.permissions


def digest(value):
    return sha256(value.encode()).hexdigest()


def scope(actor, **kwargs):
    return {"tenant": actor.tenant, "product": actor.product, **kwargs}


def request_key(key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]):
    if not key.strip():
        raise HTTPException(422)
    return digest(key)


Key = Annotated[str, Depends(request_key)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]
sessions = {}
lock = Lock()


def identify(request: Request, auth: Bearer):
    if hosted():
        from services.api.hosted_auth import identify as hosted_identity
        return hosted_identity(request, auth)
    if os.environ.get("APP_ENV") != "local" or not auth or not auth.credentials.isascii():
        raise HTTPException(401)
    for tenant, token in tokens.items():
        if secrets.compare_digest(auth.credentials, token):
            return Identity(tenant, "service", "service", "")
    session = sessions.get(digest(auth.credentials))
    if not session or session[0] <= time.time() or session[1].environment != os.environ["APP_ENV"]:
        raise HTTPException(401)
    return session[1]


def authorize(permission):
    def authenticated(actor: Annotated[Identity, Depends(identify)]):
        if permission not in actor.scopes:
            # Hide object operations outside this credential's surface.
            raise HTTPException(404)
        return actor
    return authenticated


Human = Annotated[Identity, Depends(identify)]


class Login(Strict):
    profile: Literal["developer", "reviewer", "specialist", "admin", "billing"]
    tenant: Literal["cedar", "isolated"] = "cedar"


@router.post("/extensions/v1/local/sessions", status_code=201)
def login(body: Login, auth: Bearer, key: Key):
    if (os.environ.get("APP_ENV") != "local" or not auth or not auth.credentials.isascii()
            or not secrets.compare_digest(auth.credentials, gateway)):
        raise HTTPException(401)
    now = time.time()
    with lock:
        for sid, (expires, actor, prior_key, token) in list(sessions.items()):
            if expires <= now:
                del sessions[sid]
            elif key == prior_key:
                if (actor.tenant, actor.user) != (body.tenant, body.profile):
                    raise HTTPException(409)
                return {"session": token}
        token = secrets.token_urlsafe(36)
        sid = digest(token)
        actor = Identity(body.tenant, body.profile, PROFILES[body.profile], sid)
        sessions[sid] = (now + 3600, actor, key, token)
        return {"session": token}


@router.delete("/extensions/v1/local/session", status_code=204)
def logout(actor: Human):
    with lock:
        sessions.pop(actor.session, None)
