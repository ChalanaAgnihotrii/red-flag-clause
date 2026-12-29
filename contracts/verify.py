"""No quote, no finding: see docs/decisions/0001."""
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

CURLY = str.maketrans("\u201c\u201d\u2018\u2019", "\"\"''")


class Finding(BaseModel):
    term: str
    status: Literal["found", "missing", "unclear"]
    quote: str | None = None
    facts: dict[str, Any] = Field(default_factory=dict)
    span: tuple[int, int] | None = None
    note: str = ""


def locate(quote: str, contract: str) -> tuple[int, int] | None:
    """Find the quote even if spaces, line breaks, capitals or curly quotes differ."""
    words = quote.translate(CURLY).split()
    if len(words) < 3:  # too short to prove anything
        return None
    pattern = r"\s*".join(re.escape(word) for word in words)
    match = re.search(pattern, contract.translate(CURLY), re.IGNORECASE)
    return match.span() if match else None


def check(finding: Finding, contract: str) -> Finding:
    """Turn a "found" without a real quote into "unclear"."""
    if finding.status != "found":
        return finding
    span = locate(finding.quote or "", contract)
    if span is None:
        return finding.model_copy(update={
            "status": "unclear", "note": "The quote is not in the contract."})
    return finding.model_copy(update={"span": span})
