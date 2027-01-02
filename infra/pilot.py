"""Phase 05 local assessment operator commands."""
import argparse
import asyncio
import json
import sys

from psycopg2 import Error as DatabaseError

from services.staging.access import Denied, check_mode, local_identity
from services.staging.connector import LOCAL, Hold
from services.staging.pilot_plan import digest, plan
from services.staging.pilot_run import execute
from services.staging.pilot_store import Pilot


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for name in ("plan", "start"):
        command = commands.add_parser(name)
        command.add_argument("--from-run")
        command.add_argument("--target", default=LOCAL)
        if name == "start":
            command.add_argument("--manifest-digest", required=True)
    for name in ("run", "resume", "cancel", "status", "rehearse-review", "export"):
        command = commands.add_parser(name)
        command.add_argument("run_id")
        if name in ("run", "resume"):
            cmd = command.add_mutually_exclusive_group()
            cmd.add_argument("--cancel-after", type=int)
            cmd.add_argument("--timeout-once", action="store_true")
        if name == "rehearse-review":
            command.add_argument("--defer-second-opinion", action="store_true")
    detail = commands.add_parser("inspect")
    detail.add_argument("trial_id")
    return cli


def dispatch(opts):
    check_mode()
    name = opts.action
    if name == "plan" and opts.from_run is None:
        manifest = plan(opts.target)[0]
        return dict(manifest_digest=digest(manifest), manifest=manifest)
    role = "reviewer" if name in ("inspect", "rehearse-review", "export") else "runner"
    store = Pilot(local_identity("orchard", role))
    if name in ("plan", "start"):
        manifest, _, _, _, jobs = store.preflight(opts.target, opts.from_run)
        fingerprint = digest(manifest)
        if name == "plan":
            return dict(manifest_digest=fingerprint, manifest=manifest)
        if opts.manifest_digest != fingerprint:
            raise Hold("manifest_changed")
        return dict(run_id=store.create(manifest, jobs), expected=manifest["expected_trials"])
    if name == "inspect":
        if not sys.stdout.isatty():
            raise Denied("Use a private terminal")
        return store.download(store.issue(opts.trial_id))
    run = opts.run_id
    if name in ("run", "resume"):
        if opts.cancel_after is not None and opts.cancel_after < 1:
            raise Hold("invalid_cancel_limit")
        return dict(run_id=run, state=asyncio.run(execute(store, run, resume=name == "resume",
                    cancel_after=opts.cancel_after, timeout_once=opts.timeout_once)))
    if name == "cancel":
        store.cancel(run)
        return dict(run_id=run, state="cancelled")
    if name == "status":
        with store.transaction("runner") as cur:
            data = store.select_run(cur, run)
            cur.execute("""SELECT state,count(*) AS count FROM stage_pilot_jobs
                           WHERE run_id=%s GROUP BY state""", (data["id"],))
            return dict(run_id=run, state=data["state"], reason=data["reason"],
                        expected=data["manifest"]["expected_trials"], jobs=cur.fetchall())
    if name == "rehearse-review":
        from services.staging.pilot_review import rehearse_review
        return rehearse_review(store, run, second_opinion=not opts.defer_second_opinion)
    from services.staging.pilot_report import export
    return export(store, run)


def main():
    try:
        print(json.dumps(dispatch(parser().parse_args()), indent=2, ensure_ascii=False))
    except Hold as error:
        sys.exit(f"Pilot held ({error}).")
    except (Denied, ValueError, OSError, DatabaseError):
        sys.exit("Pilot command unavailable. Check local staging access and arguments.")


if __name__ == "__main__":
    main()
