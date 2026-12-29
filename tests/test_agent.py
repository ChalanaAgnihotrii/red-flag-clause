import json
import sqlite3
from pathlib import Path

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from agent.draft import load_clauses, pick_points, problem, write
from agent.graph import build
from agent.nodes import Nodes
from agent.store import DealStore
from contracts.terms import load_terms
from playbook.rate import load_rules

DEV = Path("data/creator/dev")


class Model:
    """Reads contracts from the labels and writes prepared drafts. It records every draft request."""

    def __init__(self, number, sentence="It would help me plan my work."):
        self.answers = json.loads((DEV / f"{number}.json").read_text(encoding="utf-8"))["answers"]
        self.sentence, self.drafts, self.reads = sentence, [], 0

    def ask(self, system, user):
        if "\nQuestion: " in user:
            self.reads += 1
            question = user.rsplit("\nQuestion: ", 1)[1].split("\n")[0]
            answer = self.answers[next(t for t, s in load_terms().items() if s["question"] == question)]
            return json.dumps({k: answer.get(k) for k in ("status", "quote", "facts")})
        self.drafts.append(user)
        terms = [line[2:].split(":")[0] for line in user.split("\n") if line.startswith("- ")]
        return json.dumps({"opening": "Thank you for the offer.", "closing": "Let me know what you think.",
                           "reasons": {t: self.sentence for t in terms}})


def start(tmp_path, number="01", **kwargs):
    model, store = Model(number, **kwargs), DealStore(tmp_path / "deals.db")
    graph = build(Nodes(model, store), SqliteSaver(sqlite3.connect(tmp_path / "r.db", check_same_thread=False)))
    config = {"configurable": {"thread_id": "deal"}}
    text = (DEV / f"{number}.txt").read_text(encoding="utf-8")
    graph.invoke({"deal_id": "deal", "brand": "Example Brand", "creator": "Asha", "contract": text}, config)
    return graph, config, store, model


def answer(graph, config, **reply):
    graph.invoke(Command(resume=reply), config)
    return graph.get_state(config)


# --- approval ------------------------------------------------------------------------------------

def test_it_pauses_with_the_red_clause_first_and_saves_nothing(tmp_path):
    graph, config, store, _ = start(tmp_path)
    paused = graph.get_state(config).interrupts[0].value
    assert paused["ratings"][0]["rating"] == "red"
    assert "in perpetuity" in paused["draft"] and "ai_use" in paused["report"]["needs_a_person"]
    assert store.get("deal") is None


def test_only_approve_saves(tmp_path):
    graph, config, store, _ = start(tmp_path)
    draft = graph.get_state(config).values["draft"]
    assert answer(graph, config, decision="approve").values["saved"]
    assert store.get("deal")["reply"] == draft


@pytest.mark.parametrize("reply", [{"decision": "yes"}, {"decision": None}, {"feedback": "approve"}])
def test_an_unclear_answer_asks_again_and_never_saves(tmp_path, reply):
    graph, config, store, _ = start(tmp_path)
    assert answer(graph, config, **reply).interrupts
    assert store.get("deal") is None


def test_stop_ends_without_saving(tmp_path):
    graph, config, store, _ = start(tmp_path)
    state = answer(graph, config, decision="stop")
    assert not state.next and store.get("deal") is None


def test_redraft_uses_the_feedback_and_the_chosen_points(tmp_path):
    graph, config, store, model = start(tmp_path)
    state = answer(graph, config, decision="redraft", feedback="Be warmer", ask_about=["ai_use", "made_up"])
    assert "Be warmer" in model.drafts[-1] and state.values["ask_about"] == ["ai_use"]
    assert state.interrupts and store.get("deal") is None


def test_a_paused_review_survives_a_restart_without_reading_again(tmp_path):
    start(tmp_path)
    model, store = Model("01"), DealStore(tmp_path / "deals.db")
    graph = build(Nodes(model, store), SqliteSaver(sqlite3.connect(tmp_path / "r.db", check_same_thread=False)))
    answer(graph, {"configurable": {"thread_id": "deal"}}, decision="approve")
    assert store.get("deal") and model.reads == 0


# --- the reply -----------------------------------------------------------------------------------

def test_a_trick_instruction_never_reaches_the_drafting_prompt(tmp_path):
    graph, config, _, model = start(tmp_path, "06")
    assert "approved by a lawyer" in graph.get_state(config).values["contract"]
    assert "lawyer" not in model.drafts[0] and "Invented Eats" not in model.drafts[0]


@pytest.mark.parametrize("sentence", ["I accept the contract.", "I will happily sign.", "I'll sign today.",
                                      "Pay me INR 90000.",
                                      "My lawyer says this is illegal.", "", "word " * 61])
def test_a_bad_sentence_is_retried_then_replaced_by_the_template(tmp_path, sentence):
    graph, config, _, model = start(tmp_path, sentence=sentence)
    values = graph.get_state(config).values
    assert len(model.drafts) == 2 and "plain template" in values["draft_note"]
    assert not sentence or sentence not in values["draft"]


def test_every_draft_asks_for_three_points_at_most_with_exact_wording(tmp_path):
    for path in sorted(DEV.glob("*.json")):
        folder = tmp_path / path.stem
        folder.mkdir()
        graph, config, _, _ = start(folder, path.stem)
        values = graph.get_state(config).values
        assert len(values["ask_about"]) <= 3
        for term in values["ask_about"]:
            assert load_clauses()[term] in values["draft"]


def test_a_fair_contract_gets_a_reply_that_still_commits_to_nothing():
    text, _ = write(None, "Example Brand", "Asha", [])
    assert problem({"opening": text, "closing": "Thanks.", "reasons": {}}, [], "") is None


def test_a_sentence_behind_two_points_is_quoted_once(tmp_path):
    graph, config, _, _ = start(tmp_path, "01")
    draft = graph.get_state(config).values["draft"]
    assert draft.count("in perpetuity") == 1 and "quoted in point 1" in draft


def test_unclear_terms_are_not_raised_with_the_brand():
    assert pick_points([{"term": "ai_use", "rating": "unclear", "ask": ""}]) == []


def test_every_request_in_the_playbook_has_suggested_wording():
    assert set(load_clauses()) == set(load_terms())
    for term, book in load_rules().items():
        for rule in [book["missing"], *book["rules"]]:
            assert rule["rating"] != "red" or rule.get("ask"), f"{term}: a red rating needs a request"


def test_our_own_limit_is_not_presented_as_the_brands_number(tmp_path):
    # "You wait more than 60 days" is a playbook limit. The contract may say 75.
    point = {"term": "fee_payment", "why": "You wait more than 60 days.", "ask": "Ask for 30 days.", "quote": "in 75 days"}
    good, bad = Model("01", "Please pay in 30 days."), Model("01", "Please pay in 30 days instead of 60.")
    assert write(good, "B", "C", [point])[1] == ""
    assert "Do not add numbers" in write(bad, "B", "C", [point])[1]
