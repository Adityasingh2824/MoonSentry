from contextlib import contextmanager
import re

from sqlalchemy import text

from packages.policy.demo import POLICY_DIGEST, SUITE_DIGEST
from services.settings import database, environment, hosted, TENANTS

engine = database()


@contextmanager
def transaction(tenant):
    if (not hosted() and tenant not in TENANTS) or not re.fullmatch(r"[a-z0-9_-]{1,40}", tenant):
        raise ValueError("Unknown workspace")
    with engine.begin() as conn:
        if hosted() and not conn.scalar(text("""SELECT environment=:env FROM hosted_profile
            WHERE singleton AND current_user='moon_app' AND row_security_active('trials')
            AND row_security_active('hosted_members')"""), {"env": environment()}):
            raise RuntimeError("Incorrect hosted database identity")
        conn.execute(text("SELECT set_config('moon.tenant', :tenant, true)"), {"tenant": tenant})
        yield conn


def workspaces():
    if not hosted():
        return tuple(TENANTS)
    with engine.begin() as conn:
        if conn.scalar(text("SELECT environment FROM hosted_profile WHERE singleton")) != environment():
            raise RuntimeError("Incorrect hosted database identity")
        return tuple(conn.scalars(text("SELECT tenant_id FROM hosted_directory ORDER BY tenant_id")))


def ready():
    if hosted():
        # A fresh migration is ready to onboard its first organisation.
        with transaction("readiness") as conn:
            return bool(conn.scalar(text("SELECT to_regclass('hosted_schedules') IS NOT NULL")))
    for tenant in TENANTS:
        with transaction(tenant) as conn:
            if not conn.scalar(text("""
                SELECT count(*) = 10 FROM cases JOIN suites USING(tenant_id,suite_id)
                JOIN policies USING(tenant_id)
                WHERE tenant_id=:tenant AND suite_id='demo_v1' AND suites.digest=:suite
                AND policies.product_id='story' AND policy='demo_p1' AND policies.digest=:policy
                AND (SELECT count(*) FROM builds WHERE tenant_id=:tenant AND product_id='story'
                    AND build_id IN ('A','B','C'))=3
                AND current_user='moon_app' AND row_security_active('cases')
            """), {"tenant": tenant, "suite": SUITE_DIGEST, "policy": POLICY_DIGEST}):
                return False
    return True
