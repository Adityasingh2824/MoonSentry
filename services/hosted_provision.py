"""Privileged onboarding entry point for a configured identity directory."""
import argparse
import re
from uuid import uuid4

from sqlalchemy import text

from packages.policy.hosted import SMOKE_CASES, SMOKE_DIGEST, SMOKE_ID
from services.api.auth import digest
from services.api.hosted_admin import install_product
from services.settings import database, environment, hosted


def enrol(tenant, name, subject, role):
    if not hosted() or not re.fullmatch(r"[a-z0-9_-]{1,40}", tenant) or not 1 <= len(name.strip()) <= 80:
        raise ValueError("Invalid hosted organisation")
    if not 1 <= len(subject) <= 255 or role not in ("admin", "developer", "reviewer", "billing"):
        raise ValueError("Invalid hosted membership")
    with database(owner=True).begin() as conn:
        if conn.scalar(text("SELECT environment FROM hosted_profile WHERE singleton")) != environment():
            raise RuntimeError("Environment binding mismatch")
        params = dict(tenant=tenant, name=name, suite=SMOKE_ID, digest=SMOKE_DIGEST)
        created = conn.scalar(text("""INSERT INTO tenants(tenant_id,name) VALUES(:tenant,:name)
            ON CONFLICT DO NOTHING RETURNING true"""), params)
        if created:
            if role != "admin":
                raise ValueError("Enrol an admin first")
            conn.execute(text("INSERT INTO hosted_directory(tenant_id) VALUES (:tenant)"), params)
            conn.execute(text("INSERT INTO suites(tenant_id,suite_id,digest) VALUES (:tenant,:suite,:digest)"), params)
            conn.execute(text("""INSERT INTO cases(tenant_id,suite_id,case_id,category,locale)
                VALUES(:tenant,:suite,:id,:category,:locale)"""),
                         [{**params, "id": case["case_id"], "category": case["category"], "locale": case["locale"]}
                          for case in SMOKE_CASES.values()])
            install_product(conn, tenant, "story", "Synthetic story toy")
        member = dict(tenant=tenant, subject=digest(subject), actor="member_"+uuid4().hex, role=role)
        existing = conn.scalar(text("SELECT role FROM hosted_members WHERE tenant_id=:tenant AND subject=:subject"), member)
        if existing is not None and existing != role:
            raise ValueError("Existing member has a different role")
        conn.execute(text("""INSERT INTO hosted_members(tenant_id,subject,actor,role)
            VALUES(:tenant,:subject,:actor,:role) ON CONFLICT DO NOTHING"""), member)


def invalidate_after_restore():
    if not hosted():
        raise RuntimeError("Hosted profile required")
    with database(owner=True).begin() as conn:
        if conn.scalar(text("SELECT environment FROM hosted_profile WHERE singleton")) != environment():
            raise RuntimeError("Environment binding mismatch")
        conn.execute(text("UPDATE hosted_keys SET revoked=now() WHERE revoked IS NULL"))
        conn.execute(text("UPDATE hosted_sessions SET revoked=true WHERE NOT revoked"))
        conn.execute(text("DELETE FROM hosted_downloads"))
        conn.execute(text("UPDATE hosted_schedules SET enabled=false WHERE enabled"))


def sweep():
    from services.hosted_objects import erase, retention_days
    from services.store import transaction, workspaces

    removed = 0
    for tenant in workspaces():
        with transaction(tenant) as conn:
            runs = conn.scalars(text("""SELECT r.run_id FROM runs r
                WHERE r.created_at<=now()-make_interval(days=>:days) AND NOT EXISTS
                    (SELECT 1 FROM trials t WHERE t.run_id=r.run_id AND t.status IN ('pending','running'))
                FOR UPDATE"""), {"days": retention_days()}).all()
            from services.hosted_objects import erased
            for run in runs:
                if erased(tenant, run):
                    continue
                erase(tenant, run)
                removed += 1
            conn.execute(text("DELETE FROM hosted_downloads WHERE expires<=now()"))
    return removed


def main():
    cli = argparse.ArgumentParser()
    modes = cli.add_subparsers(dest="command", required=True)
    invitation = modes.add_parser("enrol")
    invitation.add_argument("tenant")
    invitation.add_argument("name")
    invitation.add_argument("role", choices=("admin", "developer", "reviewer", "billing"))
    invitation.add_argument("--subject-file", required=True, type=argparse.FileType("r", encoding="utf8"))
    modes.add_parser("invalidate-after-restore")
    modes.add_parser("sweep")
    args = cli.parse_args()
    if args.command == "enrol":
        with args.subject_file as source:
            enrol(args.tenant, args.name, source.read(256).strip(), args.role)
    elif args.command == "sweep":
        print(sweep(), "expired runs erased")
    else:
        invalidate_after_restore()


if __name__ == "__main__":
    main()
