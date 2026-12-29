"""Check a post before it goes live: ad label, hashtags, mentions, dates and AI label.

Plain code with rules from postcheck/rules. No model is used, so the same post always gets the same answer.
"""
import re
from datetime import date
from difflib import get_close_matches
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

NOTICE = "This checks labels and the brief only. It is not legal advice, and it has not looked at the picture or video."
AI_LABEL = re.compile(r"\b(created|made|generated|enhanced|edited)\s+(using|with|by)\s+(ai|artificial intelligence)\b"
                      r"|\bai[- ](generated|created|made|enhanced|edited)\b", re.IGNORECASE)
HASHTAG = re.compile(r"#(\w+)")
MENTION = re.compile(r"(?<![\w.])@([\w.]*\w)")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Brief(Strict):
    brand: str
    hashtags: list[str] = []
    mentions: list[str] = []
    publish_from: date | None = None
    publish_until: date | None = None


class Post(Strict):
    caption: str = ""
    publish_on: date | None = None
    platform_tag: bool = False                # the platform's own paid partnership tag is switched on
    media_label: str = ""                     # the ad label shown on the picture or video itself
    video_seconds: float | None = Field(default=None, gt=0)
    label_seconds: float | None = Field(default=None, ge=0)
    ai_uses: list[str] | None = None          # names from the rules file; None means not answered yet


class Problem(BaseModel):
    code: str
    level: Literal["fix", "check"]            # "check" means a person must decide
    message: str


@lru_cache
def load_rules(country: str = "india") -> dict:
    if not re.fullmatch(r"[a-z_]+", country):
        raise ValueError("Unknown country.")
    return yaml.safe_load((Path(__file__).with_name("rules") / f"{country}.yaml").read_text(encoding="utf-8"))


def _labels(text: str, words: list[str]) -> list[re.Match]:
    """Find words used as a label, not as part of a sentence: "#ad", "Ad |", "Sponsored by"."""
    names = "|".join(re.escape(w).replace(r"\ ", r"[ ]?") for w in sorted(words, key=len, reverse=True))
    return list(re.finditer(
        rf"#(?:{names})\b"                                                       # a hashtag
        rf"|^[^\w#@\n]*(?:{names})[ \t]*(?=[^\w\s'\u2019&?]|$)"                   # first on a line, then a mark or emoji
        rf"|[\[(](?:{names})[\])]"                                               # in brackets
        rf"|\b(?:sponsored by|(?:paid )?partnership with|in (?:paid )?(?:partnership|collaboration) with|free gift from)\b",
        text, re.IGNORECASE | re.MULTILINE))


DENIED = re.compile(r"\b(not|isn['\u2019]?t|never)\s+(an?\s+|paid\s+|being\s+)*(ad|advert|advertisement|sponsored|collab\w*|partnership)\b"
                    r"|#(notanad|notsponsored|notad)\b", re.IGNORECASE)
PARTNERED = re.compile(r"\b(partnered|teamed up|collaborated|collabed) with\b", re.IGNORECASE)


def _buried(text: str, label: re.Match) -> bool:
    """True when the label is a hashtag in a group of three or more and is not the first one."""
    if not label.group().startswith("#"):
        return False
    for group in re.finditer(r"#\w+(?:\s*#\w+){2,}", text):
        if group.start() < label.start() < group.end():
            return True
    return False


def _at_end(text: str, label: re.Match) -> bool:
    """True when the label comes after the message, with only hashtags, mentions or marks behind it."""
    rest = re.sub(r"[#@][\w.]+", "", text[label.end():])
    return bool(re.search(r"\w", text[:label.start()])) and not re.search(r"\w", rest)


def _visible_end(text: str, limit: int) -> int:
    """Where "more" is likely to cut the caption: after the limit, or after three lines."""
    lines = [m.start() for m in re.finditer("\n", text)]
    return min(limit, lines[2] if len(lines) > 2 else limit)


def _ad_label(post: Post, rules: dict) -> list[Problem]:
    accepted, wrong = rules["ad_label"]["accepted"], rules["ad_label"]["not_accepted"]
    problems = []
    if DENIED.search(post.caption):
        problems.append(Problem(code="label_denied", level="fix",
                                message="The caption says this is not an ad, but you have a deal with the brand."))
    if not post.caption.strip():
        return problems + _on_screen(post, rules)

    # Blank out denials first, so "not sponsored by" is not read as "sponsored by".
    text = DENIED.sub(lambda m: "_" * len(m.group()), post.caption)
    found = _labels(text, accepted)
    end = _visible_end(post.caption, rules["visible_characters"])
    late = [m.end() > end or _at_end(text, m) for m in found]
    if any(not is_late and not _buried(text, m) for m, is_late in zip(found, late)):
        return problems
    if found:
        buried = any(_buried(text, m) and m.end() <= end for m in found)
        problems.append(Problem(code="label_buried" if buried else "label_late", level="fix", message=(
            "The ad label is buried in a group of hashtags. Put it first." if buried
            else "The ad label comes too late. It must not be at the end or behind \"more\". Put it first.")))
    elif post.platform_tag:
        problems.append(Problem(code="label_only_in_tag", level="check",
                                message="Only the platform's tag shows this is an ad. Add a label such as \"Ad\" to the caption too."))
    elif close := _labels(text, wrong) or list(PARTNERED.finditer(text)):
        problems.append(Problem(code="label_not_accepted", level="fix", message=(
            f"\"{close[0].group().strip()}\" is not an accepted ad label. Use \"Ad\" or \"Sponsored\" at the start.")))
    else:
        problems.append(Problem(code="label_missing", level="fix",
                                message="There is no ad label. Start the caption with \"Ad\" or \"Sponsored\"."))
    return problems


def _on_screen(post: Post, rules: dict) -> list[Problem]:
    if not _labels(post.media_label, rules["ad_label"]["accepted"]):
        return [Problem(code="label_missing", level="fix",
                        message="There is no caption, so the picture or video itself must show a label such as \"Ad\".")]
    if post.video_seconds is None:
        return []
    for step in rules["ad_label"]["on_screen"]:
        if post.video_seconds <= step["up_to_seconds"]:
            needed = step.get("at_least_seconds", post.video_seconds * step.get("at_least_share", 0))
            needed = round(needed, 1)
            if (post.label_seconds or 0) < needed - 0.05:
                return [Problem(code="label_too_short", level="fix",
                                message=f"Show the label on the video for at least {needed:g} seconds.")]
            return []
    return [Problem(code="label_long_video", level="check",
                    message="In a video this long, the label must stay for the whole part about the brand. Please check it.")]


def _brief(post: Post, brief: Brief) -> list[Problem]:
    problems = []
    for code, name, mark, pattern, wanted in (
            ("hashtag_missing", "hashtag", "#", HASHTAG, brief.hashtags),
            ("mention_missing", "mention", "@", MENTION, brief.mentions)):
        used = {m.lower() for m in pattern.findall(post.caption)}
        for item in wanted:
            plain = item.lstrip(mark).lower()
            if plain not in used:
                close = get_close_matches(plain, used, 1, 0.8)
                hint = f" You wrote {mark}{close[0]}." if close else ""
                problems.append(Problem(code=code, level="fix", message=f"The {name} {mark}{item.lstrip(mark)} is missing.{hint}"))
    if brief.publish_from or brief.publish_until:
        first, last = brief.publish_from or date.min, brief.publish_until or date.max
        if post.publish_on is None:
            problems.append(Problem(code="date_unknown", level="check", message="Add the publishing date to check it against the brief."))
        elif not first <= post.publish_on <= last:
            problems.append(Problem(code="wrong_date", level="fix",
                                    message=f"{post.publish_on} is outside the dates in the brief."))
    return problems


def _ai(post: Post, rules: dict) -> list[Problem]:
    """The creator says what AI was used. The check never guesses it from the picture."""
    ai = rules["ai_label"]
    if post.ai_uses is None:
        return [Problem(code="ai_not_answered", level="check", message="Say which AI you used, or that you used none.")]
    problems = []
    for use in post.ai_uses:
        if use in ai["not_allowed"]:
            problems.append(Problem(code="ai_not_allowed", level="fix",
                                    message=f"{ai['not_allowed'][use]} This is not allowed, even with a label."))
        elif use not in ai["needed"] and use not in ai["not_needed"]:
            problems.append(Problem(code="ai_unsure", level="check",
                                    message=f"The rules here do not cover \"{use}\". Ask a qualified person if it needs a label."))
    needed = [use for use in post.ai_uses if use in ai["needed"]]
    if needed and not AI_LABEL.search(f"{post.caption}\n{post.media_label}"):
        early = post.publish_on is not None and post.publish_on < ai["starts"]
        problems.append(Problem(
            code="ai_label_missing", level="check" if early else "fix",
            message=f"{ai['needed'][needed[0]]} Add a label such as \"Video created using AI\"."
                    + (f" The rule starts on {ai['starts']}." if early else "")))
    return problems


def check(post: Post, brief: Brief, country: str = "india") -> list[Problem]:
    """List what to fix first, then what a person should check. An empty list is not a legal clearance: see NOTICE."""
    rules = load_rules(country)
    problems = _ad_label(post, rules) + _brief(post, brief) + _ai(post, rules)
    return sorted(problems, key=lambda p: p.level != "fix")
