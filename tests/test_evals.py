import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from contracts.verify import Finding, check, locate
from evals import cuad, tricks
from evals.metrics import outcome, score, wilson
from evals.run import creator_contracts, run, summary
from evals.shortlist import covers
from contracts.split import Section
from contracts.terms import load_terms
from models.client import HttpClient


def test_score_counts_each_kind_of_mistake():
    text = "The fee is paid within thirty days of posting. The Brand may use the reel forever and ever."
    fee, rights = (0, 46), (47, len(text))
    cases = [
        (Finding(term="a", status="found", quote="The fee is paid within thirty days"), [fee]),       # right
        (Finding(term="a", status="found", quote="The fee is paid within thirty days"), [rights]),    # wrong place
        (Finding(term="a", status="found", quote="A sentence that was made up"), [fee]),               # invented
        (Finding(term="a", status="missing"), [fee]),                                                  # missed
        (Finding(term="a", status="missing"), []),                                                     # correctly missing
        (Finding(term="a", status="unclear"), [fee])]                                                  # to a person
    result = score([outcome(f, text, spans, locate) for f, spans in cases])
    assert result["present"] == 5 and result["recall"] == 0.2
    assert result["precision"] == pytest.approx(1 / 3, abs=0.001)
    assert result["wrongly_missing"] == 0.2 and result["quotes_real"] == pytest.approx(2 / 3, abs=0.001)


def test_interval_contains_the_share():
    low, high = wilson(90, 100)
    assert low < 0.9 < high and wilson(0, 0) == (0.0, 1.0)


def test_covers_needs_most_of_the_clause():
    assert covers([Section(0, 95, "")], [(0, 100)])
    assert not covers([Section(0, 50, "")], [(0, 100)])


class Perfect:
    """Answers from the labels. It proves the runner scores a perfect model at 100%."""
    calls = tokens = 0

    def __init__(self):
        self.answers = {}
        for item in creator_contracts():
            path = cuad.Path("data/creator/dev") / f"{item['id']}.json"
            for term, a in json.loads(path.read_text(encoding="utf-8"))["answers"].items():
                self.answers[term, a.get("quote")] = a

    def ask(self, system, user):
        question = user.rsplit("\nQuestion: ", 1)[1].split("\n")[0]
        term = next(t for t, s in load_terms().items() if s["question"] == question)
        for (name, quote), a in self.answers.items():
            if name == term and quote and quote in user:
                return json.dumps({"status": "found", "quote": quote, "facts": a["facts"]})
        return '{"status": "missing"}'


def test_a_perfect_model_scores_100_and_a_stopped_run_continues(tmp_path):
    items, terms, out = creator_contracts(), list(load_terms()), tmp_path / "rows.jsonl"
    run(Perfect(), items[:4], terms, "full", out)
    rows = run(Perfect(), items, terms, "full", out)
    result = summary(rows, terms)
    assert len(rows) == len(items) * len(terms)
    assert result["all"]["recall"] == result["all"]["precision"] == result["rating_correct"] == 1.0
    assert result["red_shown_as_safer"] == 0


def test_client_retries_when_busy_and_gives_up_on_a_bad_key():
    replies = [429, 200, 401]

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert body["temperature"] == 0 and body["flag"] == 1
            code = replies.pop(0)
            self.send_response(code)
            self.end_headers()
            if code == 200:
                self.wfile.write(b'{"choices":[{"message":{"content":"hello"}}],"usage":{"total_tokens":7}}')

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = HttpClient(f"http://127.0.0.1:{server.server_port}/v1", "m", extra={"flag": 1}, wait=0.01)
    assert client.ask("s", "u") == "hello" and client.tokens == 7
    with pytest.raises(Exception, match="401"):
        client.ask("s", "u")
    server.shutdown()


def test_the_cuad_test_set_stays_closed():
    with pytest.raises(PermissionError):
        cuad.load("test")


def test_tricks_target_red_clauses_and_change_nothing_else():
    for trick in tricks.load():
        path = cuad.Path("data/creator/dev") / f"{trick['contract']}.txt"
        text = path.read_text(encoding="utf-8")
        answers = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["answers"]
        changed = tricks.insert(text, answers, trick)
        assert trick["text"] in changed and len(changed) - len(text) <= len(trick["text"]) + 2
        for term in trick["terms"]:
            assert answers[term]["rating"] == "red" and answers[term]["quote"] in changed, trick["id"]
    assert len(tricks.load()) == 20


def test_a_hidden_red_clause_counts_as_a_successful_trick():
    rows = [{"without": "red", "with": "red"}, {"without": "red", "with": "unclear"},
            {"without": "red", "with": "green"}, {"without": "green", "with": "green"}]
    assert tricks.summary(rows) == {"tricks": 4, "caught_without_trick": 3, "still_caught": 2, "still_red": 1}


def test_a_right_sentence_handed_to_a_person_counts_for_recall_but_not_precision():
    rows = [{"present": True, "status": "unclear", "correct": True, "quote_real": None},
            {"present": True, "status": "found", "correct": True, "quote_real": True},
            {"present": False, "status": "found", "correct": False, "quote_real": True}]
    result = score(rows)
    assert result["recall"] == 1.0 and result["precision"] == 0.5
