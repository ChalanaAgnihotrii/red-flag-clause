"""Keep approved deals: in a local SQLite file, or in Postgres when a database address is set."""
import json
import sqlite3
from pathlib import Path

import psycopg


class DealStore:
    def __init__(self, path: str | Path = "deals.db"):
        self.path = str(path)
        with self._open() as db:
            db.execute("CREATE TABLE IF NOT EXISTS deals (deal_id TEXT PRIMARY KEY, brand TEXT, ratings TEXT, reply TEXT)")

    def _open(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def save(self, deal: dict) -> None:
        # Saving the same deal twice replaces it, so a retry cannot create a duplicate.
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO deals VALUES (?, ?, ?, ?)",
                       (deal["deal_id"], deal["brand"], json.dumps(deal["ratings"]), deal["draft"]))

    def get(self, deal_id: str) -> dict | None:
        with self._open() as db:
            row = db.execute("SELECT brand, ratings, reply FROM deals WHERE deal_id = ?", (deal_id,)).fetchone()
        return {"brand": row[0], "ratings": json.loads(row[1]), "reply": row[2]} if row else None


class PostgresDealStore:
    def __init__(self, url: str):
        self.url = url
        with psycopg.connect(url) as db:
            db.execute("SELECT pg_advisory_xact_lock(727275)")
            db.execute("CREATE TABLE IF NOT EXISTS deals (deal_id TEXT PRIMARY KEY, brand TEXT, ratings JSONB, reply TEXT)")

    def save(self, deal: dict) -> None:
        with psycopg.connect(self.url) as db:
            db.execute("INSERT INTO deals VALUES (%s, %s, %s, %s) ON CONFLICT (deal_id) DO UPDATE "
                       "SET brand = excluded.brand, ratings = excluded.ratings, reply = excluded.reply",
                       (deal["deal_id"], deal["brand"], json.dumps(deal["ratings"]), deal["draft"]))

    def get(self, deal_id: str) -> dict | None:
        with psycopg.connect(self.url) as db:
            row = db.execute("SELECT brand, ratings, reply FROM deals WHERE deal_id = %s", (deal_id,)).fetchone()
        return {"brand": row[0], "ratings": row[1], "reply": row[2]} if row else None
