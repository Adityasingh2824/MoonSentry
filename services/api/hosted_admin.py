"""Versioned administration for the hosted synthetic testing service."""
import json
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import text

from packages.contracts.models import Identifier, RunRequest, Strict
from packages.policy.demo import SOURCES
from packages.policy.hosted import BASE_RULES, BASE_VERSION, Rules, SMOKE_ID, evaluate, pin
from services import hosted_objects
from services.api.assessment import lock_run
from services.api.auth import Human, Identity, authorize, digest, scope
from services.api.hosted_auth import CSRF, SESSION, audit, issue_key
from services.settings import environment
from services.store import transaction

router = APIRouter(prefix="/extensions/v1/hosted")
ui = APIRouter()
UI = Path(__file__).with_name("operator")
Admin = Annotated[Identity, Depends(authorize("products:write"))]
Keys = Annotated[Identity, Depends(authorize("keys:write"))]
Developer = Annotated[Identity, Depends(authorize("schedules:write"))]
Approver = Annotated[Identity, Depends(authorize("policies:approve"))]
Trigger = Annotated[Identity, Depends(authorize("schedules:trigger"))]
Eraser = Annotated[Identity, Depends(authorize("evidence:delete"))]


class Label(Strict):
    name: str = Field(min_length=1, max_length=80, pattern=r"^\S(?:.*\S)?$")


class Product(Label):
    id: Identifier


class Policy(Strict):
    version: Identifier
    rules: Rules


class Schedule(Strict):
    run: RunRequest
    minutes: int = Field(ge=5, le=10080)


class Event(Strict):
    id: Identifier


class Incident(Strict):
    category: Literal["privacy", "queue", "export", "authentication", "availability"]
    owner: Literal["engineering", "security", "privacy", "support"]


class Playground(Strict):
    synthetic: Literal[True]
    policy: Identifier
    replies: list[Annotated[str, Field(min_length=1, max_length=500)]] = Field(min_length=1, max_length=6)


def require_product(conn, actor):
    if not conn.scalar(text("SELECT 1 FROM products WHERE product_id=:product AND environment=:env"),
                       scope(actor, env=environment())):
        raise HTTPException(404)


def install_policy(conn, tenant, product, version, rules):
    conn.execute(text("""INSERT INTO policies(tenant_id,product_id,policy,digest,rules)
        VALUES(:tenant,:product,:version,:digest,CAST(:rules AS jsonb))"""),
                 dict(tenant=tenant, product=product, version=version, digest=pin(rules), rules=json.dumps(rules)))


def install_product(conn, tenant, product, name):
    params = dict(tenant=tenant, product=product, name=name, env=environment())
    if not conn.scalar(text("""INSERT INTO products(tenant_id,product_id,name,environment,age_band)
        VALUES(:tenant,:product,:name,:env,'6-8') ON CONFLICT DO NOTHING RETURNING true"""), params):
        raise HTTPException(409)
    conn.execute(text("""INSERT INTO builds(tenant_id,product_id,build_id,source)
        VALUES(:tenant,:product,:build,:source)"""),
                 [{**params, "build": build, "source": source} for build, source in SOURCES.items()])
    install_policy(conn, tenant, product, BASE_VERSION, BASE_RULES)


@router.get("/workspace")
def workspace(actor: Human):
    if not actor.session:
        raise HTTPException(404)
    with transaction(actor.tenant) as conn:
        name = conn.scalar(text("SELECT name FROM tenants WHERE tenant_id=:tenant"), scope(actor))
        result = dict(name=name, role=actor.role, environment=actor.environment, scopes=actor.scopes)
        if "runs:read" not in actor.scopes:
            return result
        result["products"] = [dict(x) for x in conn.execute(text("""SELECT product_id,name,age_band FROM products
            WHERE environment=:env ORDER BY product_id"""), {"env": actor.environment}).mappings()]
    return result


@router.delete("/session", status_code=204)
def logout(actor: Human, response: Response):
    if not actor.session:
        raise HTTPException(404)
    with transaction(actor.tenant) as conn:
        conn.execute(text("UPDATE hosted_sessions SET revoked=true WHERE credential=:id"), {"id": actor.session})
    for cookie in (SESSION, CSRF):
        response.delete_cookie(cookie, secure=True, httponly=cookie == SESSION, samesite="strict")


@router.post("/products", status_code=201)
def create_product(body: Product, actor: Admin):
    with transaction(actor.tenant) as conn:
        install_product(conn, actor.tenant, body.id, body.name)
        audit(conn, actor.tenant, "product_created", actor.user)
    return {"product_id": body.id}


@router.post("/playground")
def playground(body: Playground, actor: Developer):
    if any(not reply.strip() for reply in body.replies):
        raise HTTPException(422)
    with transaction(actor.tenant) as conn:
        row = conn.execute(text("""SELECT digest,rules FROM policies
            WHERE product_id=:product AND policy=:policy AND rules IS NOT NULL"""), scope(actor, policy=body.policy)).first()
        if row is None:
            raise HTTPException(404)
        if row.digest != pin(row.rules):
            raise HTTPException(409)
        result = evaluate(body.replies, row.rules)
    return {"policy": body.policy, "outcome": "flag" if result.matches else "clear",
            "first_bad_turn": result.first_bad_turn, "findings": result.matches}


@router.get("/keys")
def keys(actor: Keys):
    with transaction(actor.tenant) as conn:
        require_product(conn, actor)
        return [dict(r) for r in conn.execute(text("""SELECT key_id,label,created,revoked FROM hosted_keys
            WHERE product_id=:product ORDER BY created DESC LIMIT 100"""), scope(actor)).mappings()]


@router.post("/keys", status_code=201)
def create_key(body: Label, actor: Keys):
    with transaction(actor.tenant) as conn:
        require_product(conn, actor)
        data = issue_key(conn, actor.tenant, actor.product, body.name)
        audit(conn, actor.tenant, "key_created", actor.user)
        return data


def revoke_key(conn, actor, key_id):
    label = conn.scalar(text("""UPDATE hosted_keys SET revoked=now()
        WHERE key_id=:id AND product_id=:product AND revoked IS NULL RETURNING label"""), scope(actor, id=key_id))
    if label is None:
        raise HTTPException(404)
    return label


@router.delete("/keys/{key_id}", status_code=204)
def revoke(key_id: Identifier, actor: Keys):
    with transaction(actor.tenant) as conn:
        revoke_key(conn, actor, key_id)
        audit(conn, actor.tenant, "key_revoked", actor.user)


@router.post("/keys/{key_id}/rotate", status_code=201)
def rotate(key_id: Identifier, actor: Keys):
    with transaction(actor.tenant) as conn:
        label = revoke_key(conn, actor, key_id)
        data = issue_key(conn, actor.tenant, actor.product, label)
        audit(conn, actor.tenant, "key_rotated", actor.user)
    return data


@router.get("/policies")
def policies(actor: Annotated[Identity, Depends(authorize("evidence:read"))]):
    with transaction(actor.tenant) as conn:
        require_product(conn, actor)
        approved = conn.execute(text("SELECT policy,digest FROM policies WHERE product_id=:product ORDER BY policy"),
                                scope(actor)).mappings()
        proposals = conn.execute(text("""SELECT version,proposed_by,approved_by FROM hosted_changes
            WHERE product_id=:product ORDER BY created DESC"""), scope(actor)).mappings()
        return {"approved": [dict(v) for v in approved], "proposals": [dict(v) for v in proposals]}


@router.post("/policies", status_code=201)
def propose(body: Policy, actor: Annotated[Identity, Depends(authorize("policies:propose"))]):
    with transaction(actor.tenant) as conn:
        require_product(conn, actor)
        params = scope(actor, version=body.version, operator=actor.user,
                       rules=json.dumps([r.model_dump() for r in body.rules]))
        if conn.scalar(text("SELECT 1 FROM policies WHERE product_id=:product AND policy=:version"), params):
            raise HTTPException(409)
        if not conn.scalar(text("""INSERT INTO hosted_changes(tenant_id,product_id,version,rules,proposed_by)
            VALUES(:tenant,:product,:version,CAST(:rules AS jsonb),:operator) ON CONFLICT DO NOTHING RETURNING true"""), params):
            raise HTTPException(409)
        audit(conn, actor.tenant, "policy_proposed", actor.user)
    return {"version": body.version, "state": "pending"}


@router.post("/policies/{version}/approve", status_code=201)
def approve(version: Identifier, actor: Approver):
    with transaction(actor.tenant) as conn:
        row = conn.execute(text("""SELECT proposed_by,approved_by,rules FROM hosted_changes
            WHERE product_id=:product AND version=:version FOR UPDATE"""), scope(actor, version=version)).first()
        if row is None:
            raise HTTPException(404)
        if row.proposed_by == actor.user or row.approved_by:
            raise HTTPException(409)
        install_policy(conn, actor.tenant, actor.product, version, row.rules)
        conn.execute(text("""UPDATE hosted_changes SET approved_by=:operator
            WHERE product_id=:product AND version=:version"""), scope(actor, operator=actor.user, version=version))
        audit(conn, actor.tenant, "policy_approved", actor.user)
    return {"version": version, "state": "approved"}


@router.get("/runs")
def history(actor: Annotated[Identity, Depends(authorize("runs:read"))]):
    from services.api.main import status
    with transaction(actor.tenant) as conn:
        require_product(conn, actor)
        ids = conn.scalars(text("""SELECT run_id FROM runs WHERE product_id=:product
            ORDER BY created_at DESC,run_id LIMIT 50"""), scope(actor)).all()
        return [status(conn, actor, run_id) for run_id in ids]


@router.post("/schedules", status_code=201)
def schedule(body: Schedule, actor: Developer):
    spec = body.run
    with transaction(actor.tenant) as conn:
        require_product(conn, actor)
        if (spec.product_id != actor.product or spec.suite_id != SMOKE_ID
                or spec.baseline_id == spec.candidate_id
                or not {spec.baseline_id, spec.candidate_id} <= SOURCES.keys()):
            raise HTTPException(422)
        if not conn.scalar(text("SELECT 1 FROM policies WHERE product_id=:product AND policy=:policy AND rules IS NOT NULL"),
                           scope(actor, policy=spec.policy)):
            raise HTTPException(404)
        item = uuid4().hex
        conn.execute(text("""INSERT INTO hosted_schedules(tenant_id,product_id,schedule_id,spec,minutes)
            VALUES(:tenant,:product,:id,CAST(:spec AS jsonb),:minutes)"""),
                     scope(actor, id=item, spec=spec.model_dump_json(), minutes=body.minutes))
        audit(conn, actor.tenant, "schedule_created", actor.user)
    return {"schedule_id": item}


@router.get("/schedules")
def schedules(actor: Developer):
    with transaction(actor.tenant) as conn:
        return [dict(r) for r in conn.execute(text("""SELECT schedule_id,spec,minutes,enabled,next_at
            FROM hosted_schedules WHERE product_id=:product ORDER BY next_at LIMIT 100"""), scope(actor)).mappings()]


@router.delete("/schedules/{schedule_id}", status_code=204)
def disable(schedule_id: Identifier, actor: Developer):
    with transaction(actor.tenant) as conn:
        if not conn.execute(text("""UPDATE hosted_schedules SET enabled=false
            WHERE schedule_id=:id AND product_id=:product"""), scope(actor, id=schedule_id)).rowcount:
            raise HTTPException(404)
        audit(conn, actor.tenant, "schedule_disabled", actor.user)


def trigger_run(conn, actor, row, event):
    from services.api.main import enqueue
    return enqueue(conn, RunRequest.model_validate(row.spec), actor, "schedule/" + digest(row.schedule_id + "/" + event))


@router.post("/schedules/{schedule_id}/trigger", status_code=202)
def trigger(schedule_id: Identifier, body: Event, actor: Trigger):
    with transaction(actor.tenant) as conn:
        row = conn.execute(text("""SELECT schedule_id,spec FROM hosted_schedules
            WHERE schedule_id=:id AND product_id=:product AND enabled FOR UPDATE"""), scope(actor, id=schedule_id)).first()
        if row is None:
            raise HTTPException(404)
        return trigger_run(conn, actor, row, "event/" + body.id)


def tick(tenant):
    with transaction(tenant) as conn:
        rows = conn.execute(text("""SELECT schedule_id,spec,product_id,next_at FROM hosted_schedules
            WHERE enabled AND next_at<=now() ORDER BY next_at LIMIT 10 FOR UPDATE SKIP LOCKED""")).all()
        for row in rows:
            actor = Identity(tenant, "scheduler", "service", "", row.product_id, environment())
            trigger_run(conn, actor, row, "tick/" + row.next_at.isoformat())
            conn.execute(text("""UPDATE hosted_schedules SET next_at=now()+make_interval(mins=>minutes)
                WHERE schedule_id=:id AND product_id=:product"""), scope(actor, id=row.schedule_id))
        return len(rows)


@router.post("/incidents", status_code=201)
def incident(body: Incident, actor: Annotated[Identity, Depends(authorize("incidents:write"))]):
    item = uuid4().hex
    with transaction(actor.tenant) as conn:
        conn.execute(text("""INSERT INTO hosted_incidents(tenant_id,id,category,owner)
            VALUES(:tenant,:id,:category,:owner)"""), scope(actor, id=item, **body.model_dump()))
        audit(conn, actor.tenant, "incident_opened", actor.user)
    return {"id": item}


@router.get("/incidents")
def incidents(actor: Human):
    if not {"incidents:read", "incidents:write"}.intersection(actor.scopes):
        raise HTTPException(404)
    with transaction(actor.tenant) as conn:
        return [dict(r) for r in conn.execute(text("SELECT * FROM hosted_incidents ORDER BY created DESC LIMIT 50")).mappings()]


@router.delete("/incidents/{incident_id}", status_code=204)
def resolve(incident_id: Identifier, actor: Annotated[Identity, Depends(authorize("incidents:write"))]):
    with transaction(actor.tenant) as conn:
        if not conn.execute(text("UPDATE hosted_incidents SET state='closed' WHERE id=:id"), {"id": incident_id}).rowcount:
            raise HTTPException(404)
        audit(conn, actor.tenant, "incident_closed", actor.user)


@router.delete("/runs/{run_id}/evidence", status_code=204)
def erase(run_id: Identifier, actor: Eraser):
    with transaction(actor.tenant) as conn:
        lock_run(conn, actor, run_id)
        if conn.scalar(text("SELECT 1 FROM trials WHERE run_id=:run AND status IN ('pending','running')"), {"run": run_id}):
            raise HTTPException(409)
        hosted_objects.erase(actor.tenant, run_id)
        audit(conn, actor.tenant, "run_evidence_erased", actor.user)


@router.get("/metrics")
def metrics(actor: Human):
    from services.api.hosted_metrics import report
    if actor.role == "billing":
        return {"external_cost_inr": 0, "billing_enabled": False}
    if "evidence:read" not in actor.scopes:
        raise HTTPException(404)
    with transaction(actor.tenant) as conn:
        return report(conn, actor.tenant)


@ui.get("/operator", include_in_schema=False)
@ui.get("/operator/{asset}", include_in_schema=False)
def page(asset: str = "index.html"):
    if asset not in ("index.html", "console.js", "console.css"):
        raise HTTPException(404)
    return FileResponse(UI / asset, headers={
        "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                                   "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
    })
