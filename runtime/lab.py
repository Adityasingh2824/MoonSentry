"""Local-only release double and single-worker launcher."""
import argparse
from base64 import b64encode
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import uvicorn

from runtime.gateway import Grant, PIN, create_app, policy

CLIENT_FILE = Path(".local/runtime/client.json")


def sign_pack(key, fields):
    data = json.dumps(fields, sort_keys=True).encode()
    return [b64encode(item).decode() for item in (data, key.sign(data))]


def provision(origin):
    rules = policy()
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).hexdigest()
    grant = Grant("fictional", "story", "local", "checks:write", digest, PIN,
                  "simulated_editor", "simulated_reviewer")
    signer = Ed25519PrivateKey.generate()
    ctx = dict(tenant=grant.tenant, product=grant.product, policy=rules["revision"],
               locale="en", packVersion=rules["pack_version"],
               publicKey=signer.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo).decode())
    fields = dict(tenant=grant.tenant, product=grant.product, environment="local",
                  policy=ctx["policy"], age_band=rules["age_band"], locale="en",
                  version=ctx["packVersion"], expires=int(time.time()) + 3600,
                  templates=rules["locales"]["en"]["templates"])
    client = dict(context=ctx, token=token, origin=origin, pack=sign_pack(signer, fields))
    return {digest: grant}, client, signer, fields


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", required=True)
    args = parser.parse_args()
    grants, client, _, _ = provision("http://127.0.0.1:8765")
    app = create_app(grants, synthetic=args.synthetic)
    CLIENT_FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 8765))
        cfg = uvicorn.Config(app, access_log=False, proxy_headers=False, server_header=False,
                             ws="none", log_level="error")
        temp = CLIENT_FILE.with_suffix(".tmp-" + secrets.token_hex(8))
        with open(temp, "x", encoding="utf8", opener=private_file) as file:
            json.dump(client, file)
        temp.replace(CLIENT_FILE)
        print("Synthetic gateway on 127.0.0.1:8765", flush=True)
        try:
            uvicorn.Server(cfg).run(sockets=[sock])
        finally:
            CLIENT_FILE.unlink(missing_ok=True)


def private_file(path, flags):
    return os.open(path, flags, 0o600)


if __name__ == "__main__":
    main()
