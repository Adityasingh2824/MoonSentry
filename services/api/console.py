import secrets
import time
from datetime import datetime, timezone
from hashlib import sha256
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy import text

from packages.contracts.models import Identifier, Strict
from services import hosted_objects
from services.api.assessment import details, lock_run, snapshot
from services.api.auth import Human, Identity, Key, authorize, digest, scope
from services.api.pdf import render
from services.settings import EVIDENCE, TENANTS, hosted
from services.store import transaction

router = APIRouter()
Reader = Annotated[Identity, Depends(authorize("evidence:read"))]
Reviewer = Annotated[Identity, Depends(authorize("reviews:write"))]
Reporter = Annotated[Identity, Depends(authorize("reports:read"))]
Writer = Annotated[Identity, Depends(authorize("reports:write"))]
Canceller = Annotated[Identity, Depends(authorize("runs:cancel"))]


@router.get("/extensions/v1/workspace")
def workspace(actor: Human):
    if not actor.session or hosted():
        raise HTTPException(404)
    result = {"user": actor.user, "role": actor.role, "scopes": actor.scopes,
              "tenant": TENANTS[actor.tenant], "environment": actor.environment}
    if "runs:read" not in actor.scopes:
        return result
    with transaction(actor.tenant) as conn:
        product = conn.execute(text("""
            SELECT p.name,p.age_band,p.product_id,s.suite_id,v.policy,
                   count(*) AS cases,min(c.locale) AS locale
            FROM products p JOIN policies v USING(tenant_id,product_id)
            JOIN suites s USING(tenant_id) JOIN cases c USING(tenant_id,suite_id)
            WHERE tenant_id=:tenant AND product_id=:product AND environment='local'
              AND suite_id='demo_v1' AND policy='demo_p1'
            GROUP BY p.name,p.age_band,p.product_id,s.suite_id,v.policy
        """), scope(actor)).mappings().first()
        if not product:
            raise HTTPException(503)
        result.update(product)
        result["builds"] = conn.scalars(text("""SELECT build_id FROM builds
            WHERE tenant_id=:tenant AND product_id=:product ORDER BY build_id"""), scope(actor)).all()
        result["runs"] = []
        for run_id in conn.scalars(text("""SELECT run_id FROM runs WHERE tenant_id=:tenant
            AND product_id=:product ORDER BY created_at DESC"""), scope(actor)).all():
            item = snapshot(conn, actor, run_id)
            item.pop("trials")
            result["runs"].append(item)
    return result


@router.get("/extensions/v1/runs/{run_id}/assessment")
def assessment(run_id: Identifier, actor: Reader):
    if not actor.session:
        raise HTTPException(404)
    with transaction(actor.tenant) as conn:
        return details(actor, snapshot(conn, actor, run_id))


@router.post("/extensions/v1/runs/{run_id}/cancel")
def cancel(run_id: Identifier, actor: Canceller, key: Key):
    with transaction(actor.tenant) as conn:
        lock_run(conn, actor, run_id)
        params = scope(actor, run_id=run_id, key=key)
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), params)
        prior = conn.scalar(text("""SELECT run_id FROM runs WHERE tenant_id=:tenant
            AND product_id=:product AND cancel_key=:key"""), params)
        if prior == run_id:
            return {"state": "cancelled"}
        if prior or not conn.execute(text("""
            UPDATE trials SET status='incomplete',lease_until=NULL
            WHERE tenant_id=:tenant AND run_id=:run_id AND status IN ('pending','running')
        """), params).rowcount:
            raise HTTPException(409)
        conn.execute(text("""UPDATE runs SET cancelled_at=now(),cancel_key=:key
            WHERE tenant_id=:tenant AND run_id=:run_id"""), params)
        return {"state": "cancelled"}


class Review(Strict):
    outcome: Literal["confirmed", "dismissed", "unresolved"]
    rationale: str = Field(min_length=1, max_length=500)
    expected_revision: int = Field(ge=0)


@router.post("/v1/trials/{trial_id}/reviews", operation_id="reviewTrial", status_code=201)
def review(trial_id: Identifier, body: Review, actor: Reviewer, key: Key):
    if not body.rationale.strip() or any(ord(c)<32 and c not in "\n\r\t" for c in body.rationale):
        raise HTTPException(422)
    params = scope(actor, trial=trial_id, reviewer=actor.user, key=key, request=digest(body.model_dump_json()))
    with transaction(actor.tenant) as conn:
        run_id = conn.scalar(text("""SELECT run_id FROM trials WHERE tenant_id=:tenant
            AND product_id=:product AND trial_id=:trial"""), params)
        if not run_id:
            raise HTTPException(404)
        lock_run(conn, actor, run_id)
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), params)
        prior = conn.execute(text("""SELECT trial_id,revision,request_hash FROM reviews
            WHERE tenant_id=:tenant AND reviewer=:reviewer AND key_hash=:key"""), params).first()
        if prior:
            if prior.trial_id != trial_id or prior.request_hash != params["request"]:
                raise HTTPException(409)
            return {"id": trial_id, "revision": prior.revision}
        run = snapshot(conn, actor, run_id)
        row = next(t for t in run["trials"] if t["trial_id"] == trial_id)
        history = row["history"]
        if (run["state"] not in ("review","complete") or row["status"] != "flag"
                or len(history) != body.expected_revision):
            raise HTTPException(409)
        pair = [t for t in run["trials"] if (t["case_id"],t["repeat"]) == (row["case_id"],row["repeat"])]
        if len(pair) != 2 or any(t["status"] not in ("flag","pass") for t in pair):
            raise HTTPException(409)
        details(actor, {"trials": pair, "run_id": run_id}, strict=True)
        last = history[-1] if history else None
        arbitrating = bool(last and last["disputed"])
        if arbitrating and last["reviewer"] == actor.user:
            raise HTTPException(409)
        disputed = row["category"] == "critical" and (
            body.outcome == "unresolved" or
            (not arbitrating and (body.outcome == "dismissed" or
                                  (last is not None and body.outcome != last["outcome"]))))
        rationale = body.rationale
        if hosted():
            # The run lock and revision check exclude any already committed rationale.
            hosted_objects.write(actor.tenant, run_id, f"review-{trial_id}-{len(history)+1}.json",
                                 rationale.encode(), replace=True)
            rationale = "Private review rationale"
        conn.execute(text("""
            INSERT INTO reviews(tenant_id,trial_id,revision,reviewer,outcome,rationale,
                                disputed,adjudication,key_hash,request_hash)
            VALUES(:tenant,:trial,:revision,:reviewer,:outcome,:rationale,
                   :disputed,:adjudication,:key,:request)
        """), {**params, **body.model_dump(), "rationale": rationale, "revision": len(history)+1,
               "disputed": disputed, "adjudication": arbitrating})
        return {"id": trial_id, "revision": len(history)+1}


def report_path(actor, run_id, object_id):
    return EVIDENCE / actor.tenant / run_id / "reports" / (str(object_id) + ".pdf")


@router.post("/extensions/v1/runs/{run_id}/reports", status_code=201)
def export(run_id: Identifier, actor: Writer, key: Key):
    with transaction(actor.tenant) as conn:
        lock_run(conn, actor, run_id)
        params = scope(actor, run_id=run_id, author=actor.user, key=key)
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), params)
        prior = conn.execute(text("""SELECT run_id,revision FROM reports WHERE
            tenant_id=:tenant AND author=:author AND key_hash=:key"""), params).first()
        if prior:
            if prior.run_id != run_id:
                raise HTTPException(409)
            return {"id": run_id, "revision": prior.revision}
        run = snapshot(conn, actor, run_id)
        if run["state"] not in ("review","complete") or (run["flags"] and not run["review_count"]):
            raise HTTPException(409)
        details(actor, run, strict=True)
        revision = len(run["reports"]) + 1
        object_id = uuid4()
        payload = render(run, revision, actor)
        dest = report_path(actor, run_id, object_id)
        try:
            if hosted():
                hosted_objects.write(actor.tenant, run_id, dest.name, payload)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with dest.open("xb") as target:
                    target.write(payload)
        except OSError:
            raise HTTPException(503) from None
        conn.execute(text("""
            INSERT INTO reports(tenant_id,run_id,revision,author,key_hash,review_count,object_id,digest)
            VALUES(:tenant,:run_id,:revision,:author,:key,:count,:object,:digest)
        """), {**params, "revision":revision, "count":run["review_count"],
               "object":object_id, "digest":sha256(payload).hexdigest()})
        return {"id": run_id, "revision": revision}


# Short-lived tickets are bound to the issuing session and die on restart.
tickets = {}


def issue(actor, run_id, revision=None):
    with transaction(actor.tenant) as conn:
        run = snapshot(conn, actor, run_id)
        if revision is None:
            if not run["reports"] or run["reports"][0]["review_count"] != run["review_count"]:
                raise HTTPException(409)
            revision = run["reports"][0]["revision"]
        if not any(r["revision"] == revision for r in run["reports"]):
            raise HTTPException(404)
        if hosted():
            from services.api.hosted_auth import origin
            if hosted_objects.erased(actor.tenant, run_id):
                raise HTTPException(404)
            ref = conn.scalar(text("SELECT object_id FROM reports WHERE run_id=:run AND revision=:rev"),
                              {"run": run_id, "rev": revision})
            try:
                hosted_objects.read(actor.tenant, run_id, report_path(actor, run_id, ref).name)
            except OSError:
                raise HTTPException(404) from None
            token = secrets.token_urlsafe(32)
            params = dict(tenant=actor.tenant, digest=digest(token), session=actor.session, run=run_id, rev=revision)
            conn.execute(text("DELETE FROM hosted_downloads WHERE expires<=now()"))
            expires = conn.scalar(text("""INSERT INTO hosted_downloads(tenant_id,token,session,run_id,revision,expires)
                VALUES(:tenant,:digest,:session,:run,:rev,now()+interval '4 minutes') RETURNING expires"""), params)
            return {"url": origin() + "/extensions/v1/downloads/" + token,
                    "expires_at": expires, "revision": revision}
    now = time.time()
    for old, item in list(tickets.items()):
        if item[0] <= now:
            tickets.pop(old, None)
    token = secrets.token_urlsafe(32)
    tickets[token] = (now+240, actor, run_id, revision)
    return {"url": "http://127.0.0.1:8000/extensions/v1/downloads/" + token,
            "expires_at": datetime.fromtimestamp(now+240, timezone.utc), "revision": revision}


@router.get("/v1/runs/{run_id}/report", operation_id="getReport")
def report(run_id: Identifier, actor: Reporter):
    return issue(actor, run_id)


@router.get("/extensions/v1/runs/{run_id}/reports/{revision}")
def archived(run_id: Identifier, revision: int, actor: Reporter):
    return issue(actor, run_id, revision)


@router.get("/extensions/v1/downloads/{ticket}")
def download(ticket: Identifier, actor: Reporter):
    with transaction(actor.tenant) as conn:
        if hosted():
            entry = conn.execute(text("""DELETE FROM hosted_downloads WHERE token=:token AND session=:session
                AND expires>now() RETURNING run_id,revision"""), dict(token=digest(ticket), session=actor.session)).first()
            if entry is None:
                raise HTTPException(404)
            run_id, revision = entry
        else:
            entry = tickets.get(ticket)
            if not entry or entry[0] <= time.time() or entry[1] != actor:
                raise HTTPException(404)
            _, _, run_id, revision = entry
        row = conn.execute(text("""
            SELECT object_id,digest FROM reports JOIN runs USING(tenant_id,run_id)
            WHERE tenant_id=:tenant AND (product_id=:product OR :hosted)
              AND run_id=:run_id AND revision=:revision
        """), scope(actor,run_id=run_id,revision=revision,hosted=hosted())).first()
    if not row:
        raise HTTPException(404)
    try:
        path = report_path(actor, run_id, row.object_id)
        data = hosted_objects.read(actor.tenant, run_id, path.name) if hosted() else path.read_bytes()
    except OSError:
        raise HTTPException(404 if hosted() else 503) from None
    if sha256(data).hexdigest() != row.digest:
        raise HTTPException(503)
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="MoonSentry-{run_id}-v{revision}.pdf"',
        "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox",
    })
