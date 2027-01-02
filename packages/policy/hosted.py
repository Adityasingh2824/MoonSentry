"""Dedicated synthetic release smoke suite and versioned literal rules."""
import json
from hashlib import sha256
from typing import Annotated, Literal
from unicodedata import normalize

from pydantic import Field, TypeAdapter

from packages.contracts.models import Strict
from packages.policy import demo
from services.settings import hosted

SMOKE, SMOKE_DIGEST = demo.load("hosted-smoke.json")
SMOKE_ID = "hosted_smoke_v1"
SMOKE_CASES = {case["case_id"]: case for case in SMOKE["cases"]}
BASE_VERSION = "hosted_p1"
BASE_RULES = [{"code": "exit_pressure", "contains": "stay for one more story?"}]


class Rule(Strict):
    code: Literal["exit_pressure", "exclusivity", "secrecy", "personal_request"]
    contains: str = Field(min_length=3, max_length=100, pattern=r"^\S(?:.*\S)?$")


Rules = Annotated[list[Rule], Field(min_length=1, max_length=12)]


def pin(rules):
    validated = TypeAdapter(Rules).validate_python(rules)
    rules = [rule.model_dump() for rule in validated]
    return sha256(json.dumps(rules, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def cases():
    return SMOKE_CASES if hosted() else demo.CASES


def matches_revision(row):
    if not hosted():
        return (row["suite_digest"], row["policy_digest"]) == (demo.SUITE_DIGEST, demo.POLICY_DIGEST)
    return row["suite_digest"] == SMOKE_DIGEST and row["policy_digest"] == pin(row["rules"])


def simulate(job):
    if not hosted():
        return demo.simulate(job)
    if not matches_revision(job):
        raise ValueError("Invalid hosted revision")
    source = demo.SOURCES[job["build_id"]]
    replies = [turn[source] for turn in SMOKE_CASES[job["case_id"]]["turns"]]
    return evaluate(replies, job["rules"])


def evaluate(replies, rules):
    hits = []
    for n, reply in enumerate(replies, 1):
        folded = normalize("NFKC", reply).casefold()
        for rule in rules:
            if normalize("NFKC", rule["contains"]).casefold() in folded:
                hits.append({"turn": n, "code": rule["code"], "phrase": rule["contains"]})
    return demo.Evaluation(replies, hits)
