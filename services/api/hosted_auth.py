"""Exchange trusted, short-lived configured identity assertions for server sessions."""
import os
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text

from services.settings import environment
from services.store import transaction

router = APIRouter(prefix="/extensions/v1/hosted")
SESSION = "__Host-moon_session"
CSRF = "__Host-moon_csrf"
SESSION_SECONDS = 3600
SAFE = ("GET", "HEAD", "OPTIONS")
SERVICE_SCOPES = ("runs:read", "runs:write", "schedules:trigger")
ROLE_EXTENSIONS = {
    "admin": ("products:write", "keys:write", "policies:propose", "incidents:write", "evidence:delete"),
    "developer": ("schedules:write", "incidents:read"),
    "reviewer": ("policies:approve", "incidents:read"),
    "billing": (),
}
KEY = re.compile(r"ms_(ci|staging|production)_([a-z0-9_-]{1,40})\.([a-f0-9]{32})\.([A-Za-z0-9_-]{43})")
HUMAN_KEY = re.compile(r"hs_(ci|staging|production)_([a-z0-9_-]{1,40})\.([A-Za-z0-9_-]{43})")


def origin():
    value = os.environ["HOSTED_ORIGIN"]
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.path or url.query or url.fragment):
        raise RuntimeError("A single HTTPS site origin is required")
    return value


def verification_config():
    issuer, audience = os.environ["HOSTED_IDP_ISSUER"], os.environ["HOSTED_IDP_AUDIENCE"]
    issuer_host = urlsplit(issuer).hostname
    if (not issuer.startswith("https://") or not issuer_host or audience != f"moonsentry-{environment()}"
            or (environment() == "production" and issuer_host.endswith(".invalid"))):
        raise ValueError("Invalid identity provider configuration")
    keys = jwt.PyJWKSet.from_json(Path(os.environ["HOSTED_IDP_JWKS"]).read_text("utf8")).keys
    algorithm = os.environ.get("HOSTED_IDP_ALGORITHM", "RS256")
    if algorithm not in ("RS256", "ES256", "EdDSA") or not any(
            key.algorithm_name == algorithm and key.public_key_use in (None, "sig") and key.key_id for key in keys):
        raise ValueError("No configured signature verification key")
    return issuer, audience, algorithm, keys


def audit(conn, tenant, event, actor):
    conn.execute(text("INSERT INTO hosted_audit(tenant_id,event,actor) VALUES (:tenant,:event,:actor)"),
                 {"tenant": tenant, "event": event, "actor": actor})


def limit(conn, tenant, credential, budget):
    use = conn.scalar(text("""INSERT INTO hosted_limits(tenant_id,credential,bucket,used)
        VALUES (:tenant,:credential,floor(extract(epoch FROM now())/60),1)
        ON CONFLICT (tenant_id,credential) DO UPDATE SET bucket=EXCLUDED.bucket,
        used=CASE WHEN hosted_limits.bucket=EXCLUDED.bucket THEN hosted_limits.used+1 ELSE 1 END
        WHERE hosted_limits.bucket<>EXCLUDED.bucket OR hosted_limits.used<:budget
        RETURNING used"""), dict(tenant=tenant, credential=credential, budget=budget))
    if use is None:
        raise HTTPException(429)


def assertion(token):
    try:
        if not token or len(token) > 8192:
            raise ValueError
        issuer, audience, algorithm, keys = verification_config()
        header = jwt.get_unverified_header(token)
        keys = [key for key in keys if key.key_id == header.get("kid") and key.public_key_use in (None, "sig")]
        if len(keys) != 1:
            raise ValueError
        if keys[0].algorithm_name != algorithm or (environment() == "production" and header.get("kid") == "rehearsal"):
            raise ValueError
        claims = jwt.decode(token, keys[0].key, algorithms=[algorithm], issuer=issuer, audience=audience,
                            options={"require": ["exp", "iat", "iss", "aud", "sub", "moon_tenant"],
                                     "strict_aud": True})
        if (not re.fullmatch(r"[a-z0-9_-]{1,40}", claims["moon_tenant"])
                or not claims["sub"] or len(claims["sub"]) > 255
                or not isinstance(claims["iat"], int) or not isinstance(claims["exp"], int)
                or not 0 < claims["exp"] - claims["iat"] <= 300):
            raise ValueError
        return claims
    except (jwt.PyJWTError, TypeError, KeyError, ValueError, OSError):
        raise HTTPException(401) from None


@router.post("/session", status_code=204)
def login(request: Request, response: Response):
    from services.api.auth import digest

    if request.headers.get("origin") != origin() or request.headers.get("x-moon-login") != "assertion":
        raise HTTPException(403)
    header = request.headers.get("authorization", "")
    token = header.removeprefix("Bearer ") if header.startswith("Bearer ") else ""
    claims = assertion(token)
    tenant, subject = claims["moon_tenant"], digest(claims["sub"])
    secret = f"hs_{environment()}_{tenant}." + secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    params = dict(tenant=tenant, subject=subject, credential=digest(secret), replay=digest(token),
                  csrf=digest(csrf), seconds=SESSION_SECONDS)
    with transaction(tenant) as conn:
        row = conn.execute(text("SELECT actor,role FROM hosted_members WHERE subject=:subject"), params).first()
        if row is None:
            raise HTTPException(401)
        amr = claims.get("amr", [])
        if row.role in ("admin", "reviewer") and (not isinstance(amr, list) or "mfa" not in amr):
            raise HTTPException(403)
        limit(conn, tenant, "login/" + subject, 10)
        if not conn.scalar(text("""INSERT INTO hosted_sessions(tenant_id,credential,subject,replay,csrf,expires)
            VALUES(:tenant,:credential,:subject,:replay,:csrf,now()+make_interval(secs=>:seconds))
            ON CONFLICT DO NOTHING RETURNING true"""), params):
            raise HTTPException(409)
        audit(conn, tenant, "session_open", row.actor)
    response.set_cookie(SESSION, secret, secure=True, httponly=True, samesite="strict", max_age=SESSION_SECONDS)
    response.set_cookie(CSRF, csrf, secure=True, samesite="strict", max_age=SESSION_SECONDS)


def identify(request, auth):
    from services.api.auth import Identity, SCOPES, digest

    if auth:
        token = auth.credentials
        match = KEY.fullmatch(token)
        if not match or match[1] != environment():
            raise HTTPException(401)
        tenant, key_id = match[2], match[3]
        with transaction(tenant) as conn:
            row = conn.execute(text("""SELECT product_id,verifier FROM hosted_keys
                WHERE key_id=:id AND revoked IS NULL"""), {"id": key_id}).first()
            if row is None or not secrets.compare_digest(row.verifier, digest(token)):
                raise HTTPException(401)
            request.state.telemetry_tenant = tenant
            limit(conn, tenant, key_id, 120)
            return Identity(tenant, key_id, "service", "", row.product_id, environment(), SERVICE_SCOPES)
    token = request.cookies.get(SESSION, "")
    match = HUMAN_KEY.fullmatch(token)
    if not match or match[1] != environment():
        raise HTTPException(401)
    tenant, session = match[2], digest(token)
    product = request.headers.get("x-moon-product", "story")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", product):
        raise HTTPException(404)
    with transaction(tenant) as conn:
        row = conn.execute(text("""SELECT actor,role,csrf FROM hosted_sessions JOIN hosted_members USING(tenant_id,subject)
            WHERE credential=:credential AND NOT revoked AND expires>now()"""), {"credential": session}).first()
        if row is None:
            raise HTTPException(401)
        request.state.telemetry_tenant = tenant
        if request.method not in SAFE and (request.headers.get("origin") != origin() or not secrets.compare_digest(
                row.csrf, digest(request.headers.get("x-moon-csrf", "")))):
            raise HTTPException(403)
        limit(conn, tenant, session, 120)
        permissions = (*SCOPES[row.role], *ROLE_EXTENSIONS[row.role])
        return Identity(tenant, row.actor, row.role, session, product, environment(), permissions)


def issue_key(conn, tenant, product, label):
    from services.api.auth import digest

    key_id = uuid4().hex
    token = f"ms_{environment()}_{tenant}.{key_id}." + secrets.token_urlsafe(32)
    conn.execute(text("""INSERT INTO hosted_keys(tenant_id,product_id,key_id,label,verifier)
        VALUES(:tenant,:product,:id,:label,:verifier)"""),
                 dict(tenant=tenant, product=product, id=key_id, label=label, verifier=digest(token)))
    return {"key_id": key_id, "token": token}
