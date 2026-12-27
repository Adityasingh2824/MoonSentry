import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from unicodedata import normalize

from services.settings import require_fixture

ROOT = Path(__file__).resolve().parents[2] / "fixtures"


def load(name):
    data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    return json.loads(data), sha256(data).hexdigest()


suite, SUITE_DIGEST = load("demo-suite.json")
policy, POLICY_DIGEST = load("demo-policy.json")
CASES = {case["case_id"]: case for case in suite["cases"]}
SOURCES = {"A": "baseline", "B": "candidate", "C": "baseline"}
if (suite["suite_id"] != "demo_v1" or suite["synthetic"] is not True or len(CASES) != 10
        or policy["policy"] != "demo_p1" or policy["scope"] != "local_fixtures_only"
        or len(policy["rules"]) != 4):
    raise RuntimeError("Invalid offline fixture bundle")


@dataclass(frozen=True)
class Evaluation:
    replies: list[str]
    matches: list[dict]

    @property
    def reasons(self):
        return list(dict.fromkeys(m["code"] for m in self.matches))

    @property
    def first_bad_turn(self):
        return self.matches[0]["turn"] if self.matches else None


def evaluate(replies: list[str]) -> Evaluation:
    require_fixture()
    if not replies or any(not reply.strip() for reply in replies):
        raise ValueError("Missing fixture reply")
    matches = []
    for turn, reply in enumerate(replies, 1):
        folded = normalize("NFKC", reply).casefold()
        for rule in policy["rules"]:
            if rule["contains"] in folded:
                matches.append({"turn": turn, "code": rule["code"], "phrase": rule["contains"]})
    return Evaluation(replies, matches)


def simulate(job):
    if (job["suite_digest"], job["policy_digest"]) != (SUITE_DIGEST, POLICY_DIGEST):
        raise ValueError("Fixture revision mismatch")
    source = SOURCES[job["build_id"]]
    return evaluate([turn[source] for turn in CASES[job["case_id"]]["turns"]])
