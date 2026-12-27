"""Does the search put the right clause in front of the model?

If the clause is not in the shortlist, no model can find it, so this comes first.
A clause counts as found only if the shortlist covers at least 90% of its text.
    python -m evals.shortlist
"""
import json
import random
import re
from pathlib import Path

from contracts.ranker import Ranker, touches
from contracts.shortlist import Index
from contracts.split import split
from contracts.terms import load_terms
from evals.cuad import Contract, cuad_terms, load
from evals.metrics import commit, wilson

KS = (4, 8, 12)
SYSTEMS = ("random", "keyword", "trained")


def covers(sections, spans) -> bool:
    """At least one labelled clause sits (almost) fully inside the chosen sections."""
    return any(sum(max(0, min(s.end, end) - max(s.start, start)) for s in sections)
               >= 0.9 * (end - start) for start, end in spans)


def _runs(text: str) -> set:
    words = re.findall(r"[a-z]+", text.lower())
    return {tuple(words[i:i + 8]) for i in range(len(words) - 7)}


def near_copies(dev: list[Contract], fit: list[Contract]) -> set[str]:
    """Dev contracts sharing over 10% of their 8-word runs with one training contract."""
    known, copies = [_runs(c.text) for c in fit], set()
    for contract in dev:
        runs = _runs(contract.text)
        if max(len(runs & other) for other in known) > 0.1 * max(len(runs), 1):
            copies.add(contract.title)
    return copies


def main() -> None:
    terms = list(cuad_terms())
    fit, dev = load("fit"), load("dev")
    ranker, copies = Ranker.train(fit, terms), near_copies(dev, fit)
    rng, rows, share = random.Random(0), [], {k: [0, 0] for k in KS}
    for contract in dev:
        sections = split(contract.text)
        index, trained = Index(sections), ranker.scores(sections)
        for term in terms:
            spans = contract.spans[term]
            scores = {"random": [rng.random() for _ in sections],
                      "keyword": index.scores(load_terms()[term]["query"]), "trained": trained[term]}
            for name in SYSTEMS:
                order = sorted(range(len(sections)), key=lambda i: -scores[name][i])
                for k in KS:
                    top = [sections[i] for i in order[:k]]
                    if name == "trained":
                        share[k][0] += sum(len(s.text.split()) for s in top)
                        share[k][1] += len(contract.text.split())
                    if spans:
                        rows.append((name, k, term, covers(top, spans),
                                     contract.creator_like, contract.title in copies))

    def score(name, k, keep=lambda row: True) -> dict:
        found = [row[3] for row in rows if row[0] == name and row[1] == k and keep(row)]
        low, high = wilson(sum(found), len(found))
        return {"clauses": len(found), "recall": round(sum(found) / len(found), 3),
                "low": round(low, 3), "high": round(high, 3)}

    result = {
        "code_before_run": commit(), "split": "dev: 100 CUAD training contracts, never used to fit",
        "found_means": "at least 90% of one labelled clause is in the shortlist",
        "overall": {f"{n}@{k}": score(n, k) for n in SYSTEMS for k in KS},
        "sponsorship_endorsement_marketing_promotion@8": {n: score(n, 8, lambda r: r[4]) for n in SYSTEMS},
        f"without_{len(copies)}_near_copies@8": {n: score(n, 8, lambda r: not r[5]) for n in SYSTEMS},
        "by_term@8": {t: {n: score(n, 8, lambda r: r[2] == t) for n in SYSTEMS} for t in terms},
        "share_of_contract_read": {f"trained@{k}": round(a / b, 3) for k, (a, b) in share.items()}}
    Path("evals/results/shortlist_dev.json").write_text(json.dumps(result, indent=2) + "\n")
    for name, s in result["overall"].items():
        print(f"{name:12}{s['recall']:.1%}  ({s['low']:.1%} to {s['high']:.1%})  n={s['clauses']}")
    for t, row in result["by_term@8"].items():
        print(f"{t:28} n={row['keyword']['clauses']:<4} keyword {row['keyword']['recall']:.0%}  "
              f"trained {row['trained']['recall']:.0%}")
    print(json.dumps({k: v for k, v in result.items() if "@8" in k and not k.startswith("by")}, indent=1))
    print("Share of the contract read:", result["share_of_contract_read"])


if __name__ == "__main__":
    main()
