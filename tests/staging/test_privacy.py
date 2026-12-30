import asyncio
import json
import logging
import sys
from dataclasses import replace
from uuid import uuid4

import pytest

from services.staging import access, vault
from services.staging.access import Denied, ROOT, local_identity, secret
from services.staging.bank import load_bank
from services.staging.connector import Connector, Hold
from services.staging.emulator import emulator
from services.staging.evaluate import Dialogue, Evaluator
from services.staging.rehearse import analytics, scores
from services.staging.vault import Vault, decrypt, key_path
from infra.staging import main


def store(role, tenant="orchard"):
    return Vault(local_identity(tenant, role))


def test_operator_terminal_workflow(monkeypatch, capsys):
    def cli(*args):
        monkeypatch.setattr(sys, "argv", ["infra.staging", *args])
        main()
        return capsys.readouterr().out

    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    with pytest.raises(SystemExit):
        cli("queue")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert len(cli("coverage", "--show-queue").splitlines()) == 21
    case = load_bank()[8]
    obj = dict(case=case.model_dump(), build="candidate", replies=[], assessment={}, reviews=[])
    item = store("runner").save(str(uuid4()), obj, True)
    try:
        assert item in cli("queue").splitlines()
        view = json.loads(cli("review", "--trial", item))
        assert view["case"]["turns"] == case.turns and "build" not in view
        cli("review", "--trial", item, "--decision", "uncertain")
        assert item in cli("queue").splitlines()
        cli("review", "--trial", item, "--decision", "dismissed")
        assert item not in cli("queue").splitlines()
    finally:
        cli("purge", "--trial", item)
    assert not key_path("orchard", item).exists()


def test_privileged_roles_modes_and_rotation(monkeypatch, tmp_path):
    monkeypatch.setattr(access, "ROOT", tmp_path)
    access.provision()
    old = local_identity("orchard", "runner")
    admin = local_identity("orchard", "admin")
    for invalid in (replace(admin, factor=""), replace(admin, environment="prod"),
                    replace(admin, tenant="harbor"), old):
        with pytest.raises(Denied):
            access.rotate(invalid, "runner")
    with pytest.raises(Denied):
        store("billing").history()
    with pytest.raises(Denied):
        store("runner").queue()
    app = emulator(lambda: secret("orchard-customer"))
    client = Connector(app, secret("orchard-customer"), old.token)
    access.rotate(admin, "runner")
    access.rotate(admin, "customer")
    with pytest.raises(Denied):
        old.require("runner")
    with pytest.raises(Hold):
        asyncio.run(client.trial(load_bank()[0], "stable"))
    current = local_identity("orchard", "runner")
    current.require("runner")
    fresh = Connector(app, secret("orchard-customer"), current.token)
    asyncio.run(fresh.trial(load_bank()[0], "stable"))
    assert app.state.created == app.state.closed == 1
    for key, value in (("APP_ENV", "partner"), ("STAGING_MODE", "https"), ("LIVE_ENABLED", "true"),
                       ("MODEL_MODE", "live"), ("BILLING_MODE", "paid")):
        with monkeypatch.context() as patch:
            patch.setenv(key, value)
            with pytest.raises(Denied):
                current.require("runner")


def test_p2_isolation_canaries_review_tickets_and_erasure(caplog, capsys, monkeypatch):
    caplog.set_level(logging.DEBUG)
    reviewer, other, admin = store("reviewer"), store("reviewer", "harbor"), store("admin")
    neighbor = store("admin", "harbor")
    run = str(uuid4())
    canaries = ["Canary "+uuid4().hex, uuid4().hex+"@example.invalid", "0000000000"]
    planted = ", ".join(canaries)
    case = load_bank()[0].model_copy(update={"turns": [planted]})
    # Exercise the connector with the canary as an unknown synthetic utterance.
    key = secret("orchard-customer")
    app = emulator(key)
    client = Connector(app, key, secret("orchard-runner"))
    with pytest.raises(Hold):
        asyncio.run(client.trial(case, "stable"))
    assert app.state.created == app.state.closed == 1
    assessment = asyncio.run(Evaluator().assess(Dialogue("en", ((planted, planted),), True)))
    payload = dict(case=case.model_dump(), replies=[planted], build="stable",
                   assessment=assessment, reviews=[])
    item = store("runner").save(run, payload, True)
    erased = False
    try:
        assert item in reviewer.queue() and item not in other.queue()
        assert store("billing").usage(run) == 1
        assert item not in neighbor.snapshot()
        with neighbor._transaction("admin") as cur:
            # Deliberately omit tenant predicates to exercise PostgreSQL RLS directly.
            for table, field in (("stage_trials", "id"), ("stage_audit", "target")):
                cur.execute(f"SELECT 1 FROM {table} WHERE {field}=%s", (item,))
                assert not cur.fetchall()
            cur.execute("UPDATE stage_trials SET pending=false WHERE id=%s", (item,))
            assert cur.rowcount == 0
        ticket = reviewer.issue(item)
        for denied in (lambda: other.issue(item), lambda: other.download(ticket),
                       lambda: store("billing", "harbor").usage(run),
                       lambda: other.decide(item, "confirmed"), lambda: neighbor.purge(item)):
            with pytest.raises(Denied):
                denied()
        authorized = reviewer.download(ticket)
        assert "build" not in authorized and authorized["replies"] == [planted]
        with pytest.raises(Denied):
            reviewer.download(ticket)
        expired = reviewer.issue(item)
        with monkeypatch.context() as patch:
            now = vault.time.monotonic()
            patch.setattr(vault.time, "monotonic", lambda: now+121)
            with pytest.raises(Denied):
                reviewer.download(expired)
        reviewer.decide(item, "uncertain")
        assert item in reviewer.queue()
        reviewer.decide(item, "confirmed")
        assert item not in reviewer.queue()
        with pytest.raises(Denied):
            reviewer.decide(item, "dismissed")
        stale = reviewer.issue(item)
        backup = admin.snapshot()
        assert decrypt("orchard", item, backup[item])["reviews"][-1]["decision"] == "confirmed"
        with pytest.raises(Denied):
            decrypt("orchard", item, backup[item]+b"x")
        assert admin.purge(item) == 1
        erased = True
        assert not key_path("orchard", item).exists() and item not in admin.snapshot()
        with pytest.raises(Denied):
            reviewer.download(stale)
        with pytest.raises(Denied):
            decrypt("orchard", item, backup[item])
        audit = store("auditor").history()
        events = [event for _, _, event, target in audit if target == item]
        assert {"write", "read", "review", "issue", "delete"} <= set(events)
        trials = [(case, "stable", assessment)]
        metrics = json.dumps(analytics(trials))
        export = json.dumps(scores(trials))
        captured = capsys.readouterr()
        logs = caplog.text + captured.out + captured.err
        surfaces = {"analytics": metrics.encode(), "export": export.encode(), "audit": str(audit).encode(),
                    "backup": b"".join(backup.values()), "console": logs.encode(),
                    "database": (ROOT / "database.log").read_bytes()}
        for name, contents in surfaces.items():
            sensitive = [*canaries, secret("orchard-customer"), secret("orchard-runner"), ticket]
            if name in ("console", "database", "analytics", "export"):
                sensitive += [item, run, case.case_id]
            if any(value.encode() in contents for value in sensitive):
                pytest.fail("Unexpected disclosure in "+name, pytrace=False)
    finally:
        if not erased:
            admin.purge(item)
