"""Run the previous offline binary on a disposable database before and after migration."""
from contextlib import closing
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
from zipfile import ZipFile

from psycopg2 import connect, sql

from infra.local import LOCAL, settings

PREVIOUS = "899e57a624f7e795058f26a8582506013c785383"


def smoke(run_id=None):
    from fastapi.testclient import TestClient

    from services.api.main import app
    from services.worker.queue import process

    headers = {"Authorization": "Bearer " + os.environ["CEDAR_TOKEN"]}
    payload = dict(product_id="story", baseline_id="A", candidate_id="B", suite_id="demo_v1", policy="demo_p1", repeats=1)
    with TestClient(app) as client:
        if not run_id:
            response = client.post("/v1/suites/runs", json=payload, headers=headers | {"Idempotency-Key": "compatibility"})
            assert response.status_code == 202
            run_id = response.json()["run_id"]
            while process("cedar"):
                pass
        result = client.get("/v1/runs/"+run_id, headers=headers)
        assert result.status_code == 200 and result.json()["completed"] == 20
        assert client.get("/readyz").status_code == 200
        print(run_id)


def main():
    root = LOCAL / "hosted" / ("previous-" + uuid4().hex[:12])
    root.mkdir(mode=0o700, parents=True)
    archive = root / "source.zip"
    subprocess.run(["git", "archive", "--format=zip", "--output", archive, PREVIOUS], check=True)
    with ZipFile(archive) as bundle:
        bundle.extractall(root)
    release = dict(settings(), MOON_DB="moon_rollback_" + uuid4().hex[:12])
    with closing(connect(host="127.0.0.1", port=55432, user="postgres", dbname="postgres",
                         password=release["POSTGRES_PASSWORD"])) as db:
        db.autocommit = True
        with db.cursor() as cur:
            cur.execute(sql.SQL("CREATE DATABASE {} ").format(sql.Identifier(release["MOON_DB"])))

    def execute(*args, cwd=None, capture=False):
        return subprocess.run([sys.executable, *args], cwd=cwd, env=release, check=True,
                              text=True, stdout=subprocess.PIPE if capture else None).stdout

    for step in ("migrate", "seed"):
        execute("-m", "db.manage", step, cwd=root)
    initial = execute_previous(root, release)
    execute("-m", "db.manage", "migrate")
    execute("-m", "db.manage", "migrate")
    run_id = initial.strip()
    assert execute_previous(root, release, run_id).strip() == run_id
    execute("-c", "from infra.hosted_compat import smoke; import sys; smoke(sys.argv[1])", run_id)
    print(f"Previous {PREVIOUS[:7]} and candidate read the same 20-trial run on 0003_hosted.")


def execute_previous(root, env, run_id=None):
    # The previous checkout supplies every service module. This driver supplies the smoke function only.
    current_driver = Path(__file__).resolve()
    command = ("import runpy,sys; sys.path.insert(0,'.'); "
               "runpy.run_path(sys.argv[1])['smoke'](sys.argv[2] or None)")
    return subprocess.run([sys.executable, "-c", command, current_driver, run_id or ""], cwd=root, env=env,
                          check=True, text=True, stdout=subprocess.PIPE).stdout


if __name__ == "__main__":
    main()
