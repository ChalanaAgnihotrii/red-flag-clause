"""What the API accepts and returns. FastAPI checks every request against these."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NewReview(Strict):
    sample_id: str = Field(max_length=10)
    brand: str = Field(min_length=1, max_length=80, pattern=r"^[^\r\n]+$")
    creator: str = Field(min_length=1, max_length=80, pattern=r"^[^\r\n]+$")


class Decision(Strict):
    decision: Literal["approve", "redraft", "stop"]
    draft_id: str  # the draft the creator was looking at, so nobody approves a different one
    feedback: str = Field(default="", max_length=500)
    ask_about: list[str] | None = Field(default=None, max_length=3)


class Question(Strict):
    question: str = Field(min_length=3, max_length=300)


class Sample(BaseModel):
    id: str
    title: str


class Risk(BaseModel):
    term: str
    label: str
    rating: Literal["red", "amber", "green", "unclear"]
    why: str
    ask: str
    needs_a_person: bool
    quote: str | None
    span: tuple[int, int] | None  # where the quote is in the contract, for highlighting


class Review(BaseModel):
    id: str
    status: Literal["working", "waiting", "saved", "stopped", "failed"]
    brand: str
    creator: str
    contract: str
    risks: list[Risk] = []
    unclear: list[str] = []
    needs_a_person: list[str] = []
    notice: str = ""
    draft: str | None = None
    draft_id: str | None = None
    draft_note: str = ""
