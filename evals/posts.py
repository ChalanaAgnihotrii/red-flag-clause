"""Score the caption check on the invented posts.

    python -m evals.posts
"""
from pathlib import Path

import yaml

from postcheck.caption import Brief, Post, check

POSTS = Path(__file__).parents[1] / "data" / "posts" / "dev.yaml"


def load(path: Path = POSTS) -> list[tuple[str, Post, Brief, set[str]]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    briefs = {name: Brief(**brief) for name, brief in data["briefs"].items()}
    cases = []
    for p in data["posts"]:
        post = Post(caption=p["caption"], publish_on=p.get("date"), ai_uses=p.get("ai"),
                    **{k: p[k] for k in ("platform_tag", "media_label", "video_seconds", "label_seconds") if k in p})
        cases.append((p["id"], post, briefs[p["brief"]], set(p["expect"])))
    return cases


def score(cases) -> dict:
    result = {"posts": len(cases), "problems": 0, "caught": 0, "false_alarms": 0, "posts_right": 0, "mistakes": []}
    for name, post, brief, expected in cases:
        found = {p.code for p in check(post, brief)}
        result["problems"] += len(expected)
        result["caught"] += len(expected & found)
        result["false_alarms"] += len(found - expected)
        result["posts_right"] += found == expected
        if found != expected:
            result["mistakes"].append(f"{name}: expected {sorted(expected)}, got {sorted(found)}")
    return result


if __name__ == "__main__":
    for key, value in score(load()).items():
        print(f"{key}: {value}")
