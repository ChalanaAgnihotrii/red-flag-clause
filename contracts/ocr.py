"""Read a scanned page with RapidOCR. It is small, runs without a GPU and needs no download later.

    pip install -e ".[ocr]"
"""
from functools import lru_cache
from statistics import mean, median

import numpy as np

MIN_CONFIDENCE = 0.85  # for the page
MIN_LINE_CONFIDENCE = 0.8  # in evals.scans, good lines scored 0.86 or more and garbled ones 0.65 or less


class UnreadableScan(ValueError):
    """The scan is too poor to trust. A wrong word could hide a dangerous clause."""


@lru_cache
def _engine():
    try:
        import logging

        from rapidocr import RapidOCR
    except ImportError as error:
        raise UnreadableScan('This is a scan. Install the reader for scans: pip install -e ".[ocr]"') from error
    logging.getLogger("RapidOCR").setLevel(logging.WARNING)
    # By default, lines it is unsure of vanish without a word. Keep them, so read_image can refuse.
    return RapidOCR(params={"Global.text_score": 0.0})


def join_lines(lines: list[tuple[float, float, float, str]]) -> str:
    """Put (left, top, bottom, text) pieces in reading order. A wide gap starts a new paragraph."""
    if not lines:
        return ""
    height = median(bottom - top for _, top, bottom, _ in lines)
    rows: list[list[tuple]] = []
    for line in sorted(lines, key=lambda l: (l[1] + l[2]) / 2):
        middle = (line[1] + line[2]) / 2
        if rows and middle - mean((l[1] + l[2]) / 2 for l in rows[-1]) < height / 2:
            rows[-1].append(line)
        else:
            rows.append([line])
    text, last = "", None
    for row in rows:
        middle = mean((l[1] + l[2]) / 2 for l in row)
        text += "" if last is None else "\n\n" if middle - last > 2 * height else "\n"
        text += " ".join(l[3] for l in sorted(row))
        last = middle
    return text


def read_image(image) -> str:
    """Read one page, given as an RGB array."""
    result = _engine()(image)
    if not result.txts:
        return ""
    # Long lines count for more, so one odd mark does not reject a good page.
    sure = sum(s * len(t) for s, t in zip(result.scores, result.txts)) / sum(len(t) for t in result.txts)
    lost = [t for s, t in zip(result.scores, result.txts) if s < MIN_LINE_CONFIDENCE and len(t) > 3]
    if sure < MIN_CONFIDENCE or lost:
        raise UnreadableScan("The scan is hard to read. Please scan it again in good light, flat and straight.")
    return join_lines(_pieces(result, 0))


def _pieces(result, at_least: float) -> list[tuple[float, float, float, str]]:
    return [(float(min(p[0] for p in box)), float(min(p[1] for p in box)), float(max(p[1] for p in box)), text)
            for box, text, score in zip(result.boxes, result.txts, result.scores) if score >= at_least]


def read_pieces(image, at_least: float) -> list[tuple[float, float, float, str]]:
    """The separate bits of text on a photo, leaving out those the reader is unsure of."""
    result = _engine()(image)
    return _pieces(result, at_least) if result.txts else []


def read_page(path, number: int) -> str:
    import pypdfium2
    document = pypdfium2.PdfDocument(path)
    try:
        return read_image(np.asarray(document[number].render(scale=200 / 72).to_pil().convert("RGB")))
    finally:
        document.close()
