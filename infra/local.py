"""Run from the repository root with Python 3.11. No secrets go to Next.js."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener

LOCAL = Path(".local").resolve()
ENV = LOCAL / "offline.env"
PY = Path(".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python").resolve()
PG = LOCAL / "pg/node_modules/@embedded-postgres/windows-x64/native/bin"
DATA = LOCAL / "db"
STOP = LOCAL / "stop"
RUNNING = LOCAL / "running"
COMPOSE = ["docker", "compose", "--env-file", ENV, "-f", "infra/compose.yaml"]


def run(*cmd, env=None):
    subprocess.run(cmd, check=True, env=env)


def setup(native):
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    if not ENV.exists():
        with ENV.open("x", encoding="utf8") as dest:
            for line in Path(".env.example").read_text().splitlines():
                if line.endswith("="):
                    line += secrets.token_hex(32)
                print(line, file=dest)
        ENV.chmod(0o600)
    if not PY.exists():
        run(sys.executable, "-m", "venv", ".venv")
    run(PY, "-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.lock")
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not Path("node_modules/next").exists():
        run(npm, "ci", "--no-audit", "--no-fund")
    if native:
        if os.name != "nt":
            sys.exit("--native requires Windows x64")
        if not (PG / "pg_ctl.exe").exists():
            run(npm, "install", "--prefix", LOCAL / "pg", "--ignore-scripts", "--no-audit",
                "--no-fund", "--save-exact", "@embedded-postgres/windows-x64@17.12.0-beta.19")
    else:
        run(*COMPOSE, "pull", "db")


def settings():
    values = dict(line.split("=", 1) for line in ENV.read_text().splitlines()
                  if line and not line.startswith("#"))
    for key in ("APP_ENV", "MODEL_MODE", "LIVE_ENABLED", "BILLING_MODE"):
        if key in os.environ:
            values[key] = os.environ[key]
    from services.settings import require_fixture
    # Validate the effective modes before starting any processes.
    os.environ.update({k: values[k] for k in ("APP_ENV", "MODEL_MODE", "LIVE_ENABLED", "BILLING_MODE")})
    require_fixture()
    return {**os.environ, **values, "MOON_DB": "moonsentry", "CONSOLE_GATEWAY": secrets.token_hex(32)}


def postgres(up, native, env):
    if not native:
        run(*COMPOSE, *(["up", "-d", "--wait"] if up else ["down"]))
        return
    ctl = [PG / "pg_ctl.exe", "-D", DATA]
    if not up:
        if (DATA / "postmaster.pid").exists():
            run(*ctl, "stop", "-m", "fast", "-w")
        return
    if not (DATA / "PG_VERSION").exists():
        pw = LOCAL / "init.pw"
        pw.write_text(env["POSTGRES_PASSWORD"], encoding="ascii")
        try:
            run(PG / "initdb.exe", "-D", DATA, "-U", "postgres", "-A", "scram-sha-256",
                "--pwfile", pw, "--locale=C", "-E", "UTF8")
        finally:
            pw.unlink()
    if not (DATA / "postmaster.pid").exists():
        run(*ctl, "start", "-w", "-l", LOCAL / "postgres.log", "-o", "-h 127.0.0.1 -p 55432")
    run(PY, "-m", "infra.create_db", env=env)


def up(native, env):
    with RUNNING.open("x"):
        pass
    children = []
    try:
        postgres(True, native, env)
        for step in ("migrate", "seed"):
            run(PY, "-m", "db.manage", step, env=env)
        app_env = env.copy()
        del app_env["POSTGRES_PASSWORD"]
        worker_env = {k: v for k, v in app_env.items() if not k.endswith("_TOKEN") and k != "CONSOLE_GATEWAY"}
        children.append(subprocess.Popen([PY, "-m", "services.worker"], env=worker_env))
        children.append(subprocess.Popen([PY, "-m", "uvicorn", "services.api.main:app",
                                          "--host", "127.0.0.1", "--port", "8000",
                                          "--no-access-log"], env=app_env))
        children.append(subprocess.Popen(["node", "node_modules/next/dist/bin/next", "dev",
                                          "--hostname", "127.0.0.1", "--port", "3000"],
                                         env={**os.environ, "NEXT_TELEMETRY_DISABLED": "1",
                                              "CONSOLE_GATEWAY": env["CONSOLE_GATEWAY"]}))
        local_http = build_opener(ProxyHandler({}))
        waiting = {"http://127.0.0.1:8000/readyz", "http://127.0.0.1:3000/"}
        deadline = time.monotonic() + 150
        while not STOP.exists():
            if any(p.poll() is not None for p in children):
                raise RuntimeError("Service exited")
            if waiting:
                if time.monotonic() > deadline:
                    raise RuntimeError("Readiness timed out")
                for url in waiting.copy():
                    try:
                        with local_http.open(url, timeout=5) as response:
                            if response.status == 200:
                                waiting.remove(url)
                    except OSError:
                        pass
                if not waiting:
                    print("Ready on 127.0.0.1 ports 3000 and 8000", flush=True)
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
            child.wait(timeout=15)
        RUNNING.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup", "up", "migrate", "seed", "test", "demo", "down", "e2e"])
    parser.add_argument("--native", action="store_true", help="Use portable PostgreSQL on Windows x64")
    args = parser.parse_args()
    if args.action == "setup":
        return setup(args.native)
    env = settings()
    if args.action == "up":
        up(args.native, env)
    elif args.action == "down":
        if RUNNING.exists():
            STOP.touch()
            for _ in range(60):
                if not RUNNING.exists():
                    break
                time.sleep(0.5)
            else:
                sys.exit("Supervisor did not exit. Check .local/running")
        postgres(False, args.native, env)
    elif args.action == "e2e":
        run("node", "node_modules/@playwright/test/cli.js", "test", "--config=playwright.console.ts")
        run(PY, "-m", "infra.verify_report")
    elif args.action == "test":
        run(PY, "-m", "pytest", "-q", "tests/offline", env=env)
    elif args.action == "demo":
        run(PY, "-X", "utf8", "-m", "infra.demo", env={"CEDAR_TOKEN": env["CEDAR_TOKEN"], **{
            k: v for k, v in os.environ.items() if not k.endswith("_TOKEN")}})
    else:
        run(PY, "-m", "db.manage", args.action, env=env)


if __name__ == "__main__":
    main()
