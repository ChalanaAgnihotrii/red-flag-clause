"""How many clauses survive scanning? Prints contracts to images, spoils them, then reads them back.

    python -m evals.scans
"""
import json
import textwrap
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from contracts.ocr import UnreadableScan, read_image
from contracts.verify import locate
from evals.metrics import commit
from evals.run import creator_contracts

WAYS = {"clean": {}, "tilted": {"angle": 1.5}, "phone photo": {"angle": -1, "blur": 1.2, "noise": 18, "size": 0.75},
        "poor fax": {"angle": 1, "blur": 2.0, "noise": 45, "size": 0.45}}


def draw(text: str) -> Image.Image:
    page = Image.new("L", (1240, 1754), 250)
    pen, font, y = ImageDraw.Draw(page), ImageFont.load_default(24), 60
    for paragraph in text.split("\n"):
        for line in textwrap.wrap(paragraph, 88) or [""]:
            pen.text((90, y), line, font=font, fill=20)
            y += 34 if line else 16
    return page


def spoil(page: Image.Image, angle=0.0, blur=0.0, noise=0.0, size=1.0) -> Image.Image:
    page = page.rotate(angle, fillcolor=250).filter(ImageFilter.GaussianBlur(blur))
    page = page.resize((int(page.width * size), int(page.height * size)))
    dots = np.random.default_rng(0).normal(0, noise, (page.height, page.width))
    return Image.fromarray(np.clip(np.asarray(page) + dots, 0, 255).astype("uint8")).convert("RGB")


def nearly(quote: str, text: str) -> bool:
    """True if the clause is there with at most 1 character in 20 wrong."""
    quote, text = ("".join(s.lower().split()) for s in (quote, text))
    same = SequenceMatcher(None, text, quote, autojunk=False)
    start = same.find_longest_match()
    begin = max(0, start.a - start.b)
    part = text[begin:begin + len(quote)]
    return SequenceMatcher(None, part, quote, autojunk=False).ratio() >= 0.95


def main() -> None:
    result, items = {}, creator_contracts()[:10]
    for name, how in WAYS.items():
        clauses = exact = close = refused = 0
        for item in items:
            quotes = [item["text"][slice(*spans[0])] for spans in item["spans"].values() if spans]
            clauses += len(quotes)
            try:
                text = read_image(np.asarray(spoil(draw(item["text"]), **how)))
            except UnreadableScan:
                refused += 1
                continue
            exact += sum(locate(q, text) is not None for q in quotes)
            close += sum(nearly(q, text) for q in quotes)
        result[name] = {"clauses": clauses, "read_word_for_word": exact, "read_with_small_slips_at_most": close,
                        "contracts_refused_as_unreadable": refused}
        print(name, result[name])
    out = {"contracts": len(items), "code": commit(), **result}
    Path("evals/results/scans.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
