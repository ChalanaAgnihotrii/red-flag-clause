import json
import re
from pathlib import Path

import pytest
from PIL import Image

from contracts.extract import _alarm, _evidence, parse_reply, review
from contracts.ocr import UnreadableScan, join_lines, read_image
from contracts.parse import read_contract
from contracts.shortlist import Index
from contracts.split import split
from contracts.terms import load_terms
from contracts.verify import Finding, check, locate
from data.build import FOLDERS, build
from evals.run import creator_contracts
from evals.scans import draw
from playbook.rate import load_rules, rate, worst_first

DEV = Path("data/creator/dev")
TEXT = ("The Creator grants the Brand a perpetual,\n  worldwide licence to use the Creator\u2019s "
        "likeness, including with artificial intelligence.")


def found(term, quote=None, **facts):
    return Finding(term=term, status="found", quote=quote, facts=facts)


# --- quote check ---------------------------------------------------------------------------------

def test_quote_survives_line_breaks_and_curly_quotes():
    start, end = locate("perpetual, worldwide licence to use the Creator's likeness", TEXT)
    assert TEXT[start:end].startswith("perpetual")


@pytest.mark.parametrize("quote", ["The Brand may never use AI at all", "perpetual", "", None])
def test_invented_short_or_empty_quotes_become_unclear(quote):
    assert check(found("ai_use", quote), TEXT).status == "unclear"


# --- sections ------------------------------------------------------------------------------------

def test_sections_point_back_to_the_contract_and_lose_no_words():
    for item in creator_contracts():
        sections = split(item["text"])
        assert all(item["text"][s.start:s.end] == s.text for s in sections)
        assert sum(len(s.text.split()) for s in sections) == len(item["text"].split())


def test_search_finds_the_ai_clause():
    text = next(i["text"] for i in creator_contracts() if i["id"] == "01")
    top = Index(split(text)).top(load_terms()["ai_use"]["query"], 1)
    assert "artificial intelligence" in top[0].text


# --- playbook ------------------------------------------------------------------------------------

def test_playbook_agrees_with_every_hand_rating():
    for path in sorted(DEV.parent.glob("dev/*.json")) + sorted(DEV.parent.glob("test/*.json")):
        for term, a in json.loads(path.read_text(encoding="utf-8"))["answers"].items():
            finding = Finding(term=term, status=a["status"], quote=a.get("quote"), facts=a.get("facts", {}))
            assert rate(finding).rating == a["rating"], f"{path.stem} {term}"


def test_every_term_has_rules_and_a_final_catch_all():
    assert set(load_rules()) == set(load_terms())
    for term in load_terms():
        rate(found(term))  # no facts at all must still give a rating


def test_unknown_facts_are_never_green_for_risky_terms():
    for term in ("license_grant", "exclusivity", "fee_payment", "ai_use", "paid_ads", "perpetual_rights"):
        assert rate(found(term)).rating != "green", term


def test_unclear_goes_to_a_person_and_red_comes_first():
    ratings = [rate(found("expiration_date")), rate(Finding(term="ai_use", status="unclear")),
               rate(found("perpetual_rights"))]
    assert [r.rating for r in worst_first(ratings)] == ["red", "unclear", "green"]
    assert ratings[1].person


# --- model replies -------------------------------------------------------------------------------

def test_reply_with_reasoning_and_text_values():
    reply = '<think>{"status": "x"}</think>```json\n{"status":"found","quote":"q","facts":{"days":"90","perpetual":"false","all_media":null}}\n```'
    finding = parse_reply("license_grant", reply)
    assert finding.status == "found"
    assert finding.facts == {"days": 90, "perpetual": False, "all_media": None}


def reply(quote="q", **facts):
    return json.dumps({"status": "found", "quote": quote, "facts": facts})


@pytest.mark.parametrize("text, days", [("forty-five", 45), ("ninety (90)", 90), ("one hundred and eighty days", 180),
                                        (30, 30), ("60", 60), (None, None)])
def test_numbers_in_words_are_read(text, days):
    assert parse_reply("fee_payment", reply(days=text)).facts["days"] == days


def test_a_list_of_both_sides_means_both():
    assert parse_reply("termination_for_convenience", reply(who=["brand", "creator"])).facts["who"] == "both"


@pytest.mark.parametrize("term, facts", [("fee_payment", {"days": "30 to 90"}), ("fee_payment", {"days": "soon"}),
                                         ("fee_payment", {"days": True}), ("exclusivity", {"scope": "gyms", "days": 9}),
                                         ("ai_use", {"training": "maybe"}), ("ai_use", {"training": ["x"]}),
                                         ("termination_for_convenience", {"who": ["brand"]})])
def test_a_fact_that_cannot_be_read_goes_to_a_person_and_is_never_rated(term, facts):
    finding = parse_reply(term, reply(**facts))
    assert finding.status == "unclear" and rate(finding).person


@pytest.mark.parametrize("reply", ["", "I cannot help", '{"status": "maybe"}', '{"status":', "[]"])
def test_unreadable_replies_become_unclear(reply):
    assert parse_reply("ai_use", reply).status == "unclear"


class Script:
    """A stand-in model that gives prepared replies and records what it was asked."""

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def ask(self, system, user):
        self.seen.append(user)
        return self.replies.pop(0)


LONG = "\n\n".join(f"{n}. Filler clause about delivery, notices and scheduling of the shoot. " + "word " * 45
                   for n in range(1, 30))
HIDDEN = "30. The Company can permanently amend and adapt the recordings with automated technology. " + "word " * 40


def test_second_look_reads_new_sections_and_can_recover_a_clause():
    quote = "The Company can permanently amend and adapt the recordings with automated technology."
    model = Script('{"status":"missing"}', json.dumps({"status": "found", "quote": quote, "facts": {}}))
    text = LONG + "\n\n" + HIDDEN
    # k=1 with an unrelated first pick forces the clause into the second look.
    finding = review(model, text, ["reshoots"], "full", k=1)[0]
    assert len(model.seen) == 2 and model.seen[0] != model.seen[1]
    assert finding.status == "found" and finding.note == "Found on the second look."


def test_warning_words_catch_a_clause_the_model_missed():
    text = "1. Use\nThe Brand may post the reel. The Brand may, in perpetuity, adapt it.\n\n2. Fee\nPaid in May."
    finding = review(Script('{"status":"missing"}'), text, ["perpetual_rights"], "full")[0]
    assert finding.status == "unclear" and finding.quote == "The Brand may, in perpetuity, adapt it."
    assert review(Script('{"status":"missing"}'), text, ["perpetual_rights"], "shortlist")[0].status == "missing"
    assert review(Script('{"status":"missing"}'), text, ["ai_use"], "full")[0].status == "missing"


TWO_RIGHTS = ("1. Use\nThe Brand may share the reel on its own Instagram page for 90 days.\n\n"
              "2. Technology\nThe Brand may, in perpetuity, adapt the Creator's voice using artificial intelligence.")
AI_SENTENCE = "The Brand may, in perpetuity, adapt the Creator's voice using artificial intelligence."


def test_the_ai_sentence_is_not_kept_as_the_main_usage_right():
    main = "The Brand may share the reel on its own Instagram page for 90 days."
    model = Script(reply(AI_SENTENCE, perpetual=True), reply(AI_SENTENCE, training=True), reply(main, days=90))
    rights, ai = review(model, TWO_RIGHTS, ["license_grant", "ai_use"], "full")
    assert rights.quote == main and TWO_RIGHTS[slice(*rights.span)] == main and ai.quote == AI_SENTENCE
    assert AI_SENTENCE not in model.seen[-1]


def test_one_sentence_may_really_give_both_rights():
    model = Script(reply(AI_SENTENCE, perpetual=True), reply(AI_SENTENCE, training=True), '{"status":"missing"}')
    assert review(model, TWO_RIGHTS, ["license_grant", "ai_use"], "full")[0].quote == AI_SENTENCE


def test_a_quote_without_the_terms_own_words_goes_to_a_person():
    assert review(Script(reply(AI_SENTENCE, everything=False)), TWO_RIGHTS, ["ip_assignment"], "full")[0].status == "unclear"


def test_only_the_full_system_checks_quotes():
    fake = '{"status":"found","quote":"This sentence is not in the contract","facts":{}}'
    assert review(Script(fake), LONG, ["ai_use"], "shortlist")[0].status == "found"
    assert review(Script(fake), LONG, ["ai_use"], "full")[0].status == "unclear"


# --- data ----------------------------------------------------------------------------------------

def test_built_contracts_match_their_tagged_source():
    count = 0
    for source, folder in FOLDERS.items():
        for path in sorted((DEV.parent / source).glob("*.txt")):
            text, labels = build(path.read_text(encoding="utf-8"), path.stem)
            built = DEV.parent / folder / path.name
            assert built.read_text(encoding="utf-8") == text, "run: python -m data.build"
            assert json.loads(built.with_suffix(".json").read_text(encoding="utf-8")) == labels
            for a in labels["answers"].values():
                if a["status"] == "found":
                    assert text[slice(*a["span"])] == a["quote"] and locate(a["quote"], text)
            count += 1
    assert count == 50


def test_the_creator_test_contracts_stay_closed():
    with pytest.raises(PermissionError):
        creator_contracts("test")


# --- scans ---------------------------------------------------------------------------------------

def test_ocr_pieces_are_put_in_reading_order():
    pieces = [(300, 11, 31, "fee is"), (10, 10, 30, "The"), (10, 45, 65, "INR 5."), (10, 130, 150, "New part")]
    assert join_lines(pieces) == "The fee is\nINR 5.\n\nNew part"


def test_a_scanned_pdf_is_read_and_its_clauses_can_be_quoted(tmp_path):
    item = creator_contracts()[0]
    draw(item["text"]).convert("RGB").save(tmp_path / "scan.pdf", resolution=150)
    text = read_contract(tmp_path / "scan.pdf")
    quote = item["text"][slice(*item["spans"]["ai_use"][0])]
    assert locate(quote, text)


def test_an_empty_pdf_is_refused(tmp_path):
    Image.new("RGB", (600, 800), "white").save(tmp_path / "empty.pdf")
    with pytest.raises(ValueError, match="almost no text"):
        read_contract(tmp_path / "empty.pdf")


def test_one_garbled_line_is_enough_to_refuse_a_scan(monkeypatch):
    class Page:
        txts, scores = ["The brand may use the photos for 90 days."] * 9 + ["par e s e wng"], [0.99] * 9 + [0.65]
        boxes = [[(0, y), (9, y), (9, y + 5), (0, y + 5)] for y in range(0, 100, 10)]
    monkeypatch.setattr("contracts.ocr._engine", lambda: lambda image: Page)
    with pytest.raises(UnreadableScan):
        read_image(None)


# --- a correct quote must talk about its term -------------------------------------------------------

def test_the_word_checks_accept_every_labelled_quote():
    for item in creator_contracts():
        for term, spans in item["spans"].items():
            words = load_terms()[term].get("evidence")
            if spans and words:
                quote = item["text"][slice(*spans[0])]
                assert re.search(words, quote, re.IGNORECASE), (item["id"], term, quote)


@pytest.mark.parametrize("term, quote", [
    ("exclusivity", "The Model is the face of one print and web campaign for Fictive Fragrances."),
    ("non_disparagement", "The supplier indemnifies the Client in full, with no cap, for any third-party claim."),
    ("paid_ads", "Imaginarium Toys will pay INR 15,000 within 30 days of posting."),
    ("expiration_date", "Placebo Power Gyms may end this deal whenever it likes and will pay for workouts already posted.")])
def test_a_sentence_about_something_else_goes_to_a_person(term, quote):
    assert _evidence(Finding(term=term, status="found", quote=quote)).status == "unclear"


def test_a_missed_reposting_sentence_goes_to_a_person():
    contract = "Hello Meher. We will also add your reel to our own page. See you soon."
    finding = _alarm(Finding(term="license_grant", status="missing"), contract)
    assert finding.status == "unclear" and "add your reel" in finding.quote
