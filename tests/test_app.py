import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings
from tests.test_agent import Model

KEY = "test-key-0123456789"
NEW = {"sample_id": "01", "brand": "Example Glow Skincare", "creator": "Asha"}


def api(tmp_path, model=None, **settings):
    client = TestClient(create_app(model or Model("01"), Settings(KEY, tmp_path, **settings)))
    client.headers["X-API-Key"] = KEY
    return client


def settle(client, review_id):
    for _ in range(500):
        review = client.get(f"/reviews/{review_id}").json()
        if review["status"] != "working":
            return review
        time.sleep(0.01)
    raise AssertionError("still working")


def begin(client):
    started = client.post("/reviews", json=NEW)
    assert started.status_code == 202
    return settle(client, started.json()["id"])


def decide(client, review, decision, **more):
    return client.post(f"/reviews/{review['id']}/decision",
                       json={"decision": decision, "draft_id": review["draft_id"], **more})


class Stuck(Model):
    """Waits until the test lets it continue."""

    def __init__(self, number):
        super().__init__(number)
        self.go = threading.Event()

    def ask(self, system, user):
        self.go.wait(5)
        return super().ask(system, user)


class Broken(Model):
    def ask(self, system, user):
        raise OSError("http://secret-model-address is down")


def test_a_review_waits_then_an_approval_saves_it(tmp_path):
    with api(tmp_path) as client:
        review = begin(client)
        assert review["status"] == "waiting" and review["risks"][0]["rating"] == "red"
        for risk in review["risks"]:
            if risk["quote"]:
                assert review["contract"][slice(*risk["span"])] == risk["quote"]
        assert decide(client, review, "approve").status_code == 202
        assert settle(client, review["id"])["status"] == "saved"
        assert decide(client, review, "approve").status_code == 409


def test_redraft_makes_a_new_draft_and_the_old_one_cannot_be_approved(tmp_path):
    model = Model("01")
    with api(tmp_path, model) as client:
        old = begin(client)
        model.sentence = "This matters to me."
        decide(client, old, "redraft", feedback="Warmer", ask_about=["ai_use"])
        new = settle(client, old["id"])
        assert new["status"] == "waiting" and new["draft_id"] != old["draft_id"]
        assert decide(client, old, "approve").status_code == 409
        decide(client, new, "stop")
        assert settle(client, old["id"])["status"] == "stopped"


def test_a_waiting_review_survives_a_restart(tmp_path):
    with api(tmp_path) as client:
        review = begin(client)
    with api(tmp_path) as client:
        assert client.get(f"/reviews/{review['id']}").json() == review
        decide(client, review, "approve")
        assert settle(client, review["id"])["status"] == "saved"


def test_a_failed_review_hides_the_error_and_can_be_retried_after_a_restart(tmp_path):
    with api(tmp_path, Broken("01")) as client:
        review = begin(client)
        assert review["status"] == "failed" and "secret" not in str(review)
    with api(tmp_path) as client:
        assert client.post(f"/reviews/{review['id']}/retry").status_code == 202
        assert settle(client, review["id"])["status"] == "waiting"
        assert client.post(f"/reviews/{review['id']}/retry").status_code == 409


def test_no_decision_while_working_and_the_queue_is_limited(tmp_path):
    model = Stuck("01")
    with api(tmp_path, model, max_waiting=1) as client:
        review = client.post("/reviews", json=NEW).json()
        assert review["status"] == "working" and review["draft"] is None
        assert decide(client, {**review, "draft_id": "x"}, "approve").status_code == 409
        assert client.post("/reviews", json=NEW).status_code == 429
        model.go.set()
        assert settle(client, review["id"])["status"] == "waiting"


def test_two_approvals_at_once_run_only_once(tmp_path):
    with api(tmp_path) as client:
        review, codes = begin(client), []
        threads = [threading.Thread(target=lambda: codes.append(decide(client, review, "approve").status_code))
                   for _ in range(5)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert sorted(codes) == [202, 409, 409, 409, 409]


@pytest.mark.parametrize("key", [None, "", "wrong", "\u00e9".encode("latin-1")])
def test_reviews_need_the_key_but_samples_do_not(tmp_path, key):
    with api(tmp_path) as client:
        del client.headers["X-API-Key"]
        headers = {} if key is None else {"X-API-Key": key}
        assert client.post("/reviews", json=NEW, headers=headers).status_code == 401
        assert client.get("/reviews/any", headers=headers).status_code == 401
        assert client.get("/health").status_code == 200 and len(client.get("/samples").json()) == 30


@pytest.mark.parametrize("change", [{"brand": ""}, {"brand": "x" * 81}, {"creator": "A\nB"}, {"contract": "my own text"}])
def test_bad_requests_and_pasted_contracts_are_refused(tmp_path, change):
    with api(tmp_path) as client:
        assert client.post("/reviews", json={**NEW, **change}).status_code == 422


def test_unknown_ids_are_not_found(tmp_path):
    with api(tmp_path) as client:
        assert client.post("/reviews", json={**NEW, "sample_id": "../01"}).status_code == 404
        assert client.get("/reviews/nope").status_code == 404
        assert client.post("/reviews/nope/retry").status_code == 404


def test_it_will_not_start_without_a_real_key(monkeypatch):
    monkeypatch.setenv("API_KEY", "short")
    with pytest.raises(RuntimeError, match="API_KEY"):
        Settings.from_env()
