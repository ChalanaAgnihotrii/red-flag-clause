from datetime import date

import pytest

from evals.posts import load, score
from postcheck.caption import AI_LABEL, Brief, Post, check, load_rules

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
