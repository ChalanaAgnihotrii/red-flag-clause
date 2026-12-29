"""Scores for clause finding. Missing a risky clause costs more, so F2 favours recall."""
import subprocess
from math import sqrt


def wilson(hits: int, total: int) -> tuple[float, float]:
    """95% interval for a share, safe for small samples."""
    if not total:
        return 0.0, 1.0
    z, p = 1.96, hits / total
    middle = p + z * z / (2 * total)
    margin = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (middle - margin) / (1 + z * z / total), (middle + margin) / (1 + z * z / total)


def overlaps(span, spans) -> bool:
    return any(span[0] < end and start < span[1] for start, end in spans)


def outcome(finding, contract: str, spans: list[tuple[int, int]], locate) -> dict:
    """Judge one finding. A quote must be real AND touch a labelled clause to be correct."""
    span = finding.span or (locate(finding.quote or "", contract) if finding.status == "found" else None)
    return {"present": bool(spans), "status": finding.status,
            "quote_real": span is not None if finding.status == "found" else None,
            "correct": bool(span and spans and overlaps(span, spans))}


def score(rows: list[dict]) -> dict:
    present = [r for r in rows if r["present"]]
    said_found = [r for r in rows if r["status"] == "found"]
    # The right sentence counts for recall even if it was handed to a person. Precision looks only at "found".
    right = sum(r["correct"] for r in rows)
    precision = sum(r["correct"] for r in said_found) / len(said_found) if said_found else 0.0
    recall = right / len(present) if present else 0.0
    f2 = 5 * precision * recall / (4 * precision + recall) if precision + recall else 0.0
    low, high = wilson(right, len(present))
    return {"checks": len(rows), "present": len(present), "recall": round(recall, 3),
            "recall_low": round(low, 3), "recall_high": round(high, 3),
            "precision": round(precision, 3), "f2": round(f2, 3),
            "wrongly_missing": round(sum(r["status"] == "missing" for r in present) / len(present), 3) if present else 0,
            "sent_to_person": round(sum(r["status"] == "unclear" for r in rows) / len(rows), 3) if rows else 0,
            "quotes_real": round(sum(r["quote_real"] for r in said_found) / len(said_found), 3) if said_found else None}


def commit() -> str:
    done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return done.stdout.strip() or "unknown"
