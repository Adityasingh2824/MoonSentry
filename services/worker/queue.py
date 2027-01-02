import json
from uuid import uuid4

from sqlalchemy import text

from packages.policy.hosted import simulate
from services import hosted_objects
from services.settings import EVIDENCE, hosted
from services.store import transaction


def claim(tenant, lease_seconds=30):
    with transaction(tenant) as conn:
        conn.execute(text("""
            UPDATE trials SET status='incomplete', lease_until=NULL
            WHERE tenant_id=:tenant AND status='running' AND fence=3
              AND lease_until <= clock_timestamp()
        """), {"tenant": tenant})
        row = conn.execute(text("""
            WITH next_job AS (
                SELECT tenant_id, trial_id FROM trials
                WHERE tenant_id=:tenant AND fence<3 AND
                  ((status='pending' AND available_at <= now()) OR
                   (status='running' AND lease_until <= now()))
                ORDER BY available_at, trial_id
                LIMIT 1 FOR UPDATE SKIP LOCKED
            ), claimed AS (
                UPDATE trials t SET status='running', fence=fence+1,
                    lease_until=clock_timestamp()+make_interval(secs => :seconds)
                FROM next_job j WHERE t.tenant_id=j.tenant_id AND t.trial_id=j.trial_id
                RETURNING t.*
            )
            SELECT c.*, s.digest AS suite_digest, p.digest AS policy_digest, p.rules
            FROM claimed c JOIN runs r USING(tenant_id,run_id,product_id,suite_id)
            JOIN suites s USING(tenant_id,suite_id)
            JOIN policies p USING(tenant_id,product_id,policy)
        """), dict(tenant=tenant, seconds=lease_seconds)).mappings().first()
        return dict(row) if row else None


CURRENT = """
    WHERE tenant_id=:tenant_id AND trial_id=:trial_id AND fence=:fence
      AND status='running' AND lease_until > clock_timestamp()
"""


def fail(job, transient):
    retry = transient and job["fence"] < 3
    with transaction(job["tenant_id"]) as conn:
        return conn.execute(text("""
            UPDATE trials SET status=:new_status, lease_until=NULL,
                available_at=clock_timestamp()+make_interval(secs => :delay)
        """ + CURRENT), {**job, "new_status": "pending" if retry else "incomplete",
                         "delay": 2 ** (job["fence"] - 1)}).rowcount == 1


def finish(job, result):
    # Never overwrite a committed object, even if another attempt wins the race.
    tenant = job["tenant_id"]
    ref = f"{tenant}/{job['run_id']}/{job['trial_id']}-{uuid4().hex}.json"
    path = EVIDENCE / ref
    with transaction(tenant) as conn:
        if not conn.scalar(text("SELECT 1 FROM trials " + CURRENT + " FOR UPDATE"), job):
            return False
        data = {"replies": result.replies, "matches": result.matches}
        if hosted():
            hosted_objects.write(tenant, job["run_id"], path.name, json.dumps(data).encode())
        else:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with path.open("x", encoding="utf8") as dest:
                json.dump(data, dest)
        accepted = conn.execute(text("""
            UPDATE trials SET status=:outcome, lease_until=NULL, reasons=:codes,
                first_bad_turn=:first, reply_count=:count, evidence_ref=:ref
        """ + CURRENT), {**job, "outcome": "flag" if result.matches else "pass",
                         "codes": result.reasons, "first": result.first_bad_turn,
                         "count": len(result.replies), "ref": ref}).rowcount == 1
        if not accepted:
            if hosted():
                hosted_objects.remove_uncommitted(tenant, job["run_id"], path.name)
            else:
                path.unlink()
        return accepted


def process(tenant):
    job = claim(tenant)
    if not job:
        return False
    try:
        result = simulate(job)
    except (ValueError, KeyError, TypeError):
        fail(job, transient=False)
    except OSError:
        fail(job, transient=True)
    else:
        try:
            finish(job, result)
        except OSError:
            fail(job, transient=True)
    return True
