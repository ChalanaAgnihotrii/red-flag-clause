"""Runs reviews in the background and reports where each one stands.

Reading a contract takes minutes, so a request only starts the work and the caller asks again later.
The checkpointer holds the truth. After a restart, only "is it running right now?" is forgotten.
"""
import hashlib
import json
import logging
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from agent.graph import build
from agent.nodes import Nodes
from agent.store import DealStore, PostgresDealStore
from app.schemas import Decision, NewReview, Review, Risk, Sample
from app.settings import Settings
from contracts.terms import load_terms
from contracts.verify import locate
from models.client import ModelClient

SAMPLES = Path(__file__).parents[1] / "data" / "creator" / "dev"
log = logging.getLogger("clauseai")


class NotFound(Exception): ...
class Conflict(Exception): ...
class Busy(Exception): ...


def samples() -> dict[str, Sample]:
    found = (json.loads(p.read_text(encoding="utf-8")) for p in sorted(SAMPLES.glob("*.json")))
    return {s["id"]: Sample(id=s["id"], title=s["title"]) for s in found}


def draft_id(draft: str) -> str:
    return hashlib.sha256(draft.encode()).hexdigest()[:16]


class ReviewService:
    def __init__(self, client: ModelClient, settings: Settings):
        if settings.database_url:
            self.db = ConnectionPool(settings.database_url, min_size=1, max_size=4, open=True,
                                     kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
            saver, self.store = PostgresSaver(self.db), PostgresDealStore(settings.database_url)
            saver.setup()
        else:
            settings.folder.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(settings.folder / "reviews.db", check_same_thread=False)
            saver, self.store = SqliteSaver(self.db), DealStore(settings.folder / "deals.db")
        self.graph = build(Nodes(client, self.store), saver)
        self.max_waiting, self.running, self.lock = settings.max_waiting, set(), threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=1)  # one model, one review at a time

    def close(self) -> None:
        self.pool.shutdown(wait=True, cancel_futures=True)
        self.db.close()

    @staticmethod
    def _config(review_id: str) -> dict:
        return {"configurable": {"thread_id": review_id}}

    def _state(self, review_id: str):
        state = self.graph.get_state(self._config(review_id))
        if not state.values:
            raise NotFound
        return state

    def _claim(self, review_id: str) -> None:
        """Reserve the review, so two requests cannot run it at the same time. Call with the lock held."""
        if review_id in self.running:
            raise Conflict("This review is still being worked on.")
        if len(self.running) >= self.max_waiting:
            raise Busy
        self.running.add(review_id)

    def _work(self, review_id: str, value) -> None:
        try:
            self.graph.invoke(value, self._config(review_id))
        except Exception:
            log.exception("Review %s failed", review_id)  # the caller sees "failed" and can retry
        finally:
            with self.lock:
                self.running.discard(review_id)

    def start(self, request: NewReview) -> Review:
        if request.sample_id not in samples():
            raise NotFound
        review_id = uuid.uuid4().hex
        with self.lock:
            self._claim(review_id)
            try:
                # Save the deal before any work, so the review can be found and retried after a crash.
                self.graph.update_state(self._config(review_id), {
                    "deal_id": review_id, "brand": request.brand, "creator": request.creator,
                    "contract": (SAMPLES / f"{request.sample_id}.txt").read_text(encoding="utf-8")},
                    as_node="__start__")
                self.pool.submit(self._work, review_id, None)
            except BaseException:
                self.running.discard(review_id)
                raise
        return self.get(review_id)

    def decide(self, review_id: str, answer: Decision) -> Review:
        with self.lock:
            state = self._state(review_id)
            if review_id in self.running or not state.interrupts:
                raise Conflict("This review is not waiting for a decision.")
            if answer.draft_id != draft_id(state.values["draft"]):
                raise Conflict("The draft has changed. Read the new one first.")
            self._claim(review_id)
            self.pool.submit(self._work, review_id, Command(resume=answer.model_dump(exclude={"draft_id"})))
        return self.get(review_id)

    def retry(self, review_id: str) -> Review:
        with self.lock:
            state = self._state(review_id)
            if review_id in self.running or state.interrupts or not state.next:
                raise Conflict("Only a failed review can be retried.")
            self._claim(review_id)
            self.pool.submit(self._work, review_id, None)
        return self.get(review_id)

    def get(self, review_id: str) -> Review:
        with self.lock:
            running = review_id in self.running
            state = self._state(review_id)
        deal = state.values
        status = ("working" if running else "waiting" if state.interrupts else "failed" if state.next
                  else "saved" if deal.get("saved") else "stopped")
        report = deal.get("report", {})
        draft = deal.get("draft") if status != "working" else None  # it may be about to change
        return Review(
            id=review_id, status=status, brand=deal["brand"], creator=deal["creator"], contract=deal["contract"],
            risks=[self._risk(r, deal["contract"]) for r in deal.get("ratings", [])],
            unclear=report.get("unclear", []), needs_a_person=report.get("needs_a_person", []),
            notice=report.get("notice", ""), draft=draft, draft_id=draft_id(draft) if draft else None,
            draft_note=deal.get("draft_note", "") if draft else "")

    @staticmethod
    def _risk(rating: dict, contract: str) -> Risk:
        return Risk(**{k: rating[k] for k in ("term", "rating", "why", "ask", "quote")},
                    label=load_terms()[rating["term"]]["label"], needs_a_person=rating["person"],
                    span=locate(rating["quote"], contract) if rating["quote"] else None)
