"""Score a model on contracts with known answers.

    python -m evals.run --data creator --system full
    python -m evals.run --data cuad --system one_prompt --limit 20

Results are saved check by check, so an interrupted run continues where it stopped.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

from contracts.extract import PROMPT_VERSION, SYSTEMS, review
from contracts.terms import load_terms
from contracts.verify import Finding, locate
from evals.cuad import cuad_terms, load
from evals.metrics import commit, outcome, score
from playbook.rate import rate

CREATOR = Path(__file__).parents[1] / "data" / "creator"


def creator_contracts(split: str = "dev", open_test: bool = False) -> list[dict]:
    if split == "test" and not open_test:
        raise PermissionError("The test contracts stay closed until the code is frozen.")
    items = []
    for path in sorted((CREATOR / split).glob("*.json")):
        labels = json.loads(path.read_text(encoding="utf-8"))
        items.append({"id": labels["id"], "text": path.with_suffix(".txt").read_text(encoding="utf-8"),
                      "spans": {t: [tuple(a["span"])] if "span" in a else []
                                for t, a in labels["answers"].items()},
                      "ratings": {t: a["rating"] for t, a in labels["answers"].items()}})
    return items


def cuad_contracts(split: str, open_test: bool) -> list[dict]:
    return [{"id": c.title, "text": c.text, "spans": c.spans, "ratings": None}
            for c in load(split, open_test)]


def run(client, items: list[dict], terms: list[str], system: str, out: Path, ranker=None) -> list[dict]:
    done = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
    finished = {row["contract"] for row in done}
    for item in items:
        if item["id"] in finished:
            continue
        started, rows = time.time(), []
        for finding in review(client, item["text"], terms, system, ranker=ranker):
            row = {"contract": item["id"], "term": finding.term, "quote": finding.quote,
                   "facts": finding.facts, "note": finding.note,
                   **outcome(finding, item["text"], item["spans"][finding.term], locate)}
            if item["ratings"]:
                row["rating"], row["expected"] = rate(finding).rating, item["ratings"][finding.term]
            rows.append(row)
        with out.open("a", encoding="utf-8") as file:
            file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        done += rows
        print(f"{item['id'][:60]:60} {time.time() - started:5.0f}s", flush=True)
    return done


def summary(rows: list[dict], terms: list[str]) -> dict:
    result = {"all": score(rows), "by_term": {t: score([r for r in rows if r["term"] == t]) for t in terms}}
    rated = [r for r in rows if "expected" in r]
    if rated:
        red = [r for r in rated if r["expected"] == "red"]
        result["rating_correct"] = round(sum(r["rating"] == r["expected"] for r in rated) / len(rated), 3)
        # The dangerous mistake: a red clause shown to the creator as green or amber.
        result["red_shown_as_safer"] = sum(r["rating"] in ("green", "amber") for r in red)
        result["red_total"] = len(red)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", choices=("creator", "cuad"), default="creator")
    parser.add_argument("--system", choices=SYSTEMS, default="full")
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--ids", help="only these creator contracts, such as 11-15")
    parser.add_argument("--open-test", action="store_true", help="only after the code is frozen")
    args = parser.parse_args()

    from models.client import HttpClient
    client, ranker = HttpClient(), None
    if args.data == "cuad":
        items, terms = cuad_contracts(args.split, args.open_test), list(cuad_terms())
        if args.system != "one_prompt":
            from contracts.ranker import Ranker
            ranker = Ranker.train(load("fit"), terms)
    else:
        items, terms = creator_contracts(args.split, args.open_test), list(load_terms())
    if args.ids:
        first, last = args.ids.split("-")
        items = [i for i in items if first <= i["id"] <= last]
    items = items[:args.limit]

    model = client.model.replace("/", "_")
    split = f"{args.split}{args.ids or ''}"
    stem = f"{args.data}_{split}_{args.system}_{model}_{PROMPT_VERSION}"
    folder = Path("evals/results")
    rows = run(client, items, terms, args.system, folder / f"{stem}.jsonl", ranker)
    wanted = {item["id"] for item in items}
    rows = [r for r in rows if r["contract"] in wanted]
    result = {"system": args.system, "model": client.model, "prompt": PROMPT_VERSION, "code": commit(),
              "data": args.data, "split": split, "contracts": len(items),
              "data_sha256": hashlib.sha256("".join(i["text"] for i in items).encode()).hexdigest(),
              "calls_this_run": client.calls, "tokens_this_run": client.tokens, **summary(rows, terms)}
    (folder / f"{stem}.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "by_term"}, indent=2))


if __name__ == "__main__":
    main()
