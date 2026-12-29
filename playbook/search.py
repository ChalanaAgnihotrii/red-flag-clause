"""Find the playbook advice that fits a question. Postgres does both searches.

    python -m playbook.search "can they keep my photos after the deal ends?"

Vector search finds the same idea in other words. It is the default because it did best on 37 questions:
see docs/decisions/0005. Keyword search and a mix of both stay available for comparison. The mix uses
reciprocal rank fusion: an entry scores 1 / (60 + its place) in each list.
"""
import hashlib
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import psycopg
import yaml
from pydantic import BaseModel

from models.embed import Embedder, HttpEmbedder

METHODS = ("keyword", "vector", "hybrid")


class Entry(BaseModel):
    id: str
    term: str
    title: str
    text: str
    clause: str
    score: float = 0.0


@lru_cache
def load_guide() -> list[Entry]:
    rows = yaml.safe_load(Path(__file__).with_name("guide.yaml").read_text(encoding="utf-8"))
    return [Entry(**row) for row in rows]


def _vector(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


class Guide:
    def __init__(self, database_url: str, embedder: Embedder, name: str = "nomic-embed-text"):
        self.url, self.embedder, self.name = database_url, embedder, name

    def build(self) -> int:
        """Fill the table. Does nothing if the guide and the embedding model have not changed."""
        entries = load_guide()
        content = json.dumps([e.model_dump() for e in entries]) + self.name
        version = hashlib.sha256(content.encode()).hexdigest()
        with psycopg.connect(self.url) as db:
            db.execute("SELECT pg_advisory_xact_lock(727274)")  # two servers may start at the same time
            db.execute("CREATE EXTENSION IF NOT EXISTS vector")
            db.execute("CREATE TABLE IF NOT EXISTS guide_version (version TEXT)")
            if db.execute("SELECT version FROM guide_version").fetchone() == (version,):
                return 0
            vectors = self.embedder.embed([f"{e.title}. {e.text}" for e in entries])
            db.execute("DROP TABLE IF EXISTS guide")
            db.execute(f"CREATE TABLE guide (id TEXT PRIMARY KEY, body JSONB, words TSVECTOR, vector VECTOR({len(vectors[0])}))")
            with db.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO guide VALUES (%s, %s, setweight(to_tsvector('english', %s), 'A') || to_tsvector('english', %s), %s)",
                    [(e.id, e.model_dump_json(), e.title, f"{e.text} {e.clause}", _vector(v))
                     for e, v in zip(entries, vectors)])
            db.execute("DELETE FROM guide_version")
            db.execute("INSERT INTO guide_version VALUES (%s)", (version,))
        return len(entries)

    def search(self, question: str, k: int = 3, method: str = "vector") -> list[Entry]:
        if method not in METHODS:
            raise ValueError(f"method must be one of {METHODS}")
        places: dict[str, float] = {}
        bodies: dict[str, dict] = {}
        with psycopg.connect(self.url) as db:
            lists = []
            if method != "vector":
                # Any word may match. plainto_tsquery cleans the text, so no user text becomes query syntax.
                lists.append(db.execute(
                    "SELECT id, body FROM guide, (SELECT replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery AS q) AS query "
                    "WHERE words @@ q ORDER BY ts_rank(words, q) DESC, id LIMIT 20", (question,)).fetchall())
            if method != "keyword":
                vector = _vector(self.embedder.embed([question], query=True)[0])
                lists.append(db.execute("SELECT id, body FROM guide ORDER BY vector <=> %s, id LIMIT 20", (vector,)).fetchall())
        for rows in lists:
            for place, (name, body) in enumerate(rows, 1):
                places[name] = places.get(name, 0) + 1 / (60 + place)
                bodies[name] = body
        best = sorted(places, key=lambda name: (-places[name], name))[:k]
        return [Entry(**{**bodies[name], "score": round(places[name], 5)}) for name in best]


if __name__ == "__main__":
    guide = Guide(os.environ["DATABASE_URL"], HttpEmbedder(), os.environ.get("EMBED_MODEL", "nomic-embed-text"))
    guide.build()
    for entry in guide.search(" ".join(sys.argv[1:])):
        print(f"\n[{entry.id}] {entry.title}\n  {entry.text}\n  Safer wording: {entry.clause}")
