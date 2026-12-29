"""Turn tagged source contracts into plain text plus answers.

    python -m data.build

Write a contract in data/creator/source/NN.txt and mark each answer:
    <<fee_payment days=30 rating=green>>The Brand will pay ... within 30 days.<</>>
One sentence can answer two terms: <<term_a rating=red; term_b days=30 rating=green>>
List every term the contract leaves out on the "missing:" line, with its rating.
"rating" is your own judgement. The tests compare it with the playbook's answer.
"""
import hashlib
import json
import re
from pathlib import Path

from contracts.terms import load_terms

ROOT = Path(__file__).parent / "creator"
FOLDERS = {"source": "dev", "source_test": "test"}  # test stays closed until the code is frozen
TAG = re.compile(r"<<([a-z_][^>]*)>>(.*?)<</>>", re.DOTALL)
HEADER = "SAMPLE CONTRACT. The brand and the terms are invented. Not legal advice.\n\n"


def _value(text: str):
    fixed = {"yes": True, "no": False, "null": None}
    return fixed[text] if text in fixed else int(text) if text.isdigit() else text


def _pairs(text: str) -> dict:
    return dict(pair.split("=", 1) for pair in text.split())


def build(source: str, name: str) -> tuple[str, dict]:
    head, body = source.split("\n---\n", 1)
    meta = dict(line.split(": ", 1) for line in head.splitlines())
    text, answers, at = HEADER, {}, 0
    for tag in TAG.finditer(body):
        text += body[at:tag.start()]
        start, quote = len(text), tag.group(2)
        text, at = text + quote, tag.end()
        for part in tag.group(1).split(";"):
            term, *rest = part.split()
            facts = {key: _value(value) for key, value in _pairs(" ".join(rest)).items()}
            if term in answers:
                raise ValueError(f"{name}: {term} is tagged twice")
            answers[term] = {"status": "found", "rating": facts.pop("rating"), "quote": quote,
                             "span": [start, start + len(quote)], "facts": facts}
    text += body[at:]
    for term, rating in _pairs(meta.get("missing", "")).items():
        if term in answers:
            raise ValueError(f"{name}: {term} is both tagged and missing")
        answers[term] = {"status": "missing", "rating": rating}
    if set(answers) != set(load_terms()):
        raise ValueError(f"{name}: check these terms {set(answers) ^ set(load_terms())}")
    if "<<" in text or ">>" in text:
        raise ValueError(f"{name}: a tag was not closed")
    ordered = {term: answers[term] for term in load_terms()}
    return text, {"id": name, "title": meta["title"], "answers": ordered,
                  "sha256": hashlib.sha256(text.encode()).hexdigest()}


def main() -> None:
    for source, folder in FOLDERS.items():
        out = ROOT / folder
        out.mkdir(exist_ok=True)
        for path in sorted((ROOT / source).glob("*.txt")):
            text, labels = build(path.read_text(encoding="utf-8"), path.stem)
            (out / f"{path.stem}.txt").write_text(text, encoding="utf-8")
            (out / f"{path.stem}.json").write_text(
                json.dumps(labels, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(path.stem, labels["title"])


if __name__ == "__main__":
    main()
