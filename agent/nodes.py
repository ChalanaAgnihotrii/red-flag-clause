"""The steps of the workflow. Each one takes the deal and returns only what it changed."""
import re

from langgraph.types import interrupt

from agent.draft import MAX_POINTS, pick_points, write
from agent.state import Deal
from agent.store import DealStore
from contracts.extract import review as read_terms
from contracts.terms import load_terms
from contracts.verify import Finding
from models.client import ModelClient
from playbook.rate import rate, worst_first

DECISIONS = ("approve", "redraft", "stop")
UNDER_18 = re.compile(r"\b(minor child|under 18|under eighteen|(parent|legal|her|his|their) guardian|a minor)\b",
                      re.IGNORECASE)
NOTICE = "This is a first check, not legal advice. Ask a qualified person to review the contract before you sign."


class Nodes:
    def __init__(self, client: ModelClient, store: DealStore):
        self.client, self.store = client, store

    def read(self, deal: Deal) -> dict:
        findings = read_terms(self.client, deal["contract"], list(load_terms()), "full")
        return {"findings": [f.model_dump(mode="json") for f in findings]}

    def rate(self, deal: Deal) -> dict:
        ratings = [r.model_dump() for r in worst_first([rate(Finding(**f)) for f in deal["findings"]])]
        person = [r["term"] for r in ratings if r["person"]]
        if UNDER_18.search(deal["contract"]):
            person.append("someone under 18")
        report = {"checked": [r["term"] for r in ratings],
                  "unclear": [r["term"] for r in ratings if r["rating"] == "unclear"],
                  "needs_a_person": person, "notice": NOTICE}
        return {"ratings": ratings, "report": report, "ask_about": pick_points(ratings)}

    def draft(self, deal: Deal) -> dict:
        by_term = {r["term"]: r for r in deal["ratings"]}
        text, note = write(self.client, deal["brand"], deal["creator"],
                           [by_term[term] for term in deal["ask_about"]], deal.get("feedback", ""))
        return {"draft": text, "draft_note": note}

    def review(self, deal: Deal) -> dict:
        """Pause until the creator answers. Nothing before interrupt() may have a side effect."""
        answer = interrupt({"report": deal["report"], "ratings": deal["ratings"],
                            "draft": deal["draft"], "draft_note": deal["draft_note"]})
        answer = answer if isinstance(answer, dict) else {}
        decision = answer.get("decision")
        change = {"decision": decision if decision in DECISIONS else "ask again",
                  "feedback": str(answer.get("feedback") or "")}
        # On a redraft the creator may also choose which points to raise.
        wanted = answer.get("ask_about")
        if decision == "redraft" and isinstance(wanted, list):
            can_ask = {r["term"] for r in deal["ratings"] if r["ask"]}
            change["ask_about"] = [t for t in dict.fromkeys(wanted) if t in can_ask][:MAX_POINTS]
        return change

    def save(self, deal: Deal) -> dict:
        if deal.get("decision") != "approve":  # the graph already ensures this; check again before writing
            raise PermissionError("A deal is saved only after the creator approves it.")
        self.store.save(deal)
        return {"saved": True}
