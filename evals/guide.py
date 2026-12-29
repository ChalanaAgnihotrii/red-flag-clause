"""Compare keyword, vector and combined search on questions in a creator's own words.

    python -m evals.guide
"""
import json
import os
from pathlib import Path

import yaml

from evals.metrics import commit
from models.embed import HttpEmbedder
from playbook.search import METHODS, Guide

QUESTIONS = Path(__file__).parents[1] / "data" / "questions.yaml"


def score(guide: Guide, questions: list[dict]) -> dict:
    result = {}
    for method in METHODS:
        places = []
        for item in questions:
            ids = [e.id for e in guide.search(item["q"], 10, method)]
            places.append(ids.index(item["id"]) + 1 if item["id"] in ids else None)
        n = len(places)
        result[method] = {"first": round(sum(p == 1 for p in places) / n, 3),
                          "top_4": round(sum(bool(p and p <= 4) for p in places) / n, 3),
                          "mean_reciprocal_rank": round(sum(1 / p for p in places if p) / n, 3),
                          "not_in_top_4": [q["q"] for q, p in zip(questions, places) if not p or p > 4]}
    return result


if __name__ == "__main__":
    embedder = HttpEmbedder()
    guide = Guide(os.environ["DATABASE_URL"], embedder, embedder.model)
    guide.build()
    questions = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))
    out = {"questions": len(questions), "embedding": embedder.model, "code": commit(), **score(guide, questions)}
    Path("evals/results/guide_search.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=1))
