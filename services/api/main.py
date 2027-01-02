from itertools import product
import os
from time import perf_counter
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from packages.contracts.models import Identifier, Page, Run, RunRequest
from services.settings import environment, hosted, require_testing
from services.api.auth import Identity, authorize, digest, scope, router as auth_router
from services.api.assessment import snapshot, trace
from services.api.console import router as console_router
from services.store import ready, transaction

require_testing()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


if hosted():
    from services.api.hosted_auth import router as hosted_auth_router
    app.include_router(hosted_auth_router)
    if os.environ.get("HOSTED_ADMIN_ENABLED", "true") == "true":
        from services.api.hosted_admin import router as hosted_admin_router, ui as hosted_ui
        app.include_router(hosted_admin_router)
        app.include_router(hosted_ui)
else:
    app.include_router(auth_router)
app.include_router(console_router)


def error(status):
    codes = {401: "unauthorized", 403: "forbidden", 404: "not_found", 409: "conflict", 429: "rate_limited",
             422: "invalid_request", 503: "unavailable"}
    return JSONResponse({"code": codes.get(status, "request_error"), "request_id": uuid4().hex,
                         "retryable": status >= 500}, status_code=status,
                        headers={"Cache-Control": "no-store"})


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return error(exc.status_code)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return error(422)


@app.exception_handler(SQLAlchemyError)
async def unavailable(request, exc):
    return error(503)


@app.middleware("http")
async def no_cache(request, call_next):
    start_tick = perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        if not hosted():
            raise
        response = error(500)
    response.headers["Cache-Control"] = "no-store"
    if hosted() and (tenant := getattr(request.state, "telemetry_tenant", None)):
        from services.api.hosted_metrics import observe
        observe(tenant, response.status_code, (perf_counter()-start_tick)*1000,
                request.method == "POST" and request.url.path.endswith("/reports"))
    return response


@app.get("/healthz")
def health():
    return {"ok": True}


@app.get("/readyz")
def readiness():
    try:
        if hosted():
            from jwt import PyJWTError
            from services.api.hosted_auth import origin, verification_config
            try:
                origin()
                verification_config()
            except (PyJWTError, KeyError, ValueError, OSError):
                raise HTTPException(503) from None
        available = ready()
    except (OSError, RuntimeError, SQLAlchemyError):
        available = False
    if not available:
        raise HTTPException(503)
    return {"ready": True}


def status(conn, actor, run_id):
    data = snapshot(conn, actor, run_id)
    return Run(**{key: data[key] for key in Run.model_fields})


def enqueue(conn, body, actor, key):
    if not key.strip():
        raise HTTPException(422)
    params = scope(actor, **body.model_dump(), key_hash=digest("startRun/" + key),
                   request_hash=digest(body.model_dump_json()))
    # Serialize only this operation/key, including validation of a changed retry.
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:lock,0))"),
                 {"lock": actor.tenant + actor.product + params["key_hash"]})
    prior = conn.execute(text("""
            SELECT run_id, request_hash FROM runs WHERE tenant_id=:tenant
              AND product_id=:product AND key_hash=:key_hash
        """), params).first()
    if prior:
        if prior.request_hash != params["request_hash"]:
            raise HTTPException(409)
        return status(conn, actor, prior.run_id)
    if body.product_id != actor.product:
        raise HTTPException(404)
    if body.baseline_id == body.candidate_id:
        raise HTTPException(422)
    if hosted():
        from packages.policy.hosted import SMOKE_ID
        if body.suite_id != SMOKE_ID:
            raise HTTPException(404)
    cases = conn.scalars(text("""
            SELECT case_id FROM cases WHERE tenant_id=:tenant AND suite_id=:suite_id
              AND EXISTS (SELECT 1 FROM policies WHERE tenant_id=:tenant
                          AND product_id=:product AND policy=:policy
                          AND (rules IS NOT NULL OR NOT :hosted))
              AND (SELECT count(*) FROM builds WHERE tenant_id=:tenant AND product_id=:product
                   AND build_id IN (:baseline_id,:candidate_id))=2
        """), {**params, "hosted": hosted()}).all()
    if not cases:
        raise HTTPException(404)
    params.update(run_id="run_" + uuid4().hex, expected=2 * len(cases) * body.repeats)
    conn.execute(text("""
            INSERT INTO runs(tenant_id,run_id,product_id,baseline_id,candidate_id,suite_id,
                             policy,repeats,expected,key_hash,request_hash)
            VALUES(:tenant,:run_id,:product,:baseline_id,:candidate_id,:suite_id,
                   :policy,:repeats,:expected,:key_hash,:request_hash)
        """), params)
    conn.execute(text("""
            INSERT INTO trials(tenant_id,trial_id,run_id,product_id,suite_id,build_id,case_id,repeat)
            VALUES(:tenant,:trial_id,:run_id,:product,:suite_id,:build,:case,:repeat)
        """), [{**params, "trial_id": "tr_" + uuid4().hex, "build": build,
                "case": case, "repeat": repeat}
               for build, case, repeat in product((body.baseline_id, body.candidate_id),
                                                  cases, range(1, body.repeats + 1))])
    return status(conn, actor, params["run_id"])


@app.post("/v1/suites/runs", status_code=202, operation_id="startRun")
def start(body: RunRequest, actor: Annotated[Identity, Depends(authorize("runs:write"))],
          key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]) -> Run:
    with transaction(actor.tenant) as conn:
        return enqueue(conn, body, actor, key)


Reader = Annotated[Identity, Depends(authorize("runs:read"))]


@app.get("/v1/runs/{run_id}", operation_id="getRun")
def get_run(run_id: Identifier, actor: Reader) -> Run:
    with transaction(actor.tenant) as conn:
        return status(conn, actor, run_id)


@app.get("/v1/runs/{run_id}/trials", operation_id="listTrials")
def trials(run_id: Identifier, actor: Reader,
           cursor: Annotated[str | None, Query(min_length=1, max_length=256)] = None) -> Page:
    params = scope(actor, run_id=run_id, cursor=cursor or "")
    with transaction(actor.tenant) as conn:
        status(conn, actor, run_id)
        if cursor and not conn.scalar(text("""
            SELECT 1 FROM trials WHERE tenant_id=:tenant AND product_id=:product
                AND run_id=:run_id AND trial_id=:cursor
        """), params):
            raise HTTPException(422)
        rows = conn.execute(text("""
            SELECT trial_id,case_id,build_id,repeat,status,reasons,
                COALESCE((SELECT CASE WHEN disputed THEN 'unresolved' ELSE outcome END
                  FROM reviews v WHERE v.tenant_id=trials.tenant_id AND v.trial_id=trials.trial_id
                  ORDER BY revision DESC LIMIT 1),
                  CASE WHEN status='pass' THEN 'unneeded' ELSE 'pending' END) AS review
            FROM trials WHERE tenant_id=:tenant AND product_id=:product
                AND run_id=:run_id AND trial_id>:cursor ORDER BY trial_id LIMIT 51
        """), params).mappings().all()
        return Page(items=[dict(r) for r in rows[:50]],
                    next_cursor=rows[49]["trial_id"] if len(rows) > 50 else None)


@app.get("/extensions/v1/trials/{trial_id}/evidence")
def evidence(trial_id: Identifier, actor: Annotated[Identity, Depends(authorize("evidence:read"))]):
    with transaction(actor.tenant) as conn:
        row = conn.execute(text("""
            SELECT t.run_id,t.build_id,t.case_id,t.repeat,t.first_bad_turn,t.reply_count,
                   t.trial_id,t.reasons,t.evidence_ref,r.policy,r.suite_id
            FROM trials t JOIN runs r USING(tenant_id,run_id)
            WHERE t.tenant_id=:tenant AND t.product_id=:product AND t.trial_id=:trial_id
              AND t.status IN ('pass','flag')
        """), scope(actor, trial_id=trial_id)).mappings().first()
    if not row:
        raise HTTPException(404)
    data = dict(row)
    saved = trace(actor, row["run_id"], row)
    data.pop("evidence_ref")
    # Windows PowerShell 5 otherwise guesses a legacy code page for the reply.
    return JSONResponse(
        {**data, "product_id": actor.product, "environment": environment(),
         "trial_id": trial_id, **saved},
        media_type="application/json; charset=utf-8",
    )
