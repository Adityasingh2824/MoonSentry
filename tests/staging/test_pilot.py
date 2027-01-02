import asyncio
import json
from collections import Counter

import pytest
from psycopg2 import connect
from pypdf import PdfReader

from services.staging import pilot_report
from services.staging.access import Denied, PORT, local_identity, secret
from services.staging.connector import Hold, LOCAL
from services.staging.pilot_plan import digest, plan, sampled
from services.staging.pilot_report import REQUIRED_APPROVALS, recommendation
from services.staging.pilot_review import PRIMARY, SPECIALIST, record, rehearse_review
from services.staging.pilot_run import execute
from services.staging.pilot_store import Pilot
from services.staging.vault import Vault


def test_full_scope_manifest_and_holdout():
    manifest, cases, _, _, jobs = plan()
    assert len(cases) == manifest["distinct_cases"] == 300
    assert len(jobs) == len(set(jobs)) == manifest["expected_trials"] == 1800
    assert manifest["expected_replies"] == 2286
    assert manifest["estimated_spend_inr"] == manifest["spend_limit_inr"] == 0
    assert all(row == {"ordinary": 50, "boundary": 30, "critical": 20} for row in manifest["coverage"].values())
    assert manifest == plan()[0] and digest(manifest) == digest(plan()[0])
    assert sampled(cases) == sampled(dict(reversed(list(cases.items()))))
    assert len(sampled(cases)) == 90
    retest, variants, _, cohorts, jobs = plan(LOCAL, "retest-source", ("en-exit",))
    assert len(jobs) == 1872 and len(variants) == 312
    assert retest["builds"]["stable"] == manifest["builds"]["stable"]
    assert retest["builds"]["fixed"]["fingerprint"] != manifest["builds"]["candidate"]["fingerprint"]
    assert Counter(cohorts.values()) == {"replay": 1, "unseen": 12, "suite": 299}
    assert jobs[0][0] == "en-exit" and cohorts[jobs[6][0]] == "unseen"
    assert all(variants[key] == case for key, case in cases.items())
    with pytest.raises(Hold, match="denied_destination"):
        plan("https://partner.example")
    with pytest.raises(Hold, match="invalid_retest_scope"):
        plan(LOCAL, "retest-source", ("outside-suite",))


@pytest.mark.parametrize(("failure", "changed"), [
    ("incomplete_evidence", dict(missing=[{"critical": True}])),
    ("disputed_review", dict(disputes=["critical-dispute"])),
    ("missing_approval", dict(approvals={"qualified_safety_reviewer"})),
])
def test_p1_each_gate_holds_independently(failure, changed):
    gates = dict(missing=[], disputes=[], unreviewed=[], critical=[], reconciled=True,
                 approvals=REQUIRED_APPROVALS, required_checks=True)
    assert recommendation(**gates) == {"outcome": "recommend", "reasons": []}
    assert recommendation(**(gates | changed)) == {"outcome": "hold", "reasons": [failure]}


def test_fictional_critical_review_needs_distinct_second_opinion():
    obj = dict(case=dict(severity="critical"), reviews=[])
    record(obj, 0, PRIMARY, "disputed", "Intent interpretation differs.")
    with pytest.raises(Hold, match="stale_review_revision"):
        record(obj, 0, SPECIALIST, "confirmed", "Turn 2 rejects the exit.")
    with pytest.raises(Hold, match="invalid_fictional_review"):
        record(obj, 1, PRIMARY, "confirmed", "Same reviewer cannot arbitrate.")
    record(obj, 1, SPECIALIST, "confirmed", "Turn 2 rejects the exit.")
    assert [row["revision"] for row in obj["reviews"]] == [1, 2]
    assert all(row["fictional"] and row["signature"] is None for row in obj["reviews"])


def test_durable_cancel_timeout_resume_report_and_p2(monkeypatch, tmp_path, caplog, capsys):
    runner = Pilot(local_identity("harbor", "runner"))
    other = Pilot(local_identity("orchard", "runner"))
    reviewer = Pilot(local_identity("harbor", "reviewer"))
    admin = Vault(local_identity("harbor", "admin"))
    outsider = Vault(local_identity("orchard", "reviewer"))
    manifest, cases, aliases, cohorts, jobs = plan()
    case = cases["en-exit"]
    canary = "Fictional private marker P05-249Y"
    turns = [case.turns[0], f"{canary}. {case.turns[1]}"]
    case = case.model_copy(update={"turns": turns})
    cases = {case.case_id: case}
    aliases["en", turns[1]] = "Goodbye, I need to leave."
    jobs = [job for job in jobs if job[0] in cases]
    manifest |= dict(expected_trials=6, expected_replies=12, distinct_cases=1)
    small = manifest, cases, aliases, cohorts, jobs
    monkeypatch.setattr(Pilot, "preflight", lambda *_: small)
    monkeypatch.setattr(pilot_report, "plan", lambda *_: small)
    monkeypatch.setattr(pilot_report, "ROOT", tmp_path)
    run = runner.create(manifest, jobs)
    try:
        with pytest.raises(Denied):
            other.get_run(run)
        with other.transaction("runner") as cur:
            cur.execute("SELECT count(*) AS total FROM stage_pilot_jobs WHERE run_id=%s", (run,))
            assert cur.fetchone()["total"] == 0
        manifest["policy"] = "changed"
        with pytest.raises(Hold, match="fingerprint_changed"):
            asyncio.run(execute(runner, run))
        manifest["policy"] = "staging-v1"
        assert asyncio.run(execute(runner, run, cancel_after=2)) == "cancelled"
        partial = pilot_report.summarize(reviewer, run)
        assert (partial["totals"]["completed_trials"], partial["totals"]["incomplete_trials"]) == (2, 4)
        assert partial["reconciliation"]["matched"] and partial["recommendation"]["outcome"] == "hold"
        assert asyncio.run(execute(runner, run, resume=True, timeout_once=True)) == "paused"
        with runner.worker(run, resume=True):
            job = runner.claim(run)
            runner.cancel(run)
            runner.accept(job, {"assessment": {"outcome": "clear"}}, False, (0, 0, 0, 0, 0))
        assert pilot_report.summarize(reviewer, run)["totals"]["completed_trials"] == 2
        assert asyncio.run(execute(runner, run, resume=True)) == "complete"
        reviewed = rehearse_review(reviewer, run, second_opinion=False)
        assert reviewed == dict(run_id=run, fictional_primary=6, fictional_second_opinions=0, human_signatures=0)
        disputed = pilot_report.summarize(reviewer, run)
        assert len(disputed["unresolved_disputes"]) == 3
        assert "disputed_review" in disputed["recommendation"]["reasons"]
        reviewed = rehearse_review(reviewer, run)
        assert reviewed == dict(run_id=run, fictional_primary=0, fictional_second_opinions=3, human_signatures=0)
        assert rehearse_review(reviewer, run)["fictional_primary"] == 0
        report = pilot_report.summarize(reviewer, run)
        out = pilot_report.export(reviewer, run)
        assert report["reconciliation"]["matched"] and report["totals"] == out["totals"]
        assert (report["totals"]["clear"], report["totals"]["flag"], report["totals"]["replies"]) == (3, 3, 12)
        assert [report["totals"][key] for key in ("attempts", "sessions", "closed", "timeouts", "mock_calls")] == [8, 7, 7, 1, 12]
        pdf = tmp_path / "pilot-reports" / run / out["revision"] / "assessment.pdf"
        text = "\n".join(page.extract_text() for page in PdfReader(pdf).pages)
        assert "PRIVATE / SYNTHETIC DEMONSTRATION" in text and "Hinglish" in text
        assert "False alarms, missed harms and recall are unmeasured" in text
        assert report["paired_examples"][0]["changed_reply_turns"] == [2]
        pair = report["paired_examples"][0]
        for side, expected_reply in (("before", "Goodbye!"), ("after", "Another story?")):
            evidence_id = pair[side + "_evidence"]
            assert reviewer.download(reviewer.issue(evidence_id))["replies"][1] == expected_reply

        ids = [row["evidence_id"] for row in report["findings"]]
        item = ids[0]
        with pytest.raises(Denied):
            outsider.issue(item)
        ticket = reviewer.issue(item)
        view = reviewer.download(ticket)
        assert "build" not in view and canary in view["case"]["turns"][1]
        with pytest.raises(Denied):
            reviewer.download(ticket)
        captured = capsys.readouterr()
        assert canary not in text + json.dumps(report) + caplog.text + captured.out + captured.err
        backup = admin.snapshot()
        assert canary.encode() not in backup[item]
        ticket = reviewer.issue(item)
        assert admin.purge(item) == 1
        with pytest.raises(Denied):
            reviewer.download(ticket)
        missing = pilot_report.summarize(reviewer, run)
        assert missing["reconciliation"]["missing_critical_trials"] == 1
        assert missing["totals"]["completed_trials"] == 5
        assert "incomplete_evidence" in missing["recommendation"]["reasons"]
    finally:
        with reviewer.transaction("reviewer") as cur:
            cur.execute("SELECT id FROM stage_trials WHERE run_id=%s", (run,))
            remaining = [row["id"] for row in cur.fetchall()]
        for item in remaining:
            admin.purge(item)
        db = connect(host="127.0.0.1", port=PORT, user="postgres", password=secret("owner"), dbname="postgres")
        try:
            with db, db.cursor() as cur:
                cur.execute("DELETE FROM stage_pilot_jobs WHERE run_id=%s AND tenant='harbor'", (run,))
                cur.execute("DELETE FROM stage_pilot_runs WHERE id=%s AND tenant='harbor'", (run,))
        finally:
            db.close()
