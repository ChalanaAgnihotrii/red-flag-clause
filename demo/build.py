"""Build the public demo page. It shows recorded runs, so it needs no server, no key and no model.

    python -m demo.build                                    # page.html + runs.json -> index.html
    python -m demo.build --record evals/results/FILE.jsonl  # first take new runs from a scored result (needs a model)
"""
import argparse
import json
from pathlib import Path

from agent.nodes import Nodes
from app.service import samples
from contracts.terms import load_terms
from contracts.verify import locate
from evals.run import creator_contracts
from models.client import HttpClient, ModelClient

HERE = Path(__file__).parent
NAMES = {"11": ("Imaginary Ethnic Wear", "Asha"), "12": ("Nowhere Candles", "Ravi"), "13": ("Nonesuch Beauty", "Meera"),
         "14": ("Atlantis Bay Resorts", "Kabir"), "15": ("Hypothetical Games", "Tara")}  # all invented


def record(client: ModelClient, result: Path, model: str) -> dict:
    """Rate the recorded findings and write one draft for each contract."""
    rows: dict[str, list[dict]] = {}
    for line in result.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        rows.setdefault(row["contract"], []).append(row)
    nodes, runs = Nodes(client, store=None), []
    for item in creator_contracts():
        if item["id"] not in rows:
            continue
        brand, creator = NAMES[item["id"]]
        findings = [{k: r[k] for k in ("term", "status", "quote", "facts", "note")} for r in rows[item["id"]]]
        deal = {"brand": brand, "creator": creator, "contract": item["text"], "findings": findings}
        deal |= nodes.rate(deal)
        deal |= nodes.draft(deal)
        expected = {r["term"]: r["expected"] for r in rows[item["id"]]}
        runs.append({"id": item["id"], "title": samples()[item["id"]].title, "text": item["text"], "draft": deal["draft"],
                     "risks": [{**{k: r[k] for k in ("rating", "why", "ask", "person", "quote")},
                                "label": load_terms()[r["term"]]["label"], "expected": expected[r["term"]],
                                "span": locate(r["quote"], item["text"]) if r["quote"] else None}
                               for r in deal["ratings"]]})
        print(item["id"], deal["draft_note"] or "written by the model", flush=True)
    return {"model": model, "runs": runs}


def page(data: dict | None = None) -> str:
    data = data or json.loads((HERE / "runs.json").read_text(encoding="utf-8"))
    # "<" is escaped so that no contract text can close the script tag.
    packed = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return (HERE / "page.html").read_text(encoding="utf-8").replace("/*RUNS*/null", packed)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    if args.record:
        summary = json.loads(args.record.with_suffix(".json").read_text(encoding="utf-8"))
        data = record(HttpClient(), args.record, summary["model"])
        (HERE / "runs.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (HERE / "index.html").write_text(page(), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
