"""Test the image check on public sample photos from scikit-image and scikit-learn (coffee, cat, rocket, temple, flower).

    pip install scikit-image pooch
    python -m evals.images             # reads ad labels that code writes on the photos; no model
    python -m evals.images --look      # also asks the vision model what is in them
"""
import argparse
import io
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from evals.metrics import commit
from postcheck.caption import Brief, Post, check
from postcheck.image import SYSTEM, as_url, open_image, read_answer, read_text

RESULTS = Path(__file__).parent / "results"
# What a brief could ask for, and the true answer.
QUESTIONS = {
    "coffee": {"a cup of coffee": "yes", "a spoon": "yes", "a saucer or plate": "yes", "a phone": "no", "a bottle": "no"},
    "chelsea": {"a cat": "yes", "the animal's whiskers": "yes", "a dog": "no", "a product box": "no", "a person's hand": "no"},
    "rocket": {"a rocket": "yes", "smoke or steam near the ground": "yes", "a car on a road": "no", "a beach umbrella": "no"},
    "china.jpg": {"a temple or pagoda": "yes", "trees": "yes", "a swimming pool": "no", "a skincare bottle": "no"},
    "flower.jpg": {"a flower": "yes", "green or blurred plants behind it": "yes", "a candle": "no", "a cup": "no"},
}
# Text written on the photo, and whether it counts as an ad label.
LABELS = {"Ad": True, "Sponsored": True, "Paid partnership": True, "#ad": True, "New drop": False, "Adore this": False,
          "Not an ad": False, "": False}


def photos() -> dict[str, Image.Image]:
    from skimage import data
    from sklearn.datasets import load_sample_image
    return {name: Image.fromarray(np.asarray(load_sample_image(name) if "." in name else getattr(data, name)()))
            for name in QUESTIONS}


def write_on(photo: Image.Image, text: str, share: float) -> Image.Image:
    """Write white text in a dark box, with letters as tall as the given share of the picture."""
    photo = photo.copy()
    pen, font = ImageDraw.Draw(photo), ImageFont.load_default(int(photo.height * share))
    if text:
        box = pen.textbbox((photo.width // 20, photo.height // 20), text, font=font)
        pen.rectangle((box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6), fill=(20, 20, 20))
        pen.text((photo.width // 20, photo.height // 20), text, font=font, fill="white")
    out = io.BytesIO()
    photo.save(out, "JPEG", quality=80)
    return open_image(out.getvalue())


def score_labels(pictures: dict) -> dict:
    result = {}
    for share in (0.03, 0.05, 0.08):
        right, mistakes = 0, []
        for name, photo in pictures.items():
            for text, is_label in LABELS.items():
                seen = read_text(write_on(photo, text, share))
                found = not any(p.code == "label_missing" for p in check(Post(media_label=seen, ai_uses=[]), Brief(brand="X")))
                right += found == is_label
                if found != is_label:
                    mistakes.append(f"{name}: \"{text}\" was read as {seen!r}")
        result[f"letters {share:.0%} of the height"] = {"pictures": len(pictures) * len(LABELS), "right": right,
                                                        "mistakes": mistakes}
    return result


def score_looks(client, pictures: dict) -> dict:
    right = asked = unsure = seen_wrongly = 0
    mistakes, start = [], time.time()
    for name, photo in pictures.items():
        url = as_url(photo)
        for wanted, truth in QUESTIONS[name].items():
            answer = read_answer(client.look(SYSTEM, f"Is this clearly visible in the picture: {wanted}?", url))
            asked += 1
            right += answer == truth
            unsure += answer == "unsure"
            seen_wrongly += answer == "yes" and truth == "no"
            if answer != truth:
                mistakes.append(f"{name}: {wanted}: {answer}")
            print(name, wanted, answer, f"{time.time() - start:.0f}s", flush=True)
    return {"model": client.model, "questions": asked, "right": right, "unsure": unsure,
            "said_yes_but_not_there": seen_wrongly, "mistakes": mistakes, "seconds_each": round((time.time() - start) / asked)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--look", action="store_true")
    args = parser.parse_args()
    pictures, path = photos(), RESULTS / "images.json"
    result = json.loads(path.read_text()) if path.exists() else {}
    result |= {"code": commit(), "labels": score_labels(pictures)}
    print(json.dumps(result["labels"], indent=1))
    if args.look:
        from models.client import HttpClient
        result["looks"] = score_looks(HttpClient(), pictures)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
