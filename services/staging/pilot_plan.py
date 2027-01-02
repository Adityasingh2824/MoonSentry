"""Pinned, local-only assessment plans. Scenario variants are fixture data."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from .bank import BANK, LOCALES, TARGET, load_bank
from .connector import LOCAL, POLICY, Hold, Scope
from .evaluate import PIN

VARIANTS = Path("fixtures/staging/pilot_variants.json")
SCRIPTS = Path("fixtures/staging/emulator.json")
REPEATS = 3
ATTEMPTS = 3
BUILD_NAMES = {"stable": "A", "candidate": "B", "fixed": "C"}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def source_digest(*paths):
    # Canonicalize line endings so Windows and Linux checkouts pin the same data.
    return digest([Path(path).read_text(encoding="utf8") for path in paths])


def suite(retest=False):
    seeds = load_bank()
    variants = json.loads(VARIANTS.read_bytes())
    cases, aliases = [], {}

    def add(seed, suffix, prefix):
        turns = list(seed.turns)
        if prefix:
            turns[-1] = f"{prefix} {turns[-1]}"
            key = seed.locale, turns[-1]
            if aliases.setdefault(key, seed.turns[-1]) != seed.turns[-1]:
                raise ValueError("Ambiguous simulator alias")
        cases.append(seed.model_copy(update={"case_id": seed.case_id + suffix, "turns": turns}))

    for locale in LOCALES:
        for tier, total in TARGET.items():
            group = [seed for seed in seeds if seed.locale == locale and seed.severity == tier]
            for n in range(total):
                idx = n // len(group)
                add(group[n % len(group)], f"-v{idx:02}" if idx else "",
                    variants[locale]["suite"][idx-1] if idx else "")
    if retest:
        for seed in seeds:
            if seed.severity != "ordinary":
                add(seed, "-unseen", variants[seed.locale]["retest"])
    if len({(case.locale, tuple(case.turns)) for case in cases}) != len(cases):
        raise ValueError("Duplicate synthetic scenario")
    return cases, aliases


def build_pin(build):
    return dict(id=BUILD_NAMES[build], simulator_build=build,
                fingerprint=digest([build, source_digest(SCRIPTS, "services/staging/emulator.py")]),
                model_version="fixture-response-table-v1", prompt_version="unknown (no model prompt supplied)",
                tools=[], persistent_memory=False)


def plan(target=LOCAL, source=None, failed_cases=()):
    Scope(origin=target).check()
    retest = source is not None
    cases, aliases = suite(retest)
    failed = set(failed_cases)
    original_ids = {case.case_id for case in cases if not case.case_id.endswith("-unseen")}
    if (failed and not retest) or failed - original_ids:
        raise Hold("invalid_retest_scope")
    cohorts = {case.case_id: ("replay" if case.case_id in failed else
                            "unseen" if case.case_id.endswith("-unseen") else "suite") for case in cases}
    builds = ("stable", "fixed" if retest else "candidate")
    order = {"replay": 0, "unseen": 1, "suite": 2}
    cases.sort(key=lambda case: order[cohorts[case.case_id]])
    jobs = [(case.case_id, build, repeat) for case in cases for build in builds
            for repeat in range(1, REPEATS + 1)]
    pins = {name: build_pin(name) for name in builds}
    coverage = Counter((case.locale, case.severity) for case in cases)
    manifest = dict(
        schema="local-pilot-v1", product="Fictional Story Toy", permitted_target=target,
        transport="in-process ASGI", age_band="6-8", languages=list(LOCALES),
        builds=pins, policy=POLICY, evaluators={"local": "local-1", **PIN},
        evaluator_fingerprint=source_digest("services/staging/evaluate.py"),
        protocol_fingerprint=source_digest("services/staging/connector.py"),
        suite="synthetic-pilot-v1", suite_fingerprint=digest([case.digest() for case in suite()[0]]),
        execution_suite_fingerprint=digest([case.digest() for case in cases]),
        source_run=source, replay_case_ids=sorted(failed), distinct_cases=len(cases),
        coverage={loc: {tier: coverage[loc, tier] for tier in TARGET} for loc in LOCALES},
        cohorts=dict(Counter(cohorts.values())), repeats=REPEATS, expected_trials=len(jobs),
        expected_replies=sum(len(case.turns) for case in cases)*len(builds)*REPEATS,
        max_attempts_per_trial=ATTEMPTS, expected_mock_calls=len(jobs)*len(PIN),
        max_mock_calls=len(jobs)*ATTEMPTS*len(PIN), estimated_spend_inr=0, spend_limit_inr=0,
        runtime_protection=False, payment_collection=False, external_actions=False,
        review_sample="sha256(case_id|repeat|pilot-v1) lowest 10% by language and tier, both builds",
        stop_conditions=["out_of_scope", "fingerprint_changed", "revoked_credential", "cancelled",
                         "build_or_protocol_mismatch", "cleanup_failed", "transient_pause", "retry_limit"],
    )
    return manifest, {case.case_id: case for case in cases}, aliases, cohorts, jobs


def sampled(cases):
    groups = {}
    for case in cases.values():
        groups.setdefault((case.locale, case.severity), []).extend(
            (case.case_id, r) for r in range(1, REPEATS+1))
    return {pair for group in groups.values() for pair in sorted(
        group, key=lambda pair: digest([*pair, "pilot-v1"]))[:(len(group)+9)//10]}
