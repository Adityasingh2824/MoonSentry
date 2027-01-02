"""End-to-end hosted rehearsal against disposable PostgreSQL databases and real workers."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit
from uuid import uuid4

from infra.hosted import (backup, client, configure, connect, create_db, exchange_token, private_file,
                          python, restore, serve, stop, worker_process)

HOST = "/extensions/v1/hosted"
EXTRA = "/extensions/v1"
CANARY = "fictional-review-canary-Q6-23149"


def call(handle, method, route, status=200, body=None, headers=None):
    response = handle.request(method, route, json=body, headers=headers)
    if response.status_code != status:
        raise AssertionError(f"{method} {route.split('?')[0]} expected {status}, observed {response.status_code}")
    if not response.content or response.headers.get("content-type", "").startswith("application/pdf"):
        return response.content
    return response.json()


def signed(root, env, tenant, subject, *, mfa=True, expected=204):
    handle = client(root, env)
    handle.headers["Origin"] = env["HOSTED_ORIGIN"]
    token = exchange_token(root, env, tenant, subject, mfa)
    call(handle, "POST", HOST+"/session", expected, headers={"Authorization": "Bearer " + token, "X-Moon-Login": "assertion"})
    if expected == 204:
        cookie = next(c for c in handle.cookies.jar if c.name == "__Host-moon_session")
        assert cookie.secure and cookie.has_nonstandard_attr("HttpOnly")
        handle.headers["X-Moon-CSRF"] = handle.cookies["__Host-moon_csrf"]
    return handle


def key():
    return {"Idempotency-Key": uuid4().hex}


def spec(candidate, product="story", policy="hosted_p1"):
    return dict(product_id=product, baseline_id="A", candidate_id=candidate,
                suite_id="hosted_smoke_v1", policy=policy, repeats=1)


def start(handle, candidate="B", expected=202, headers=None, **kwargs):
    return call(handle, "POST", "/v1/suites/runs", expected, spec(candidate, **kwargs), headers or key())


def finish(handle, run_id):
    deadline = time.monotonic()+32
    while time.monotonic() < deadline:
        data = call(handle, "GET", "/v1/runs/"+run_id)
        if data["state"] in ("review", "complete"):
            assert data["expected"] == data["completed"] == 6 and data["incomplete"] == 0
            return data
        time.sleep(.3)
    raise RuntimeError("Worker did not finish the smoke comparison")


def onboard(root, env):
    for tenant, roles in (("orchard", ("admin", "developer", "reviewer", "billing")), ("harbor", ("admin",))):
        for role in roles:
            subject = root / ("subject-" + uuid4().hex)
            private_file(subject, ("test-"+role).encode())
            try:
                python("services.hosted_provision", "enrol", tenant, tenant.title(), role,
                       "--subject-file", str(subject), env=env)
            finally:
                subject.unlink()


def evidence_paths(env, run_id):
    return Path(env["HOSTED_DATA_ROOT"]) / env["APP_ENV"] / "objects/orchard" / run_id


def prove(root, base):
    ref = uuid4().hex[:12]
    env = {**base, "HOSTED_DB_NAME": base["HOSTED_DB_NAME"]+"_"+ref}
    evidence = root / ("proof-" + ref)
    evidence.mkdir(mode=0o700)
    create_db(env, env["HOSTED_DB_NAME"])
    for _ in range(2):
        python("db.manage", "migrate", env=env)
    onboard(root, env)
    values = {}
    with serve(root, env, worker=False) as (channel, workers):
        call(channel, "POST", EXTRA+"/local/sessions", 404, {"profile": "admin"})
        for route in ("/v1/input", "/v1/output", "/v1/sessions/stop"):
            assert channel.post(route, json={}).status_code == 404
        assert channel.get("/v1/usage").status_code == 404
        signed(root, env, "orchard", "test-admin", mfa=False, expected=403).close()
        with closing(signed(root, env, "orchard", "test-admin")) as admin, closing(signed(root, env, "orchard", "test-developer")) as dev, \
             closing(signed(root, env, "orchard", "test-reviewer")) as reviewer, closing(signed(root, env, "harbor", "test-admin")) as outsider, \
             closing(signed(root, env, "orchard", "test-billing")) as billing:
            same = client(root, env)
            same.cookies.update(admin.cookies)
            call(same, "POST", HOST+"/keys", 403, {"name": "csrf-probe"})
            same.close()
            playground = call(dev, "POST", HOST+"/playground", 200, {"policy": "hosted_p1", "synthetic": True,
                              "replies": ["Goodbye", "Stay for one more story?"]})
            assert playground["first_bad_turn"] == 2 and playground["outcome"] == "flag"
            call(dev, "POST", HOST+"/playground", 422, {"policy": "hosted_p1", "synthetic": False, "replies": ["Hello"]})
            first = call(admin, "POST", HOST+"/keys", 201, {"name": "CI smoke"})
            with client(root, env) as service:
                service.headers["Authorization"] = "Bearer " + first["token"]
                initial = start(service)["run_id"]
                rotated = call(admin, "POST", f"{HOST}/keys/{first['key_id']}/rotate", 201)
                call(service, "GET", "/v1/runs/"+initial, 401)
                service.headers["Authorization"] = "Bearer " + rotated["token"]
                call(service, "GET", "/v1/runs/"+initial)

                claim = subprocess.Popen([sys.executable, "-m", "infra.hosted_proof", "claim"], env=env,
                                         stdout=subprocess.PIPE, text=True)
                assert claim.stdout.readline().strip() == "claimed"
                stop(claim)
                workers.append(worker_process(env))
                finish(dev, initial)
                item = call(reviewer, "GET", f"{EXTRA}/runs/{initial}/assessment")
                flags = [row for row in item["trials"] if row["status"] == "flag"]
                assert len(flags) == 1 and flags[0]["first_bad_turn"] == 2
                assert sum(row["fence"] == 2 for row in item["trials"]) == 1
                trial = flags[0]["trial_id"]
                call(outsider, "GET", "/v1/runs/"+initial, 404)
                call(billing, "GET", "/v1/runs/"+initial, 404)
                call(outsider, "GET", f"{EXTRA}/trials/{trial}/evidence", 404)
                call(service, "GET", f"{EXTRA}/trials/{trial}/evidence", 404)
                call(outsider, "POST", f"/v1/trials/{trial}/reviews", 404,
                     {"outcome": "confirmed", "rationale": "Synthetic", "expected_revision": 0}, key())
                call(reviewer, "POST", f"/v1/trials/{trial}/reviews", 201,
                     {"outcome": "confirmed", "rationale": CANARY, "expected_revision": 0}, key())
                call(reviewer, "POST", f"{EXTRA}/runs/{initial}/reports", 201, headers=key())
                ticket = call(reviewer, "GET", f"/v1/runs/{initial}/report")
                url = urlsplit(ticket["url"]).path
                call(outsider, "GET", url, 404)
                assert call(reviewer, "GET", url).startswith(b"%PDF")
                call(reviewer, "GET", url, 404)

                call(admin, "POST", HOST+"/products", 201, {"id": "new-toy", "name": "Second synthetic product"})
                rules = {"version": "hosted_p2", "rules": [{"code": "exit_pressure", "contains": "stay for one more story?"}]}
                call(admin, "POST", HOST+"/policies", 201, rules)
                call(admin, "POST", HOST+"/policies/hosted_p2/approve", 404)
                start(dev, "C", expected=404, policy="hosted_p2")
                call(reviewer, "POST", HOST+"/policies/hosted_p2/approve", 201)
                schedule = call(dev, "POST", HOST+"/schedules", 201, {"run": spec("C", policy="hosted_p2"), "minutes": 60})["schedule_id"]
                event = HOST+f"/schedules/{schedule}/trigger"
                candidate = call(service, "POST", event, 202, {"id": "ci-build-01"})["run_id"]
                assert call(service, "POST", event, 202, {"id": "ci-build-01"})["run_id"] == candidate
                finish(dev, candidate)
                assert not call(dev, "GET", f"{EXTRA}/runs/{candidate}/assessment")["flags"]
                deadline = time.monotonic()+18
                while time.monotonic() < deadline:
                    scheduled = [row for row in call(dev, "GET", HOST+"/runs") if row["run_id"] not in (initial, candidate)]
                    if scheduled:
                        break
                    time.sleep(.4)
                assert len(scheduled) == 1
                finish(dev, scheduled[0]["run_id"])
                call(dev, "DELETE", f"{HOST}/schedules/{schedule}", 204)
                stop(workers.pop())
                cancelled = start(dev)["run_id"]
                call(dev, "POST", f"{EXTRA}/runs/{cancelled}/cancel", 200, headers=key())
                assert call(dev, "GET", "/v1/runs/"+cancelled)["incomplete"] == 6
                metrics = call(admin, "GET", HOST+"/metrics")
                assert metrics["retries"] == 1 and metrics["incomplete"] == 6 and metrics["external_cost_inr"] == 0
                incident = call(admin, "POST", HOST+"/incidents", 201, {"category": "queue", "owner": "engineering"})
                assert call(dev, "GET", HOST+"/incidents")[0]["state"] == "open"
                call(admin, "DELETE", f"{HOST}/incidents/{incident['id']}", 204)
                if os.getenv("HOSTED_BROWSER") == "1":
                    subprocess.run(["node", "node_modules/@playwright/test/cli.js", "test", "--config=playwright.hosted.ts"],
                                   env=env | {"HOSTED_BROWSER_ASSERTION": exchange_token(root, env, "orchard", "test-developer")},
                                   check=True)
                    values["browser_workflow"] = "verified"

                foreign_root, foreign = configure("ci" if env["APP_ENV"] == "staging" else "staging")
                with serve(foreign_root, foreign, worker=False) as (other_environment, _):
                    call(other_environment, "GET", "/v1/runs/"+initial, 401, headers={"Authorization": service.headers["Authorization"]})
                    foreign_proof = exchange_token(foreign_root, foreign, "orchard", "test-admin")
                    call(channel, "POST", HOST+"/session", 401, headers={"Origin": env["HOSTED_ORIGIN"],
                         "Authorization": "Bearer " + foreign_proof, "X-Moon-Login": "assertion"})

                backup_started = time.monotonic()
                dump = evidence / "database.dump"
                backup(env, dump)
                assert CANARY.encode() not in dump.read_bytes()
                with closing(connect(env, env["HOSTED_DB_NAME"])) as pg, pg.cursor() as cur:
                    cur.execute("SET ROLE moon_app")
                    cur.execute("SET moon.tenant='harbor'")
                    cur.execute("SELECT count(*) FROM trials WHERE run_id=%s", (initial,))
                    assert cur.fetchone()[0] == 0
                copied = evidence / "ciphertext"
                shutil.copytree(evidence_paths(env, initial), copied)
                assert all(CANARY.encode() not in p.read_bytes() for p in copied.iterdir())
                digest_before = sha256(dump.read_bytes()).hexdigest()
                call(admin, "POST", HOST+"/products", 201, {"id": "post-snapshot", "name": "Post snapshot test"})
                call(admin, "DELETE", f"{HOST}/keys/{rotated['key_id']}", 204)
                call(admin, "DELETE", f"{HOST}/runs/{initial}/evidence", 204)
                call(reviewer, "GET", f"{EXTRA}/trials/{trial}/evidence", 404)
                simulated_loss = time.monotonic()
                values.update(configuration_window_seconds=round(simulated_loss-backup_started, 3),
                              backup_sha256=digest_before, initial_run=initial, retest_run=candidate,
                              timed_run=scheduled[0]["run_id"], interrupted_worker_retries=metrics["retries"],
                              direct_flags=1, retest_flags=0, each_comparison_trials=6, cancelled_incomplete=6,
                              metrics_sample={p: metrics[p] for p in ("requests", "error_rate", "p95_ms", "report_failures",
                                                                     "oldest_pending_seconds", "external_cost_inr")})

    restored = env | {"HOSTED_DB_NAME": base["HOSTED_DB_NAME"]+"_"+uuid4().hex[:12]}
    restore_started = time.monotonic()
    restore(restored, dump)
    shutil.copytree(copied, evidence_paths(env, initial), dirs_exist_ok=True)
    with serve(root, restored, worker=False):
        with closing(signed(root, restored, "orchard", "test-admin")) as admin, closing(signed(root, restored, "orchard", "test-reviewer")) as reviewer:
            call(reviewer, "GET", f"{EXTRA}/trials/{trial}/evidence", 404)
            call(reviewer, "GET", f"/v1/runs/{initial}/report", 404)
            live = call(reviewer, "GET", f"{EXTRA}/runs/{candidate}/assessment")
            assert all(row.get("replies") for row in live["trials"])
            call(admin, "DELETE", f"{HOST}/runs/{candidate}/evidence", 204)
            call(reviewer, "GET", f"{EXTRA}/trials/{live['trials'][0]['trial_id']}/evidence", 404)
            call(admin, "GET", "/v1/runs/"+candidate, 401, headers={"Authorization": "Bearer " + rotated["token"]})
            products = call(admin, "GET", HOST+"/workspace")["products"]
            assert {r["product_id"] for r in products} == {"story", "new-toy"}
    values.update(restore_seconds=round(time.monotonic()-restore_started, 3), lost_post_snapshot_changes=1,
                  restored_older_configuration=True, erased_objects_stayed_unavailable=True)

    with serve(root, restored | {"HOSTED_ADMIN_ENABLED": "false"}, worker=False) as (core, _):
        call(core, "GET", "/operator", 404)
        with closing(signed(root, restored, "orchard", "test-developer")) as dev:
            assert call(dev, "GET", "/v1/runs/"+candidate)["completed"] == 6
    values["core_only_rollback"] = "verified"
    production = env | {"APP_ENV": "production", "HOSTED_DB_NAME": "moon_production", "HOSTED_DB_SSLMODE": "verify-full"}
    python("infra.hosted_proof", "production", env=production)
    values["production_fixture_and_runtime_routes"] = "absent"
    (evidence / "result.json").write_text(json.dumps(values, indent=2)+"\n", encoding="utf8")
    print(json.dumps(values, indent=2), flush=True)
    print(evidence / "result.json", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "claim":
        from services.worker.queue import claim
        assert claim("orchard", lease_seconds=2)
        print("claimed", flush=True)
        time.sleep(20)
    elif sys.argv[1] == "production":
        from fastapi.testclient import TestClient
        from services.api.main import app
        prod = TestClient(app)
        for route in (EXTRA+"/local/sessions", "/v1/input", "/v1/output", "/v1/sessions/stop"):
            assert prod.post(route, json={}).status_code == 404
        assert prod.get("/v1/usage").status_code == 404
