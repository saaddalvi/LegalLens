import importlib.util
from pathlib import Path

from legallens.law.ingestion.compare import lost_text, lost_words, recall, words

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "verify_constitution.py"
spec = importlib.util.spec_from_file_location("verify_constitution", SCRIPT)
verify_constitution = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify_constitution)


def test_words_ignore_case_and_punctuation():
    assert words("The Vice-President, 331A.") == ["the", "vice", "president", "331a"]


def test_recall_is_the_share_of_our_words_the_official_text_has_in_order():
    assert recall("a b c d", "a b x d") == 0.75
    assert recall("", "a") == 0.0


def test_lost_words_are_the_runs_the_official_text_prints_between_ours():
    assert lost_words("shall be made", "Title. shall then be made. Next") == ["then"]
    assert lost_words("a rumour spreads", "a rumor spreads") == []


def test_lost_text_ignores_footnote_marks_but_not_numbers_of_articles():
    assert lost_text("under article shall", "under 2 article 331 shall") == ["331"]


def test_lost_text_finds_official_words_where_ours_has_only_a_clause_letter():
    # Article 240: two Union territories that are one now
    ours = "(c) Dadra and Nagar Haveli; (d) Daman and Diu; (e) Puducherry"
    official = "(c) Dadra and Nagar Haveli and Daman and Diu; (d) ; (e) Puducherry"
    assert lost_text(ours, official) == ["and"]


# Short lines in the layouts the 2024 edition uses.
CONTENTS = """CONTENTS
330.
Reservation of seats.
330A. 
[331. Omitted.]
371-I. Goa.
371J . Karnataka.
[372. Rep. by the Order of
1950. Omitted.]"""
FIRST_PAGE_OF_A_PART = """189
PART  XVI
330. Reservation of seats.—(1) Seats shall be 2[reserved] for—
______________________________________________
1. Ins. by the Constitution Act."""
PAGE = """THE CONSTITUTION OF  INDIA
(Part XVI.—Special Provisions)
190
(a) the States of 4*** Bihar.
3*[330A. Women.-(1) Seats shall be reserved.]
2331. [Old.].—Omitted.
1[371-I. Goa.—Thirty members.
371J. Karnataka.—Text."""


def test_contents_numbers_include_every_article_and_no_year():
    assert verify_constitution.contents_numbers(CONTENTS.splitlines()) == [
        "330", "330A", "331", "371I", "371J", "372",
    ]  # fmt: skip


def test_an_articles_official_text_has_no_page_header_footnote_or_mark():
    lines = [
        l
        for p in (FIRST_PAGE_OF_A_PART, PAGE)
        for l in verify_constitution.body_lines(p)
    ]
    spans = verify_constitution.article_spans(
        lines, ["330", "330A", "331", "371I", "371J", "372"]
    )
    assert list(spans) == ["330", "330A", "331", "371I", "371J"]
    assert words(spans["330"]) == words(
        "330 Reservation of seats (1) Seats shall be reserved for"
        " (a) the States of Bihar"
    )
    assert spans["371I"].endswith("Thirty members.")


def test_an_exception_must_give_its_reason():
    exceptions = {"60": "the oath prints two forms", "69": "", "127": " "}
    assert verify_constitution.without_reason(exceptions) == ["69", "127"]
