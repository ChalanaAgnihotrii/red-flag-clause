"""Write the reply to the brand. The model writes the friendly sentences and code does the rest.

Code picks the points, quotes the contract and adds the suggested wording. The model never sees
the contract here, so a trick instruction inside a contract cannot reach the reply.
See docs/decisions/0004.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

import yaml

from contracts.terms import load_terms
from models.client import ModelClient

PROMPT_VERSION = "v1"
MAX_POINTS = 3
MAX_WORDS = 60

SYSTEM = """You help a creator write a short, friendly reply to a brand about a contract.
The creator wants to keep the deal. Other code adds the greeting, the quotes, the exact wording and the signature.
Reply with one JSON object and nothing else:
{"opening": "...", "reasons": {"<term>": "..."}, "closing": "..."}
Rules:
- "opening": one or two sentences that thank the brand and say there are a few changes to discuss.
- "reasons": for every term listed, one polite sentence saying why the change matters to the creator.
- "closing": one sentence inviting the brand to reply.
- Never accept the contract, promise to sign, give legal advice, or add any number, date, name or fact."""

# The reply must not commit the creator to anything.
COMMITS = re.compile(
    r"\b(i|we)(['\u2019]\w+)?\s+(\w+\s+){0,3}(accept|agree|confirm|sign|promise|guarantee)(ed|d|ing)?\b|\b(ready|happy|glad|look(ing)? forward) to sign"
    r"|\b(lawyer|attorney|legal(ly)?|lawsuit|sue|illegal)\b", re.IGNORECASE)


@lru_cache
def load_clauses() -> dict[str, str]:
    return yaml.safe_load((Path(__file__).parents[1] / "playbook" / "clauses.yaml").read_text(encoding="utf-8"))


def pick_points(ratings: list[dict]) -> list[str]:
    """The worst ratings that the playbook has a request for. "Unclear" is for a person, not the brand."""
    return [r["term"] for r in ratings if r["rating"] in ("red", "amber") and r["ask"]][:MAX_POINTS]


def problem(data: dict, terms: list[str], allowed: str) -> str | None:
    """Return why the model's sentences cannot be used, or None."""
    reasons = data.get("reasons")
    if not isinstance(reasons, dict) or set(reasons) != set(terms):
        return "Give one reason for each term listed, and no others."
    for text in (data.get("opening"), data.get("closing"), *reasons.values()):
        if not isinstance(text, str) or not text.strip():
            return "A sentence is empty."
        if len(text.split()) > MAX_WORDS:
            return f"Keep each part under {MAX_WORDS} words."
        if set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", allowed)):
            return "Do not add numbers."
        if COMMITS.search(text):
            return "Do not accept, sign, promise or mention the law."
    return None


def _template(points: list[dict]) -> dict:
    return {"opening": "Thank you for the offer. I would like to discuss a few points in the contract first.",
            "reasons": {p["term"]: p["ask"] for p in points},
            "closing": "Please let me know if these changes work for you."}


def _email(brand: str, creator: str, parts: dict, points: list[dict]) -> str:
    lines = [f"Hi {brand} team,", "", parts["opening"].strip()]
    first_at: dict[str, int] = {}  # one sentence can cause several points, so quote it once
    for number, point in enumerate(points, 1):
        quote = " ".join((point["quote"] or "").split())
        if not quote:
            now = "The contract does not cover this yet."
        elif quote in first_at:
            now = f"This is about the sentence quoted in point {first_at[quote]}."
        else:
            first_at[quote] = number
            now = f"The contract says: \"{quote}\""
        lines += ["", f"{number}. {load_terms()[point['term']]['label']}", now,
                  parts["reasons"][point["term"]].strip(),
                  f"Suggested wording: \"{load_clauses()[point['term']]}\""]
    return "\n".join(lines + ["", parts["closing"].strip(), "", "Best wishes,", creator])


def _parse(reply: str) -> dict:
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL)
    try:
        data = json.loads(reply[reply.find("{"):reply.rfind("}") + 1])
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def write(client: ModelClient, brand: str, creator: str, points: list[dict],
          feedback: str = "") -> tuple[str, str]:
    """Return the email and a note. The note is empty when the model's own sentences were used."""
    if not points:
        parts = {"opening": "Thank you for the offer and for sending the contract.",
                 "closing": "I am reading it through once more and will come back to you soon."}
        return _email(brand, creator, parts, points), "No changes to ask for, so no model was used."
    terms = [p["term"] for p in points]
    listed = "\n".join(f"- {p['term']}: {p['why']} Request: {p['ask']}" for p in points)
    user = f"Terms:\n{listed}"
    if feedback:
        user += f"\n\nThe creator read the last draft and asks for this change in style: {feedback}"
    # Numbers may come only from the request. A limit in "why", such as "more than 60 days", is ours, not the brand's.
    allowed, why = " ".join(p["ask"] for p in points) + feedback, None
    for _ in range(2):
        parts = _parse(client.ask(SYSTEM, user + (f"\n\nYour last answer was rejected. {why}" if why else "")))
        why = problem(parts, terms, allowed)
        if why is None:
            return _email(brand, creator, parts, points), ""
    return (_email(brand, creator, _template(points), points),
            f"The model's sentences failed a check ({why}) A plain template was used.")
