"""Split a contract into sections and remember where each one starts."""
import re
from dataclasses import dataclass

MIN_WORDS, MAX_WORDS = 40, 220
# A new section starts at a blank line or a line opening with "3.", "3.1", "(a)", "Section 4".
BOUNDARY = re.compile(
    r"\n\s*\n|\n(?=\s*(?:(?:section|article|clause)\s+\w+|\d+(?:\.\d+)*[.)]?\s|\([a-z0-9]{1,3}\)\s))",
    re.IGNORECASE)
SENTENCE = re.compile(r"(?<=[.;:])\s+(?=[A-Z(\"])")


@dataclass(frozen=True)
class Section:
    start: int
    end: int
    text: str


def _pieces(text: str, start: int, end: int, pattern: re.Pattern) -> list[tuple[int, int]]:
    spans, at = [], start
    for match in pattern.finditer(text, start, end):
        if match.start() > at:
            spans.append((at, match.start()))
        at = match.end()
    if at < end:
        spans.append((at, end))
    return spans


def _count(text: str, span: tuple[int, int]) -> int:
    return len(text[span[0]:span[1]].split())


def _merge(text: str, spans: list[tuple[int, int]], target: int) -> list[tuple[int, int]]:
    """Join neighbours while the result stays under MAX_WORDS and the first is short."""
    merged: list[tuple[int, int]] = []
    for span in spans:
        if merged and _count(text, merged[-1]) < target \
                and _count(text, (merged[-1][0], span[1])) <= MAX_WORDS:
            merged[-1] = (merged[-1][0], span[1])
        else:
            merged.append(span)
    return merged


def split(text: str) -> list[Section]:
    spans: list[tuple[int, int]] = []
    for span in _pieces(text, 0, len(text), BOUNDARY):
        if _count(text, span) > MAX_WORDS:
            spans += _merge(text, _pieces(text, *span, SENTENCE), MAX_WORDS)
        else:
            spans.append(span)
    return [Section(a, b, text[a:b]) for a, b in _merge(text, spans, MIN_WORDS)
            if text[a:b].strip()]
