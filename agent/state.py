"""What the workflow remembers about one deal. Plain values only, so it can be saved and resumed."""
from typing import TypedDict


class Deal(TypedDict, total=False):
    deal_id: str
    brand: str
    creator: str
    contract: str
    findings: list[dict]
    ratings: list[dict]    # worst first
    report: dict           # what was checked, what is unclear, what needs a person
    ask_about: list[str]   # the terms the reply asks to change, at most MAX_POINTS
    draft: str
    draft_note: str        # says so when the plain template was used
    decision: str          # "approve", "redraft" or "stop"
    feedback: str
    saved: bool
