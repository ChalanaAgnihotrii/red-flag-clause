"""Load the 12 key terms."""
from functools import lru_cache
from pathlib import Path

import yaml


@lru_cache
def load_terms() -> dict[str, dict]:
    path = Path(__file__).with_name("terms.yaml")
    return yaml.safe_load(path.read_text(encoding="utf-8"))
