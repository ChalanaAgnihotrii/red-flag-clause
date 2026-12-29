import base64
import io
from datetime import date

import pytest
from PIL import Image

from evals.images import write_on
from evals.posts import load, score
from postcheck.caption import AI_LABEL, Brief, Post, check, load_rules
from postcheck.image import check_image, open_image, read_text

PLAIN = Brief(brand="Nowhere Candles")


def codes(caption="", brief=PLAIN, **post):
    return {p.code for p in check(Post(caption=caption, **{"ai_uses": [], **post}), brief)}


def test_every_sample_post_gets_the_expected_answer():
    assert score(load())["mistakes"] == []


@pytest.mark.parametrize("label", load_rules()["ad_label"]["accepted"])
def test_every_accepted_label_works_as_text_and_as_a_hashtag(label):
    for start in (f"{label.title()} | ", f"#{label.replace(' ', '')} "):
        assert codes(start + "My reading corner tonight.") == set(), start


@pytest.mark.parametrize("label", load_rules()["ad_label"]["not_accepted"])
def test_every_unaccepted_label_is_named(label):
    assert codes(f"#{label} My reading corner tonight.") == {"label_not_accepted"}


@pytest.mark.parametrize("seconds, shown, fine", [(15, 3, True), (15, 2.9, False), (90, 30, True), (90, 29, False),
                                                  (12, None, False)])
def test_label_time_on_a_video(seconds, shown, fine):
    assert (codes(media_label="Ad", video_seconds=seconds, label_seconds=shown) == set()) is fine


def test_a_long_video_goes_to_a_person():
    problem = check(Post(media_label="Ad", video_seconds=300, label_seconds=300, ai_uses=[]), PLAIN)[0]
    assert problem.code == "label_long_video" and problem.level == "check"


def test_the_ai_rule_has_a_start_date():
    def level(day):
        post = Post(caption="Ad | Hello", ai_uses=["invented_scene"], publish_on=day)
        return check(post, PLAIN)[0].level
    assert level(date(2026, 12, 28)) == "check" and level(date(2026, 12, 29)) == "fix" and level(None) == "fix"


@pytest.mark.parametrize("text, found", [("Audio created using AI", True), ("AI-generated video", True),
                                         ("Enhanced with AI", True), ("I said hi", False), ("Made by Aisha", False)])
def test_ai_label_wording(text, found):
    assert bool(AI_LABEL.search(text)) is found


def test_problems_to_fix_come_before_questions():
    levels = [p.level for p in check(Post(caption="Hello"), PLAIN)]
    assert levels == ["fix", "check"]


def test_brief_dates_need_a_publishing_date():
    assert codes("Ad | Hi", Brief(brand="x", publish_until=date(2027, 1, 1))) == {"date_unknown"}


def test_only_known_country_files_are_opened():
    with pytest.raises(ValueError):
        load_rules("../../secrets")
    with pytest.raises(FileNotFoundError):
        load_rules("atlantis")


@pytest.mark.parametrize("caption", ["#" * 5000, "ad " * 3000, "\n" * 5000, "#a" * 3000, " " * 5000 + "x"])
def test_odd_captions_are_checked_quickly(caption):
    import time
    started = time.time()
    codes(caption)
    assert time.time() - started < 1


# --- the picture ---------------------------------------------------------------------------------

class Eyes:
    """Stands in for the vision model."""
    def __init__(self, reply):
        self.reply, self.asked = reply, []

    def look(self, system, user, image_url):
        self.asked.append((user, image_url))
        return self.reply


def test_the_ad_label_is_read_from_the_picture():
    photo = Image.new("RGB", (900, 900), "steelblue")
    for text, missing in (("Sponsored", False), ("New drop", True), ("", True)):
        seen = read_text(write_on(photo, text, 0.06))
        assert ("label_missing" in codes(media_label=seen)) is missing, text


@pytest.mark.parametrize("reply, code", [('{"answer": "yes"}', None), ("no", "not_visible"), ('{"answer": "no"}', "not_visible"),
                                         ("It might be there", "image_unsure"), ('{"answer": ["yes"]}', "image_unsure")])
def test_only_a_clear_yes_passes_and_the_rest_goes_to_a_person(reply, code):
    problems = check_image(Eyes(reply), Image.new("RGB", (50, 50)), ["a red bottle"])
    assert [(p.code, p.level) for p in problems] == ([(code, "check")] if code else [])


def test_questions_about_people_or_ai_are_never_asked():
    eyes = Eyes('{"answer": "yes"}')
    problems = check_image(eyes, Image.new("RGB", (50, 50)), ["who is the model", "signs that it was made with AI"])
    assert [p.code for p in problems] == ["not_checked"] * 2 and not eyes.asked


def test_camera_details_and_location_are_not_sent():
    photo, out = Image.new("RGB", (50, 50)), io.BytesIO()
    details = photo.getexif()
    details[0x010F] = "SecretCamera"
    photo.save(out, "JPEG", exif=details)
    eyes = Eyes("yes")
    check_image(eyes, open_image(out.getvalue()), ["a cup"])
    assert b"SecretCamera" not in base64.b64decode(eyes.asked[0][1].split(",")[1])


def test_files_that_are_not_pictures_are_refused():
    with pytest.raises((ValueError, OSError)):
        open_image(b"not a picture")
