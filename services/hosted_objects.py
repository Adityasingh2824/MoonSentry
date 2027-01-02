"""Private file-backed object adapter. Restore ciphertext independently of key authority."""
import os
import re
import shutil
import time
from pathlib import Path
from uuid import uuid4

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from services.settings import environment, hosted


def root():
    if not hosted():
        raise RuntimeError("Hosted storage requires an isolated profile")
    directory = Path(os.environ["HOSTED_DATA_ROOT"]).resolve()
    return directory / environment()


def retention_days():
    days = int(os.getenv("HOSTED_RETENTION_DAYS", "30"))
    if not 1 <= days <= 90:
        raise RuntimeError("Invalid hosted retention")
    return days


def prefixes(tenant, run):
    if not re.fullmatch(r"[a-z0-9_-]{1,40}", tenant) or not re.fullmatch(r"run_[a-f0-9]{32}", run):
        raise FileNotFoundError("Unavailable")
    rel = Path(tenant) / run
    base = root()
    return base / "objects" / rel, base / "authority/keys" / rel, base / "authority/deleted" / rel


def file_path(path, name):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,90}\.(?:pdf|json)", name):
        raise FileNotFoundError("Unavailable")
    return path / name


def _atomic(path, payload, replace=False):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name("." + uuid4().hex)
    with tmp.open("xb") as handle:
        try:
            os.chmod(tmp, 0o600)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            handle.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        if replace:
            tmp.replace(path)
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def aad(tenant, run, name, timestamp):
    return f"{environment()}/{tenant}/{run}/{name}/".encode() + timestamp


def write(tenant, run, name, payload, *, replace=False):
    path, key, deleted = prefixes(tenant, run)
    if deleted.exists():
        raise FileNotFoundError("Unavailable")
    if not key.exists():
        try:
            _atomic(key, AESGCM.generate_key(bit_length=256))
        except FileExistsError:
            pass
    timestamp = int(time.time()).to_bytes(8, "big")
    nonce = os.urandom(12)
    encrypted = AESGCM(key.read_bytes()).encrypt(nonce, payload, aad(tenant, run, name, timestamp))
    obj = file_path(path, name)
    _atomic(obj, timestamp + nonce + encrypted, replace=replace)
    if deleted.exists():
        obj.unlink(missing_ok=True)
        key.unlink(missing_ok=True)
        raise FileNotFoundError("Unavailable")


def read(tenant, run, name):
    path, key, deleted = prefixes(tenant, run)
    if deleted.exists():
        raise FileNotFoundError("Unavailable")
    obj = file_path(path, name).read_bytes()
    timestamp, nonce = obj[:8], obj[8:20]
    if int.from_bytes(timestamp, "big") + retention_days()*86400 <= time.time():
        raise FileNotFoundError("Unavailable")
    try:
        data = AESGCM(key.read_bytes()).decrypt(nonce, obj[20:], aad(tenant, run, name, timestamp))
    except (InvalidTag, ValueError):
        raise FileNotFoundError("Unavailable") from None
    if deleted.exists():
        raise FileNotFoundError("Unavailable")
    return data


def erase(tenant, run):
    path, key, deleted = prefixes(tenant, run)
    if not deleted.exists():
        try:
            _atomic(deleted, b"deleted\n")
        except FileExistsError:
            pass
    key.unlink(missing_ok=True)
    if path.is_dir():
        shutil.rmtree(path)


def remove_uncommitted(tenant, run, name):
    path, _, _ = prefixes(tenant, run)
    file_path(path, name).unlink(missing_ok=True)


def erased(tenant, run):
    return prefixes(tenant, run)[2].exists()
