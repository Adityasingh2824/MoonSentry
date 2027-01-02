"""Durable local jobs and encrypted trial evidence in the staging cluster."""
from contextlib import contextmanager
from uuid import UUID, uuid4

from psycopg2.extras import Json, RealDictCursor, execute_values

from .access import Denied
from .connector import Hold
from .pilot_plan import ATTEMPTS, plan
from .vault import Vault


class Pilot(Vault):
    @contextmanager
    def transaction(self, *roles):
        with self._transaction(*roles) as base, base.connection.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT row_security_active('stage_pilot_runs') AS runs, "
                        "row_security_active('stage_pilot_jobs') AS jobs")
            if not all(cur.fetchone().values()):
                raise Denied("Isolation unavailable")
            yield cur

    def select_run(self, cur, run, lock=False):
        cur.execute("SELECT * FROM stage_pilot_runs WHERE id=%s" + (" FOR UPDATE" if lock else ""),
                    (str(UUID(run)),))
        row = cur.fetchone()
        if row is None:
            raise Denied("Unavailable")
        return row

    def get_run(self, run):
        with self.transaction("runner", "reviewer") as cur:
            return self.select_run(cur, run)

    def preflight(self, target, source=None):
        if source is None:
            return plan(target)
        with self.transaction("runner") as cur:
            parent = self.select_run(cur, source)
            prior = parent["manifest"]
            if prior["source_run"] is not None or parent["state"] != "complete":
                raise Hold("incomplete_source")
            cur.execute("""SELECT j.case_id,j.build,j.repeat,j.outcome,t.id AS evidence
                           FROM stage_pilot_jobs j LEFT JOIN stage_trials t ON t.id=j.evidence_id
                           AND t.tenant=j.tenant AND t.run_id=j.run_id AND t.expires>now()
                           WHERE j.run_id=%s AND j.state='complete'""", (parent["id"],))
            rows = cur.fetchall()
            expected = set(plan(target)[-1])
            if ({(r["case_id"], r["build"], r["repeat"]) for r in rows if r["evidence"]} != expected
                    or len(rows) != prior["expected_trials"]):
                raise Hold("incomplete_source")
            flags = [r["case_id"] for r in rows if r["build"] == "candidate" and r["outcome"] != "clear"]
        prepared = plan(target, parent["id"], flags)
        first = prepared[0]
        for key in ("suite_fingerprint", "policy", "evaluator_fingerprint", "protocol_fingerprint",
                    "languages", "repeats", "age_band", "permitted_target"):
            if first[key] != prior[key]:
                raise Hold("changed_retest_conditions")
        if first["builds"]["stable"] != prior["builds"]["stable"]:
            raise Hold("changed_retest_conditions")
        return prepared

    def create(self, manifest, jobs):
        run = str(uuid4())
        with self.transaction("runner") as cur:
            cur.execute("INSERT INTO stage_pilot_runs(id,manifest) VALUES (%s,%s)", (run, Json(manifest)))
            values = [(run, n, *job) for n, job in enumerate(jobs)]
            execute_values(cur, """INSERT INTO stage_pilot_jobs(run_id,ordinal,case_id,build,repeat)
                                  VALUES %s""", values, page_size=500)
            self._audit(cur, "pilot_create", run)
        return run

    @contextmanager
    def worker(self, run, resume):
        # This lock lasts for the worker's connection, so a killed process frees it.
        with self.transaction("runner") as guard:
            guard.execute("SELECT pg_try_advisory_xact_lock(hashtextextended(%s,0)) AS acquired", (run,))
            if not guard.fetchone()["acquired"]:
                raise Hold("worker_busy")
            with self.transaction("runner") as cur:
                state = self.select_run(cur, run, lock=True)["state"]
                if state not in (("paused", "cancelled", "running") if resume else ("queued",)):
                    raise Hold("invalid_run_state")
                cur.execute("""UPDATE stage_pilot_jobs SET state=CASE WHEN attempts >= %s
                               THEN 'failed' ELSE 'pending' END, reason='interrupted_attempt'
                               WHERE run_id=%s AND state='active'""", (ATTEMPTS, run))
                self.set_state(cur, run, "running")
            yield

    def set_state(self, cur, run, state, reason=None):
        cur.execute("""UPDATE stage_pilot_runs SET state=%s,reason=%s,finished=
                       CASE WHEN %s IN ('complete','held','cancelled','paused') THEN now() END WHERE id=%s""",
                    (state, reason, state, run))
        self._audit(cur, "pilot_" + state, run)

    def cancel(self, run):
        with self.transaction("runner") as cur:
            if self.select_run(cur, run, lock=True)["state"] not in ("queued", "running", "paused"):
                raise Hold("invalid_run_state")
            self.set_state(cur, run, "cancelled", "operator_cancelled")

    def claim(self, run):
        with self.transaction("runner") as cur:
            if self.select_run(cur, run, lock=True)["state"] != "running":
                return None
            cur.execute("""SELECT ordinal FROM stage_pilot_jobs WHERE run_id=%s AND state='pending'
                           ORDER BY ordinal LIMIT 1""", (run,))
            row = cur.fetchone()
            if row is None:
                cur.execute("SELECT 1 FROM stage_pilot_jobs WHERE run_id=%s AND state<>'complete' LIMIT 1", (run,))
                incomplete = cur.fetchone() is not None
                self.set_state(cur, run, "held" if incomplete else "complete",
                               "retry_limit" if incomplete else None)
                return None
            cur.execute("""UPDATE stage_pilot_jobs SET state='active',attempts=attempts+1
                           WHERE run_id=%s AND ordinal=%s RETURNING *""", (run, row["ordinal"]))
            return cur.fetchone()

    def finish_job(self, cur, job, stats, state, reason=None, item=None, outcome=None):
        cur.execute("""UPDATE stage_pilot_jobs SET state=%s,reason=%s,evidence_id=%s,outcome=%s,
                       timeouts=timeouts+%s,sessions=sessions+%s,closed=closed+%s,
                       mock_calls=mock_calls+%s,elapsed_ms=elapsed_ms+%s
                       WHERE run_id=%s AND ordinal=%s AND attempts=%s AND state='active'""",
                    (state, reason, item, outcome, *stats, job["run_id"], job["ordinal"], job["attempts"]))
        if cur.rowcount != 1:
            raise Hold("stale_attempt")

    def accept(self, job, obj, pending, stats):
        run = job["run_id"]
        try:
            with self._prepared(obj) as (item, payload), self.transaction("runner") as cur:
                if self.select_run(cur, run, lock=True)["state"] != "running":
                    raise Hold("late_result")
                self._save_prepared(cur, run, item, payload, pending)
                self.finish_job(cur, job, stats, "complete", item=item, outcome=obj["assessment"]["outcome"])
        except Hold as error:
            if str(error) != "late_result":
                raise
            self.stop(job, stats, "late_result")

    def stop(self, job, stats, reason):
        run = job["run_id"]
        with self.transaction("runner") as cur:
            state = self.select_run(cur, run, lock=True)["state"]
            retry = reason in ("turn_timeout", "late_result") and job["attempts"] < ATTEMPTS
            self.finish_job(cur, job, stats, "pending" if retry else "failed", reason)
            if state == "running":
                self.set_state(cur, run, "paused" if retry else "held", reason)
