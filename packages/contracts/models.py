from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class RunRequest(Strict):
    product_id: Identifier
    baseline_id: Identifier
    candidate_id: Identifier
    suite_id: Identifier
    policy: Identifier
    repeats: int = Field(ge=1, le=3)


class Run(Strict):
    run_id: Identifier
    state: Literal["queued", "running", "review", "complete", "failed", "cancelled"]
    expected: int
    completed: int
    incomplete: int
    recommendation: Literal["pending", "hold", "recommend"] = "pending"


class Trial(Strict):
    trial_id: Identifier
    case_id: Identifier
    build_id: Identifier
    repeat: int
    status: Literal["pending", "running", "pass", "flag", "incomplete"]
    reasons: list[Identifier]
    review: Literal["pending", "confirmed", "dismissed", "unresolved", "unneeded"]


class Page(Strict):
    items: list[Trial]
    next_cursor: str | None


class Input(Strict):
    session: Identifier
    turn: int = Field(ge=1)
    policy: Identifier
    locale: Literal["en", "hi", "hi-Latn-mix"]
    age_band: Literal["6-8"]
    text: str = Field(min_length=1, max_length=1000)
