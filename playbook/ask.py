"""Answer a creator's question from the playbook, and only from the playbook."""
import json
import re

from pydantic import BaseModel

from models.client import ModelClient
from playbook.search import Entry, Guide

NOT_COVERED = "The playbook does not cover this. Please ask a qualified person."
SYSTEM = """You answer a creator's question about brand contracts, using only the notes provided.
Reply with one JSON object and nothing else: {"answer": "...", "sources": ["note-id"]}
Rules:
- Use two or three short sentences in plain English.
- "sources" lists the ids of the notes you used.
- If the notes do not answer the question, reply {"answer": "", "sources": []}.
- You have not seen the creator's contract. Never say what it contains, allows or forbids.
- Never say that a contract is safe to sign, and never give legal advice."""


# The notes are advice. A sentence about "the contract" would be a guess, and could be dangerously wrong.
CLAIMS = re.compile(r"\bsafe to sign\b|\b(the|your|this) (contract|agreement|brand) (already )?"
                    r"(does|do|says|states|allows|permits|forbids|prohibits|contains|includes|cannot|can't|may not)\b", re.IGNORECASE)


class Answer(BaseModel):
    answer: str
    sources: list[Entry] = []


def ask(client: ModelClient, guide: Guide, question: str) -> Answer:
    notes = guide.search(question, k=4)
    text = "\n\n".join(f"[{n.id}] {n.title}. {n.text} Safer wording: {n.clause}" for n in notes)
    reply = client.ask(SYSTEM, f"<notes>\n{text}\n</notes>\n\nQuestion: {question}")
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL)
    try:
        data = json.loads(reply[reply.find("{"):reply.rfind("}") + 1])
        answer, sources = str(data["answer"]).strip(), {str(s).strip("[] ") for s in data["sources"]}
    except (ValueError, KeyError, TypeError):
        return Answer(answer=NOT_COVERED)
    used = [n for n in notes if n.id in sources]
    # No source, or a source that was never shown to the model, means the answer cannot be trusted.
    if not answer or not used or len(used) != len(sources) or CLAIMS.search(answer):
        return Answer(answer=NOT_COVERED)
    return Answer(answer=answer, sources=used)
