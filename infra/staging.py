"""Sandbox lifecycle and local CLI. Run with the repository's Python 3.11 venv."""
import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path

from psycopg2 import Error as DatabaseError, connect, sql

from infra.local import PG
from services.staging.access import PORT, ROOT, TENANTS, check_mode, provision, secret, Denied

BIN = PG if os.name == "nt" else Path(os.getenv("PG_BIN", "/usr/lib/postgresql/17/bin"))
DATA = (ROOT / "cluster").resolve()


def cluster(action):
    ctl = [BIN / "pg_ctl", "-D", DATA, "-w"]
    if action == "down":
        if (DATA / "postmaster.pid").exists():
            subprocess.run([*ctl, "stop", "-m", "fast"], check=True)
        return
    provision()
    if not (DATA / "PG_VERSION").exists():
        subprocess.run([BIN / "initdb", "-D", DATA, "-U", "postgres", "-A", "scram-sha-256",
                        "--pwfile", (ROOT / "secrets/owner").resolve(), "--locale=C", "-E", "UTF8"], check=True)
    if not (DATA / "postmaster.pid").exists():
        subprocess.run([*ctl, "start", "-l", (ROOT / "database.log").resolve(), "-o",
                        f"-p {PORT} -h 127.0.0.1 -c log_statement=none -c log_min_error_statement=panic "
                        "-c log_parameter_max_length_on_error=0"], check=True)
    admin = connect(host="127.0.0.1", port=PORT, user="postgres", password=secret("owner"),
                    dbname="postgres", connect_timeout=3)
    try:
        with admin, admin.cursor() as cur:
            cur.execute("SHOW data_directory")
            if Path(cur.fetchone()[0]).resolve() != DATA:
                raise RuntimeError("Unexpected database")
            cur.execute("REVOKE ALL ON DATABASE postgres FROM PUBLIC")
            for tenant in TENANTS:
                cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (tenant,))
                if not cur.fetchone():
                    cur.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD %s")
                                .format(sql.Identifier(tenant)), (secret(tenant+"-db"),))
                cur.execute(sql.SQL("GRANT CONNECT ON DATABASE postgres TO {}").format(sql.Identifier(tenant)))
            cur.execute(Path("db/staging_v1.sql").read_text("utf8"))
            cur.execute(Path("db/staging_pilot_v1.sql").read_text("utf8"))
    finally:
        admin.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("up", "down", "test", "demo", "coverage", "queue", "purge", "review", "rotate"))
    parser.add_argument("--bank", type=Path)
    parser.add_argument("--show-queue", action="store_true")
    parser.add_argument("--repeats", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--credential", choices=("customer", "runner"))
    parser.add_argument("--trial")
    parser.add_argument("--decision", choices=("confirmed", "dismissed", "uncertain"))
    opts = parser.parse_args()
    if opts.action in ("up", "down"):
        return cluster(opts.action)
    if opts.action == "test":
        check_mode()
        sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", "tests/staging", "--tb=short"]))
    from services.staging.rehearse import command
    try:
        check_mode()
        asyncio.run(command(opts))
    except (Denied, ValueError, OSError, DatabaseError):
        sys.exit("Staging command unavailable. Check access, arguments and synthetic bank.")


if __name__ == "__main__":
    main()
