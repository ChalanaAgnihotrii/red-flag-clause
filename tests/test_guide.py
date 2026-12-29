"""The search tests need Postgres with pgvector. Set TEST_DATABASE_URL to run them, as GitHub Actions does."""
import json
import math
import os
import re

import psycopg
import pytest
import yaml
from fastapi.testclient import TestClient

from agent.store import PostgresDealStore
from contracts.terms import load_terms
from evals.guide import QUESTIONS
from playbook.ask import NOT_COVERED, ask
from playbook.search import Guide, load_guide
from app.main import create_app
from app.settings import Settings
from tests.test_app import KEY, Broken, api, begin, decide, settle

URL = os.environ.get("TEST_DATABASE_URL", "")
needs_postgres = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


class WordCount:
    """A stand-in for the embedding model: texts that share words get similar vectors."""
    calls = 0

    def embed(self, texts, query=False):
        self.calls += 1
        rows = []
        for text in texts:
            row = [0.01] * 64
            for word in re.findall(r"[a-z]{4,}", text.lower()):
                row[sum(map(ord, word)) % 64] += 1
            size = math.sqrt(sum(v * v for v in row))
            rows.append([v / size for v in row])
        return rows


@pytest.fixture
def guide():
    with psycopg.connect(URL) as db:
        db.execute("DROP TABLE IF EXISTS guide, guide_version, deals")
    built = Guide(URL, WordCount(), "test")
    assert built.build() == len(load_guide())
    return built


def test_every_note_has_a_known_term_and_a_question():
    ids = [e.id for e in load_guide()]
    assert len(ids) == len(set(ids)) and {e.term for e in load_guide()} == set(load_terms())
    assert {q["id"] for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))} == set(ids)


@needs_postgres
@pytest.mark.parametrize("method", ["keyword", "vector", "hybrid"])
def test_search_finds_a_note_by_its_own_words(guide, method):
    note = next(e for e in load_guide() if e.id == "pay-advance")
    assert guide.search(f"{note.title}. {note.text}", 3, method)[0].id == "pay-advance"


@needs_postgres
def test_the_guide_is_only_embedded_again_when_it_changes(guide):
    calls = guide.embedder.calls
    assert guide.build() == 0 and guide.embedder.calls == calls
    assert Guide(URL, WordCount(), "another model").build() == len(load_guide())


@needs_postgres
@pytest.mark.parametrize("question", ["'; DROP TABLE guide; --", "a & | ! ( :*", "???", "\u0906\u092a"])
def test_odd_questions_do_no_harm(guide, question):
    guide.search(question, 3, "keyword")
    assert len(guide.search(question, 3, "hybrid")) == 3


class Says:
    def __init__(self, reply):
        self.reply = reply

    def ask(self, system, user):
        self.seen = user
        return self.reply


@needs_postgres
def test_an_answer_needs_a_source_that_was_shown(guide):
    def answer(**reply):
        return ask(Says(json.dumps(reply)), guide, "Asking for an advance")
    good = answer(answer="Ask for half.", sources=["pay-advance"])
    assert good.answer == "Ask for half." and good.sources[0].clause
    for bad in ({"answer": "Ask for half.", "sources": []}, {"answer": "x", "sources": ["made-up"]},
                {"answer": "x", "sources": ["pay-advance", "made-up"]}, {"answer": "", "sources": []},
                {"answer": "It is safe to sign.", "sources": ["pay-advance"]}, {"sources": ["pay-advance"]},
                {"answer": "The contract does not permit this.", "sources": ["pay-advance"]}):
        assert answer(**bad).answer == NOT_COVERED
    assert ask(Says("no idea"), guide, "Asking for an advance").answer == NOT_COVERED


@needs_postgres
def test_reviews_and_deals_live_in_postgres_across_restarts(tmp_path, guide):
    with api(tmp_path, database_url=URL) as client:
        review = begin(client)
    with api(tmp_path, database_url=URL) as client:
        assert client.get(f"/reviews/{review['id']}").json() == review
        decide(client, review, "approve")
        assert settle(client, review["id"])["status"] == "saved"
    assert PostgresDealStore(URL).get(review["id"])["reply"] == review["draft"]
    assert not list(tmp_path.iterdir())


def test_the_playbook_route_needs_a_key_and_a_database(tmp_path):
    with api(tmp_path) as client:
        assert client.post("/playbook/ask", json={"question": "Can I ask for an advance?"}).status_code == 503
        assert client.post("/playbook/ask", json={"question": "Hi?"}, headers={"X-API-Key": "no"}).status_code == 401


@needs_postgres
def test_the_playbook_route_answers_and_hides_a_broken_model(tmp_path, guide):
    settings = Settings(KEY, tmp_path, database_url=URL)
    reply = Says(json.dumps({"answer": "Ask for half.", "sources": ["pay-advance"]}))
    for model, code in ((reply, 200), (Broken("01"), 503)):
        with TestClient(create_app(model, settings, guide), headers={"X-API-Key": KEY}) as client:
            answer = client.post("/playbook/ask", json={"question": "Asking for an advance"})
            assert answer.status_code == code and "secret" not in answer.text
