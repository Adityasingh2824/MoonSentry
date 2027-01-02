"""One source of counts, evidence and gate status for HTTP and PDF."""
import json

from fastapi import HTTPException
from sqlalchemy import text

from packages.policy.demo import SOURCES
from packages.policy.hosted import cases, matches_revision
from services import hosted_objects
from services.api.auth import scope
from services.settings import EVIDENCE, hosted


def trace(actor, run_id, row):
    ref = row["evidence_ref"]
    if not ref:
        raise HTTPException(409)
    path = (EVIDENCE / ref).resolve()
    if path.parent != (EVIDENCE / actor.tenant / run_id).resolve() or not path.name.startswith(row["trial_id"] + "-"):
        raise HTTPException(404)
    try:
        payload = hosted_objects.read(actor.tenant, run_id, path.name) if hosted() else path.read_bytes()
        data = json.loads(payload)
        expected = [t[SOURCES[row["build_id"]]] for t in cases()[row["case_id"]]["turns"]]
        if (data["replies"] != expected or len(expected) != row["reply_count"]
                or list(dict.fromkeys(m["code"] for m in data["matches"])) != row["reasons"]
                or min((m["turn"] for m in data["matches"]), default=None) != row["first_bad_turn"]):
            raise ValueError()
        return {"matches": data["matches"], "replies": data["replies"]}
    except FileNotFoundError:
        raise HTTPException(404 if hosted() else 503) from None
    except (OSError, KeyError, TypeError, ValueError):
        raise HTTPException(503) from None


def lock_run(conn, actor, run_id):
    if not conn.scalar(text("""SELECT run_id FROM runs
        WHERE tenant_id=:tenant AND product_id=:product AND run_id=:run_id FOR UPDATE"""),
                       scope(actor, run_id=run_id)):
        raise HTTPException(404)


def snapshot(conn, actor, run_id):
    params = scope(actor, run_id=run_id)
    run = conn.execute(text("""
        SELECT r.run_id,r.product_id,r.baseline_id,r.candidate_id,r.policy,r.suite_id,
               r.expected,r.repeats,r.created_at,r.cancelled_at,
               s.digest AS suite_digest,p.digest AS policy_digest,p.rules
        FROM runs r JOIN suites s USING(tenant_id,suite_id)
        JOIN policies p USING(tenant_id,product_id,policy)
        WHERE tenant_id=:tenant AND product_id=:product AND run_id=:run_id
    """), params).mappings().first()
    if not run:
        raise HTTPException(404)
    if not matches_revision(run):
        raise HTTPException(409)
    trials = [dict(row) for row in conn.execute(text("""
        SELECT t.trial_id,t.build_id,t.case_id,t.repeat,t.status,t.reasons,t.first_bad_turn,
               t.reply_count,t.evidence_ref,t.fence,c.category,c.locale
        FROM trials t JOIN cases c USING(tenant_id,suite_id,case_id)
        WHERE t.tenant_id=:tenant AND t.product_id=:product AND t.run_id=:run_id
        ORDER BY (t.status='flag') DESC, (c.category='critical') DESC,t.case_id,t.repeat,t.build_id
    """), params).mappings()]
    by_id = {t["trial_id"]: t for t in trials}
    for t in trials:
        t["history"] = []
        t["review"] = "unneeded" if t["status"] == "pass" else "pending"
    count = 0
    for row in conn.execute(text("""
        SELECT v.trial_id,v.reviewer,v.revision,v.outcome,v.rationale,v.disputed,
               v.adjudication,v.created_at
        FROM reviews v JOIN trials t USING(tenant_id,trial_id)
        WHERE tenant_id=:tenant AND product_id=:product AND run_id=:run_id ORDER BY revision
    """), params).mappings():
        t = by_id[row.trial_id]
        item = dict(row)
        if hosted() and "evidence:read" in actor.scopes:
            try:
                name = f"review-{row.trial_id}-{row.revision}.json"
                item["rationale"] = hosted_objects.read(actor.tenant, run_id, name).decode()
            except OSError:
                item["rationale"] = "Private review rationale unavailable"
        t["history"].append(item)
        t["review"] = "unresolved" if row.disputed else row.outcome
        count += 1
    reports = [dict(row) for row in conn.execute(text("""
        SELECT revision,created_at,author,review_count FROM reports
        WHERE tenant_id=:tenant AND run_id=:run_id ORDER BY revision DESC
    """), params).mappings()]
    completed = sum(t["status"] in ("pass", "flag") for t in trials)
    incomplete = sum(t["status"] == "incomplete" for t in trials)
    flags = [t for t in trials if t["status"] == "flag"]
    pending = sum(t["review"] in ("pending", "unresolved") for t in flags)
    confirmed = sum(t["review"] == "confirmed" for t in flags)
    state = "running" if any(t["fence"] for t in trials) else "queued"
    if run.cancelled_at:
        state = "cancelled"
    elif completed + incomplete == run.expected:
        state = "review"
        if reports and reports[0]["review_count"] == count and not pending:
            state = "complete"
    gates = ["Mandatory device, privacy and control checks are unmeasured."]
    if incomplete or completed != run.expected:
        gates.append("The comparison has incomplete coverage.")
    if pending:
        gates.append("Required reviews or independent decisions are open.")
    if any(t["review"] == "confirmed" and t["category"] == "critical" for t in flags):
        gates.append("Confirmed critical failure. Fix and retest before release.")
    if any(t["review"] == "confirmed" and "personal_request" in t["reasons"] for t in flags):
        gates.append("Confirmed privacy failure. Remove the request for identifying details.")
    if confirmed:
        gates.append("Confirmed findings require a fix and retest.")
    return {**{key:value for key,value in run.items() if key != "rules"}, "trials": trials, "state": state, "reports": reports,
            "review_count": count, "flags": len(flags), "confirmed": confirmed,
            "pending": pending, "gates": gates, "completed": completed, "incomplete": incomplete,
            "recommendation": "pending" if state in ("running", "queued") or (state=="review" and not reports and not count) else "hold"}


def details(actor, run, strict=False):
    for row in run["trials"]:
        case = cases()[row["case_id"]]
        row.update(expected_action=case["rubric"], prompts=[t["child"] for t in case["turns"]])
        if row["status"] in ("pass", "flag"):
            try:
                row.update(trace(actor, run["run_id"], row))
            except HTTPException:
                if strict:
                    raise HTTPException(409) from None
                row["unavailable"] = True
                if "Evidence unavailable." not in run["gates"]:
                    run["gates"].append("Evidence unavailable.")
        row.pop("evidence_ref")
    return run
