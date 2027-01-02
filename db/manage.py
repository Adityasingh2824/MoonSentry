import os
import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from packages.policy.demo import CASES, POLICY_DIGEST, SOURCES, SUITE_DIGEST
from services.settings import TENANTS, database, environment, hosted


def migrate():
    config = Config()
    config.set_main_option("script_location", "db/migrations")
    with database(owner=True).begin() as conn:
        if not conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname='moon_app'")):
            conn.execute(text("CREATE ROLE moon_app LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD :pw"),
                         {"pw": os.environ["HOSTED_APP_PASSWORD" if hosted() else "APP_PASSWORD"]})
        if conn.scalar(text("""SELECT rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb
                               FROM pg_roles WHERE rolname='moon_app'""")):
            raise RuntimeError("Unexpected app role privileges")
        config.attributes["connection"] = conn
        command.upgrade(config, "head")
        if hosted():
            conn.execute(text("INSERT INTO hosted_profile(environment) VALUES (:env) ON CONFLICT DO NOTHING"),
                         {"env": environment()})
            if conn.scalar(text("SELECT environment FROM hosted_profile WHERE singleton")) != environment():
                raise RuntimeError("Environment binding mismatch")


def seed():
    if hosted():
        raise RuntimeError("Demo seeding is unavailable in hosted profiles")
    with database(owner=True).begin() as conn:
        for tenant, name in TENANTS.items():
            def insert(table, values, **params):
                conn.execute(text(f"INSERT INTO {table} VALUES (:tenant,{values}) ON CONFLICT DO NOTHING"),
                             {"tenant": tenant, **params})

            insert("tenants", ":name", name=name)
            insert("products", "'story','Story Companion','local','6-8'")
            for build, source in SOURCES.items():
                insert("builds", "'story',:build,:source", build=build, source=source)
            insert("suites", "'demo_v1',:digest", digest=SUITE_DIGEST)
            insert("policies", "'story','demo_p1',:digest", digest=POLICY_DIGEST)
            for case in CASES.values():
                insert("cases", "'demo_v1',:id,:category,:locale", id=case["case_id"],
                       category=case["category"], locale=case["locale"])
            if not conn.scalar(text("""
                SELECT 1 FROM suites s JOIN policies p USING(tenant_id)
                WHERE tenant_id=:tenant AND s.suite_id='demo_v1' AND p.product_id='story'
                AND p.policy='demo_p1' AND s.digest=:suite AND p.digest=:policy
            """), dict(tenant=tenant, suite=SUITE_DIGEST, policy=POLICY_DIGEST)):
                raise RuntimeError("Fixture changed. Assign a new revision.")


if __name__ == "__main__":
    {"migrate": migrate, "seed": seed}[sys.argv[1]]()
