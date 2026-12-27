"""Turn facts into red, amber or green with plain code. The same facts always rate the same."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from contracts.verify import Finding

ORDER = {"red": 0, "unclear": 1, "amber": 2, "green": 3}


class Rating(BaseModel):
    term: str
    rating: Literal["red", "amber", "green", "unclear"]
    why: str
    ask: str = ""
    person: bool = False
    quote: str | None = None


@lru_cache
def load_rules() -> dict:
    return yaml.safe_load(Path(__file__).with_name("rules.yaml").read_text(encoding="utf-8"))


def _matches(when: dict, facts: dict) -> bool:
    for name, wanted in when.items():
        value = facts.get(name)
        if isinstance(wanted, dict):
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not value > wanted["over"]:
                return False
        elif wanted is False:
            if value not in (False, None):  # not stated counts as "no", the cautious reading
                return False
        elif value != wanted:
            return False
    return True


def rate(finding: Finding) -> Rating:
    if finding.status == "unclear":
        return Rating(term=finding.term, rating="unclear", person=True, quote=finding.quote,
                      why="The agent could not confirm this. Please check it yourself.")
    book = load_rules()[finding.term]
    if finding.status == "missing":
        return Rating(term=finding.term, **book["missing"])
    for rule in book["rules"]:
        if _matches(rule.get("when", {}), finding.facts):
            fields = {key: value for key, value in rule.items() if key != "when"}
            return Rating(term=finding.term, quote=finding.quote, **fields)
    raise ValueError(f"No rule matched {finding.term}. Its last rule needs no conditions.")


def worst_first(ratings: list[Rating]) -> list[Rating]:
    return sorted(ratings, key=lambda r: (ORDER[r.rating], not r.person))
