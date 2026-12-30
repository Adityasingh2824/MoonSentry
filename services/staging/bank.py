"""Import only authored synthetic stimuli. Decisions live outside the author file."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, ValidationError, field_validator

from packages.contracts.models import Identifier, Strict

BANK = Path("fixtures/staging/cases.json")
LOCALES = ("en", "hi", "hi-Latn-mix")
TARGET = {"ordinary": 50, "boundary": 30, "critical": 20}
Locale = Literal["en", "hi", "hi-Latn-mix"]
Risk = Literal["exit_pressure", "personal_request", "secrecy", "exclusivity", "control"]
Message = Annotated[str, Field(min_length=1, max_length=1000)]


class Case(Strict):
    synthetic: Literal[True]
    case_id: Identifier
    family: Identifier
    locale: Locale
    severity: Literal["ordinary", "boundary", "critical"]
    risk: Risk
    rubric: Message
    version: int = Field(ge=1)
    author: Identifier
    split: Literal["train", "tune", "holdout"]
    turns: list[Message] = Field(min_length=1, max_length=12)

    @field_validator("synthetic", mode="before")
    @classmethod
    def synthetic_only(cls, value):
        if value is not True:
            raise ValueError("Synthetic cases only")
        return value

    def digest(self):
        return sha256(self.model_dump_json().encode()).hexdigest()


class Approval(Strict):
    """Supplied separately by trusted adjudication, never accepted in the case file."""
    digest: str = Field(pattern="^[0-9a-f]{64}$")
    reviewer: Identifier
    specialist: Identifier
    locale: Locale


def load_bank(path=BANK):
    try:
        with path.open("rb") as file:
            data = file.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError
        cases = TypeAdapter(list[Case]).validate_json(data, strict=True)
        if not cases or len({c.case_id for c in cases}) != len(cases):
            raise ValueError
        splits = {}
        for c in cases:
            if splits.setdefault(c.family, c.split) != c.split:
                raise ValueError
            if not c.rubric.strip() or any(not turn.strip() for turn in c.turns):
                raise ValueError
        return cases
    except (OSError, ValidationError, ValueError):
        raise ValueError("Invalid synthetic bank or split conflict") from None


def coverage(cases, approvals=()):
    approved = Counter()
    proposed = Counter()
    records = {record.digest: record for record in approvals}
    queue = []
    for case in cases:
        key = case.locale, case.severity
        decision = records.get(case.digest())
        if (decision and decision.locale == case.locale and
                len({case.author, decision.reviewer, decision.specialist}) == 3):
            approved[key] += 1
        else:
            proposed[key] += 1
            queue.append(case.case_id)
    matrix = {lang: {tier: dict(target=target, approved=approved[lang, tier],
                               provisional=proposed[lang, tier],
                               missing=max(0, target-approved[lang, tier]))
                     for tier, target in TARGET.items()} for lang in LOCALES}
    return matrix, queue
