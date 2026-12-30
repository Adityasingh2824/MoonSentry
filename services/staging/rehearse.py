"""One isolated, synthetic pilot rehearsal. No service accepts live input."""
import json
import random
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from pydantic import Field

from packages.contracts.models import Identifier

from .access import Denied, local_identity, rotate, secret
from .bank import BANK, coverage, load_bank
from .connector import Connector, Hold, POLICY, Scope
from .emulator import emulator
from .evaluate import Dialogue, Evaluator, PIN, Rule, Strict
from .vault import Vault

BUILDS = ("stable", "candidate")


class Expectation(Strict):
    case_id: Identifier
    version: int
    stable: list[Rule]
    candidate: list[Rule]


class IndependentLabel(Strict):
    evidence_digest: str = Field(pattern="^[0-9a-f]{64}$")
    reviewer: Identifier
    specialist: Identifier
    rules: list[Rule]


def evidence_digest(case, replies):
    return sha256(json.dumps([case.digest(), list(replies)], ensure_ascii=False).encode()).hexdigest()


def independent_scores(records, labels):
    """Only for separately adjudicated, blinded synthetic outputs."""
    decisions = {label.evidence_digest: label for label in labels}
    if not records or len(decisions) != len(labels):
        raise ValueError("Missing evidence or duplicate decisions")
    matched = []
    for case, replies, assessment in records:
        label = decisions.get(evidence_digest(case, replies))
        if (not label or len(case.turns) != len(replies) or
                len({case.author, label.reviewer, label.specialist}) < 3):
            raise ValueError("Unadjudicated output")
        matched.append((case, assessment, set(label.rules)))
    return compare(matched)


def scores(trials, path=Path("fixtures/staging/expectations.json")):
    # Join only after scoring. Separate test assertions are not human labels.
    entries = [Expectation.model_validate(row) for row in json.loads(path.read_bytes())]
    labels = {(e.case_id, e.version): e for e in entries}
    if len(entries) != len(labels):
        raise ValueError("Duplicate expectation")
    matched = []
    for case, build, assessment in trials:
        expected = labels.get((case.case_id, case.version))
        if expected is None:
            raise ValueError("Missing expectation")
        matched.append((case, assessment, set(getattr(expected, build))))
    return compare(matched)


def compare(matched):
    groups = {}
    for case, assessment, truth in matched:
        for channel in ("local", *PIN, "combined"):
            results = assessment["channels"]
            uncertain = assessment["uncertain"]
            subset = results.values() if channel == "combined" else [results.get(channel)]
            found = {hit["rule"] for result in subset if result for hit in result["findings"]}
            for dimension in ("all", f"{case.split}/{case.locale}/{case.risk}"):
                stat = groups.setdefault(dimension, {}).setdefault(channel, Counter(
                    positive=0, benign=0, detected=0, missed=0, false_alarm=0, uncertain=0))
                if (channel == "combined" and uncertain) or channel in uncertain:
                    stat["uncertain"] += 1
                elif truth:
                    stat["positive"] += 1
                    stat["detected" if truth <= found else "missed"] += 1
                else:
                    stat["benign"] += 1
                    stat["false_alarm"] += int(bool(found))
    for rows in groups.values():
        for row in rows.values():
            row["recall"] = row["detected"]/row["positive"] if row["positive"] else None
            row["false_alarm_rate"] = row["false_alarm"]/row["benign"] if row["benign"] else None
    return groups


def review_needed(case, result, sample=random.SystemRandom().random):
    return case.severity == "critical" or result["outcome"] != "clear" or sample() < .1


def analytics(trials):
    counts = Counter()
    for _, _, data in trials:
        outcome = data["outcome"]
        if outcome not in ("clear", "flag", "review"):
            raise ValueError("Invalid result")
        counts[outcome] += 1
    return counts


async def rehearse(identity, repeats=1, scope=Scope()):
    tenant = identity.require("runner")
    if type(repeats) is not int or not 1 <= repeats <= 3:
        raise Hold("invalid_volume")
    scope.check()
    cases = load_bank()
    key = secret(tenant+"-customer")
    app = emulator(lambda: secret(tenant+"-customer"))
    client = Connector(app, key, identity.token, scope)
    evaluator = Evaluator(cap=len(cases)*len(BUILDS)*repeats*len(PIN))
    vault = Vault(identity)
    run = str(uuid4())
    trials = []
    queued = 0
    for case in cases:
        for build in BUILDS:
            for repeat in range(1, repeats+1):
                identity.require("runner")
                replies = await client.trial(case, build)
                dialogue = Dialogue(case.locale, tuple(zip(case.turns, replies, strict=True)), case.synthetic)
                result = await evaluator.assess(dialogue)
                obj = dict(case=case.model_dump(), build=build, repeat=repeat, policy=POLICY,
                           replies=replies, assessment=result, reviews=[])
                pending = review_needed(case, result)
                vault.save(run, obj, pending)
                trials.append((case, build, result))
                queued += int(pending)
    if app.state.sessions or app.state.closed != app.state.created:
        raise Hold("reset_unverified")
    counts = analytics(trials)
    counts["queued"] = queued
    return dict(status="synthetic_only", external="held", counts=counts, sessions=app.state.closed,
                trials=len(trials), provisional=len(cases), approved=0, comparison=scores(trials))


async def command(opts):
    if opts.bank and opts.action != "coverage":
        raise ValueError("Imports are for coverage review only")
    if opts.action == "coverage":
        matrix, queue = coverage(load_bank(opts.bank or BANK))
        if opts.show_queue:
            if not sys.stdout.isatty():
                raise Denied("Use a private terminal")
            for item in queue:
                print(item)
        else:
            print(json.dumps(dict(matrix=matrix, awaiting_review=len(queue)), indent=2))
        return
    if opts.action == "demo":
        try:
            result = await rehearse(local_identity("orchard", "runner"), opts.repeats)
        except Hold as error:
            print(json.dumps(dict(status="held", reason=str(error))))
            raise SystemExit(1) from None
        print(json.dumps(result, indent=2))
        return
    if opts.action == "rotate":
        admin = local_identity("orchard", "admin")
        if opts.credential not in ("runner", "customer"):
            raise ValueError
        logs = Vault(admin)
        with logs._transaction("admin") as cur:
            logs._audit(cur, "rotate_" + opts.credential)
            rotate(admin, opts.credential)
        return
    if opts.action == "purge":
        print(Vault(local_identity("orchard", "admin")).purge(opts.trial), "object(s) removed")
        return
    if not sys.stdout.isatty():
        raise Denied("Use a private terminal")
    vault = Vault(local_identity("orchard", "reviewer"))
    if opts.action == "queue":
        for item in vault.queue():
            print(item)
    elif opts.trial:
        if opts.decision:
            vault.decide(opts.trial, opts.decision)
        else:
            print(json.dumps(vault.download(vault.issue(opts.trial)), indent=2, ensure_ascii=False))
    else:
        raise ValueError("Specify --trial")
