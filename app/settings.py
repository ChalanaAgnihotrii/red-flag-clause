"""Settings come from environment variables, so no secret is ever in the code."""
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    folder: Path = Path(".")   # where reviews.db and deals.db are kept without Postgres
    database_url: str = field(default="", repr=False)  # Postgres; also switches on the playbook search
    max_waiting: int = 10      # the model answers one review at a time, so keep the queue short

    @classmethod
    def from_env(cls) -> "Settings":
        key = os.environ.get("API_KEY", "")
        if len(key) < 16:
            raise RuntimeError("Set API_KEY to a random value of at least 16 characters.")
        return cls(api_key=key, folder=Path(os.environ.get("DATA_FOLDER", ".")),
                   database_url=os.environ.get("DATABASE_URL", ""))
