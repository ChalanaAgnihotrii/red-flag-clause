"""Load CUAD, the public dataset of lawyer-labelled contracts (CC BY 4.0, The Atticus Project).

Get it once, outside this repository:
    git clone --depth 1 https://github.com/TheAtticusProject/cuad ../cuad
    unzip ../cuad/data.zip -d ../cuad_data
Then set CUAD_DIR if you put it somewhere else.

Splits:
    fit   308 training contracts, for training and tuning
    dev   100 training contracts, for checking ideas
    test  102 contracts. Closed until the code is frozen, then run once.
"""
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from contracts.terms import load_terms

DEV_SIZE = 100
CLOSE_TYPES = re.compile(r"sponsor|endorse|promotion|marketing", re.IGNORECASE)


@dataclass(frozen=True)
class Contract:
    title: str
    text: str
    spans: dict[str, list[tuple[int, int]]]  # an empty list means the term is missing

    @property
    def creator_like(self) -> bool:
        """Judged from the file title, so it is approximate."""
        return bool(CLOSE_TYPES.search(self.title))


def cuad_terms() -> dict[str, str]:
    return {name: spec["cuad"] for name, spec in load_terms().items() if "cuad" in spec}


def _read(name: str) -> list[dict]:
    folder = Path(os.environ.get("CUAD_DIR", "../cuad_data"))
    return json.loads((folder / name).read_text(encoding="utf-8"))["data"]


def _contract(item: dict) -> Contract:
    paragraph = item["paragraphs"][0]
    answers = {qa["id"].split("__")[-1]: qa["answers"] for qa in paragraph["qas"]}
    spans = {term: [(a["answer_start"], a["answer_start"] + len(a["text"])) for a in answers[name]]
             for term, name in cuad_terms().items()}
    return Contract(item["title"], paragraph["context"], spans)


def load(split: str, open_test: bool = False) -> list[Contract]:
    if split == "test":
        if not open_test:
            raise PermissionError("The test contracts are closed until the code is frozen.")
        return [_contract(item) for item in _read("test.json")]
    closed = {item["title"] for item in _read("test.json")}
    train = [item for item in _read("CUADv1.json") if item["title"] not in closed]
    # A fixed shuffle: the same contracts land in the same split on every machine.
    train.sort(key=lambda item: hashlib.sha256(item["title"].encode()).hexdigest())
    chosen = {"dev": train[:DEV_SIZE], "fit": train[DEV_SIZE:]}[split]
    return [_contract(item) for item in chosen]
