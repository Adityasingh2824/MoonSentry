"""Local identity and secret-manager substitutes. No on-disk partner credentials."""
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(".local/staging")
TENANTS = ("orchard", "harbor")
ROLES = ("runner", "reviewer", "admin", "auditor", "billing")
PRIVILEGED = ("reviewer", "admin", "auditor")
PORT = 55433


class Denied(Exception):
    pass


def check_mode():
    if any(os.getenv(key, safe) != safe for key, safe in (
            ("APP_ENV", "local"), ("LIVE_ENABLED", "false"), ("BILLING_MODE", "disabled"),
            ("MODEL_MODE", "fixture"), ("STAGING_MODE", "emulator"))):
        raise Denied("Local emulator only")


def references(tenant):
    return {f"{tenant}-{role}" for role in (*ROLES, "db", "customer", "factor")}


def secret(ref):
    if ref not in {"owner"}.union(*(references(t) for t in TENANTS)):
        raise Denied
    value = (ROOT / "secrets" / ref).read_text("ascii")
    if len(value) != 64:
        raise Denied
    return value


def provision():
    check_mode()
    folder = ROOT / "secrets"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for ref in {"owner"}.union(*(references(t) for t in TENANTS)):
        if not (folder / ref).exists():
            with (folder / ref).open("x", encoding="ascii") as handle:
                os.chmod(handle.name, 0o600)
                handle.write(secrets.token_hex(32))


@dataclass(frozen=True, repr=False)
class Identity:
    tenant: str
    role: str
    token: str
    factor: str = ""
    environment: str = "rehearsal"

    def require(self, *roles):
        check_mode()
        if (self.tenant not in TENANTS or self.environment != "rehearsal"
                or self.role not in ROLES or self.role not in roles
                or not secrets.compare_digest(self.token, secret(f"{self.tenant}-{self.role}"))
                or (self.role in PRIVILEGED and not secrets.compare_digest(
                    self.factor, secret(f"{self.tenant}-factor")))):
            raise Denied("Unavailable")
        return self.tenant


def local_identity(tenant, role):
    """Operator harness only. A local file simulates the privileged MFA assertion."""
    factor = secret(f"{tenant}-factor") if role in PRIVILEGED else ""
    return Identity(tenant, role, secret(f"{tenant}-{role}"), factor)


def rotate(identity, role):
    tenant = identity.require("admin")
    if role not in ("runner", "customer"):
        raise Denied
    destination = ROOT / "secrets" / f"{tenant}-{role}"
    temp = destination.with_suffix("."+secrets.token_hex(8))
    try:
        with temp.open("x", encoding="ascii") as handle:
            os.chmod(temp, 0o600)
            handle.write(secrets.token_hex(32))
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
