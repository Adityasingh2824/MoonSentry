from contextlib import contextmanager

from sqlalchemy import text

from packages.policy.demo import POLICY_DIGEST, SUITE_DIGEST
from services.settings import database, TENANTS

engine = database()


@contextmanager
def transaction(tenant):
    if tenant not in TENANTS:
        raise ValueError("Unknown workspace")
    with engine.begin() as conn:
        conn.execute(text("SELECT set_config('moon.tenant', :tenant, true)"), {"tenant": tenant})
        yield conn


def ready():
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
