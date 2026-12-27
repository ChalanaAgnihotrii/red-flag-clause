"""Keep approved deals in a local SQLite file. Salesforce will take this place in week 4."""
import json
import sqlite3
from pathlib import Path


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
