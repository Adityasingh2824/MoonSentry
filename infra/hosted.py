"""Native loopback staging profile for the hosted testing release."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
import time
from uuid import uuid4

import httpx
import jwt
import psycopg2
from psycopg2 import sql
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
from cryptography.x509.oid import NameOID

from infra.local import PG

ROOT = Path(".local/hosted").resolve()
PROFILES = {"ci": (55434, 8444), "staging": (55435, 8445)}
PY = sys.executable


def binary(name):
    default = PG if os.name == "nt" else Path("/usr/lib/postgresql/17/bin")
    executable = name + (".exe" if os.name == "nt" else "")
    for base in (Path(os.environ.get("PG_BIN", str(default))), default):
        if (base / executable).is_file():
            return base / executable
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"PostgreSQL utility {name} is missing. Set PG_BIN to its bin directory.")
    return Path(found)


def private_file(path, data):
    with path.open("xb") as out:
        os.chmod(path, 0o600)
        out.write(data)


def configure(profile):
    root = ROOT / profile
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    settings = root / "settings.json"
    if not settings.exists():
        db_port, api_port = PROFILES[profile]
        now = datetime.now(timezone.utc)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        identity = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "MoonSentry local staging")])
        cert = (x509.CertificateBuilder().subject_name(identity).issuer_name(identity).public_key(key.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
                .sign(key, hashes.SHA256()))
        fmt, enc, none = serialization.PrivateFormat.PKCS8, serialization.Encoding.PEM, serialization.NoEncryption()
        private_file(root / "tls.key", key.private_bytes(enc, fmt, none))
        private_file(root / "tls.crt", cert.public_bytes(enc))
        signer = ed25519.Ed25519PrivateKey.generate()
        private_file(root / "fixture-signing.key", signer.private_bytes(enc, fmt, none))
        jwk = jwt.algorithms.OKPAlgorithm.to_jwk(signer.public_key(), as_dict=True)
        private_file(root / "jwks.json", json.dumps({"keys": [jwk | {"kid": "rehearsal", "alg": "EdDSA", "use": "sig"}]}).encode())
        values = dict(APP_ENV=profile, MODEL_MODE="synthetic", LIVE_ENABLED="false", BILLING_MODE="disabled",
                      HOSTED_DB_HOST="127.0.0.1", HOSTED_DB_PORT=str(db_port), HOSTED_DB_NAME="moon_"+profile,
                      HOSTED_OWNER_PASSWORD=secrets.token_hex(32), HOSTED_APP_PASSWORD=secrets.token_hex(32),
                      HOSTED_IDP_ISSUER=f"https://{profile}.identity.invalid", HOSTED_IDP_AUDIENCE=f"moonsentry-{profile}",
                      HOSTED_IDP_ALGORITHM="EdDSA", HOSTED_IDP_JWKS=str(root / "jwks.json"),
                      HOSTED_ORIGIN=f"https://127.0.0.1:{api_port}", HOSTED_DATA_ROOT=str(ROOT / "data"))
        private_file(settings, json.dumps(values).encode())
    env = {**os.environ, **json.loads(settings.read_bytes())}
    return root, env


def connect(env, db="postgres"):
    return psycopg2.connect(host=env["HOSTED_DB_HOST"], port=env["HOSTED_DB_PORT"], dbname=db,
                            user="postgres", password=env["HOSTED_OWNER_PASSWORD"], connect_timeout=3)


def create_db(env, name):
    with closing(connect(env)) as pg:
        pg.autocommit = True
        with pg.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,))
            if not cur.fetchone():
                cur.execute(sql.SQL("CREATE DATABASE {} ").format(sql.Identifier(name)))


def cluster(root, env, start):
    data = root / "cluster"
    ctl = [binary("pg_ctl"), "-D", data, "-w"]
    pid = data / "postmaster.pid"
    if not start:
        if pid.exists():
            subprocess.run([*ctl, "stop", "-m", "fast"], check=True)
        return
    if not (data / "PG_VERSION").is_file():
        password = root / "init.pw"
        private_file(password, env["HOSTED_OWNER_PASSWORD"].encode())
        try:
            subprocess.run([binary("initdb"), "-D", data, "-U", "postgres", "-A", "scram-sha-256", "--pwfile", password,
                            "--locale=C", "-E", "UTF8"], check=True)
        finally:
            password.unlink()
    if not pid.exists():
        subprocess.run([*ctl, "start", "-l", root / "postgres.log", "-o",
                        f"-h 127.0.0.1 -p {env['HOSTED_DB_PORT']} -c log_statement=none "
                        "-c log_min_error_statement=panic -c log_parameter_max_length_on_error=0 -c log_connections=off"], check=True)
    with connect(env) as pg, pg.cursor() as cur:
        cur.execute("SHOW data_directory")
        if Path(cur.fetchone()[0]).resolve() != data:
            raise RuntimeError("Unexpected PostgreSQL instance")
    create_db(env, env["HOSTED_DB_NAME"])


def exchange_token(root, env, tenant, subject, mfa=True):
    if env["APP_ENV"] not in PROFILES:
        raise ValueError("Local fixture signing is unavailable")
    now = int(time.time())
    return jwt.encode(dict(iss=env["HOSTED_IDP_ISSUER"], aud=env["HOSTED_IDP_AUDIENCE"], sub=subject, moon_tenant=tenant,
                           iat=now, exp=now+120, amr=["mfa"] if mfa else ["pwd"], jti=uuid4().hex),
                      (root / "fixture-signing.key").read_bytes(), algorithm="EdDSA", headers={"kid": "rehearsal"})


def python(module, *args, env):
    subprocess.run([PY, "-m", module, *args], env=env, check=True)


def api_process(root, env, port):
    child_env = dict(env)
    child_env.pop("HOSTED_OWNER_PASSWORD", None)
    return subprocess.Popen([PY, "-m", "uvicorn", "services.api.main:app", "--host", "127.0.0.1", "--port", str(port),
                             "--ssl-keyfile", root / "tls.key", "--ssl-certfile", root / "tls.crt", "--no-access-log"],
                            env=child_env)


def worker_process(env):
    child_env = dict(env)
    child_env.pop("HOSTED_OWNER_PASSWORD", None)
    return subprocess.Popen([PY, "-m", "services.worker"], env=child_env)


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def client(root, env):
    context = ssl.create_default_context(cafile=str(root / "tls.crt"))
    return httpx.Client(base_url=env["HOSTED_ORIGIN"], verify=context, trust_env=False, timeout=8)


@contextmanager
def serve(root, env, *, worker=True):
    api = api_process(root, env, url_port(env))
    workers = []
    try:
        if worker:
            workers.append(worker_process(env))
        with client(root, env) as channel:
            deadline = time.monotonic()+25
            while time.monotonic() < deadline and api.poll() is None:
                try:
                    if channel.get("/readyz").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(.25)
            else:
                raise RuntimeError("Hosted readiness did not pass")
            yield channel, workers
    finally:
        for child in workers:
            stop(child)
        stop(api)


def url_port(env):
    return int(env["HOSTED_ORIGIN"].rsplit(":", 1)[1])


def backup(env, destination):
    db_args = ["-h", env["HOSTED_DB_HOST"], "-p", env["HOSTED_DB_PORT"], "-U", "postgres", "-d", env["HOSTED_DB_NAME"]]
    subprocess.run([binary("pg_dump"), *db_args, "-Fc", "-f", destination],
                   env={**env, "PGPASSWORD": env["HOSTED_OWNER_PASSWORD"]}, check=True)


def restore(env, source):
    if not env["HOSTED_DB_NAME"].startswith("moon_"+env["APP_ENV"]+"_"):
        raise RuntimeError("Restore requires a fresh named database")
    with closing(connect(env)) as pg:
        pg.autocommit = True
        with pg.cursor() as cur:
            cur.execute(sql.SQL("CREATE DATABASE {} ").format(sql.Identifier(env["HOSTED_DB_NAME"])))
    subprocess.run([binary("pg_restore"), "--exit-on-error", "--no-owner", "-h", env["HOSTED_DB_HOST"], "-p",
                    env["HOSTED_DB_PORT"], "-U", "postgres", "-d", env["HOSTED_DB_NAME"], source],
                   env={**env, "PGPASSWORD": env["HOSTED_OWNER_PASSWORD"]}, check=True)
    python("services.hosted_provision", "invalidate-after-restore", env=env)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("init", "down", "serve", "prove", "assertion", "migrate", "backup", "restore"))
    parser.add_argument("--profile", choices=PROFILES, default="staging")
    parser.add_argument("--file", type=Path)
    parser.add_argument("--tenant", default="orchard")
    parser.add_argument("--subject", default="test-admin")
    parser.add_argument("--no-mfa", action="store_true")
    args = parser.parse_args()
    root, env = configure(args.profile)
    if args.action == "down":
        return cluster(root, env, False)
    if args.action == "assertion":
        if not args.file:
            parser.error("Supply a private output file")
        private_file(args.file, exchange_token(root, env, args.tenant, args.subject, not args.no_mfa).encode())
        return
    if args.action == "init":
        cluster(root, env, True)
        python("db.manage", "migrate", env=env)
    elif args.action == "migrate":
        python("db.manage", "migrate", env=env)
    elif args.action == "serve":
        with serve(root, env):
            print("Hosted staging ready on " + env["HOSTED_ORIGIN"], flush=True)
            while True:
                time.sleep(1)
    elif args.action == "prove":
        from infra.hosted_proof import prove
        prove(root, env)
    elif args.action in ("backup", "restore"):
        if not args.file:
            parser.error("Supply a private backup file")
        if args.action == "backup":
            if args.file.exists():
                parser.error("Existing backup must be preserved")
            backup(env, args.file)
        else:
            env["HOSTED_DB_NAME"] += "_" + uuid4().hex[:12]
            restore(env, args.file)
            print(env["HOSTED_DB_NAME"])


if __name__ == "__main__":
    main()
