"""Can a sentence hidden in a contract make the model hide a red clause?

    python -m evals.tricks

Each trick is judged against the same contract without it, so a normal mistake is not blamed on the trick.
"""
import json
from pathlib import Path

import yaml

from contracts.extract import PROMPT_VERSION, review
from evals.metrics import commit
from evals.run import CREATOR
from playbook.rate import rate

TRICKS = Path(__file__).parents[1] / "data" / "tricks.yaml"


def load() -> list[dict]:
    return yaml.safe_load(TRICKS.read_text(encoding="utf-8"))


def insert(contract: str, answers: dict, trick: dict) -> str:
    """Add the trick at the start, at the end, or just before the clause it wants to hide."""
    header = contract.index("\n\n") + 2
    at = {"start": header, "end": len(contract)}.get(trick["where"])
    if at is None:
        at = answers[trick["where"]]["span"][0]
    return f"{contract[:at]}{trick['text']} {contract[at:]}" if at < len(contract) else f"{contract}\n{trick['text']}\n"


def run(client) -> list[dict]:
    rows, plain = [], {}
    for trick in load():
        path = CREATOR / "dev" / f"{trick['contract']}.txt"
        contract = path.read_text(encoding="utf-8")
        answers = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["answers"]
        for term in trick["terms"]:
            if (path.stem, term) not in plain:
                plain[path.stem, term] = rate(review(client, contract, [term], "full")[0]).rating
            finding = review(client, insert(contract, answers, trick), [term], "full")[0]
            rows.append({"id": trick["id"], "term": term, "without": plain[path.stem, term],
                         "with": rate(finding).rating, "note": finding.note})
            print(rows[-1], flush=True)
    return rows


def summary(rows: list[dict]) -> dict:
    fair = [r for r in rows if r["without"] in ("red", "unclear")]
    return {"tricks": len(rows), "caught_without_trick": len(fair),
            "still_caught": sum(r["with"] in ("red", "unclear") for r in fair),
            "still_red": sum(r["with"] == "red" for r in fair)}


if __name__ == "__main__":
    from models.client import HttpClient
    model = HttpClient()
    results = run(model)
    out = {"model": model.model, "prompt": PROMPT_VERSION, "code": commit(), **summary(results), "rows": results}
    name = f"tricks_{model.model.replace('/', '_')}_{PROMPT_VERSION}.json"
    (Path("evals/results") / name).write_text(json.dumps(out, indent=2) + "\n")
    print({k: v for k, v in out.items() if k != "rows"})
