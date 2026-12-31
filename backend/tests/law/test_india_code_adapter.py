"""India Code's prints of the family Acts -> section records, on excerpts of real pypdf output."""

import pytest

from legallens.law.ingestion.india_code import india_code_sections

CONTENTS = """3 
 
THE HINDU MARRIAGE ACT, 1955 
ARRANGEMENT OF SECTIONS 
PRELIMINARY 
SECTIONS 
1. Short title and extent. 
2. Application of Act. 
IndiaCode"""

START = """5 
 
THE HINDU MARRIAGE ACT, 1955 
ACT NO. 25 OF 19551 
[18th May, 1955.] 
BE it enacted by Parliament in the Sixth Year of the Republic of India as follows:— 
PRELIMINARY 
1. Short title and extent.—(1) This Act may be called the Hindu Marriage Act, 1955. 
(2) It extends to the whole of India 2***, and applies also to Hindus domiciled in the territories to 
which this Act extends who are outside the said territories. 
 
1. The Act has been extended to Dadra and Nagar Haveli (w.e.f. 1-7-1965) by Reg. 6 of 1963, s. 2 and Schedule I and to 
Pondicherry (w.e.f 1-10-1963) with modifications by Reg. 7 of 1963, s. 3 and the Schedule I. 
2. The words “except the State of Jammu and Kashmir” omitted by Act 34 of 2019, s. 95 and Sch. V  
(w.e.f. 31-10-2019). 
IndiaCode"""


def act(*bodies: str) -> list[dict]:
    """The records of an Act whose sections, from 2, are in `bodies`, one to a page."""
    pages = [f"{n} \n \n{body}\nIndiaCode" for n, body in enumerate(bodies, start=6)]
    return india_code_sections([CONTENTS, START, *pages])


def text(records: list[dict], number: str) -> str:
    return next(r["text"] for r in records if r["section"] == number)


def test_the_contents_list_and_the_long_title_are_not_sections():
    assert [r["section"] for r in act()] == ["1"]


def test_page_numbers_stamps_and_footnotes_are_left_out():
    assert text(act(), "1") == (
        "(1) This Act may be called the Hindu Marriage Act, 1955.\n"
        "(2) It extends to the whole of India, and applies also to Hindus domiciled in the"
        " territories to\n"
        "which this Act extends who are outside the said territories."
    )


def test_a_section_runs_on_to_the_next_page():
    records = act(
        "2. Definitions.—In this Act,— \n(a) “custom” means a rule; ",
        "(b) “usage” also. ",
    )
    assert text(records, "2") == (
        "In this Act,—\n(a) “custom” means a rule;\n(b) “usage” also."
    )


def test_a_footnote_marked_with_a_star_is_left_out():
    records = act(
        "2. Extent.—It extends to the whole of India *except the State of Jammu and Kashmir. \n"
        "*. Now applicable to the Union territory of Jammu and Kashmir by the Notification of  \n"
        "Government of India, M/o Home Affairs vide No. S.O. 3912 (E)."
    )
    assert text(records, "2") == (
        "It extends to the whole of India except the State of Jammu and Kashmir."
    )


def test_amendment_marks_go_and_the_words_they_touch_stay_apart():
    records = act(
        "2. Transfer.—(1) within3[three months] after the date; punishable2[with fine], the age of 2 [twenty-one years]. \n"
        "1[(2)] He has 4* * * been absent;5*** and the court shall 7* * * pay. \n"
        "6*    *  *   *  * \n"
        "2[(3) Every rule shall be laid.] "
    )
    assert text(records, "2") == (
        "(1) within three months after the date; punishable with fine, the age of twenty-one years.\n"
        "(2) He has been absent; and the court shall pay.\n"
        "(3) Every rule shall be laid."
    )


def test_a_star_mark_does_not_take_the_full_stop_after_it():
    assert text(act("2. Extent.—It extends to India 1***. "), "2") == (
        "It extends to India."
    )


def test_an_inserted_section_has_its_letter():
    records = act(
        "2. Divorce.—A marriage may be dissolved. \n"
        "3[2A. Alternate relief.—The court may pass a decree. \n"
        "2B. Divorce by mutual consent.—Both may ask.] "
    )
    assert [r["section"] for r in records] == ["1", "2", "2A", "2B"]
    assert text(records, "2B") == "Both may ask."


@pytest.mark.parametrize(
    "heading",
    [
        "2. Notice to be served when the husband’s whereabouts are not     \nknown. — ",
        "2. Offences to be cognizable, etc., and to be bailable and non-compoundable.—",
        "2. Grounds for decree. –– ",
        "2. Marriage Officers.―",
    ],
)
def test_headings_as_the_prints_set_them(heading):
    assert text(act(heading + "In a suit, it applies. "), "2") == (
        "In a suit, it applies."
    )


def test_a_numbered_line_out_of_turn_is_not_a_section():
    records = act(
        "2. Repeals.—These are repealed:— \n9. The Oudh Laws Act.—All of it. "
    )
    assert [r["section"] for r in records] == ["1", "2"]


@pytest.mark.parametrize(
    "repealed",
    [
        "2. [Guardianship in marriage.] Omitted by the Child Marriage Restraint (Amendment) Act, 1978 \n(2 of 1978), s. 6. ",
        "2. [Dissolution of marriage by Court in certain circumstances.]—Rep. by the Dissolution of Muslim \nMarriages Act , 1939. ",
        "2. [Repeals] Rep. by the Repealing and Amending Act, 1960 (58 of 1960). ",
    ],
)
def test_a_repealed_section_has_no_record_and_does_not_join_its_neighbours(repealed):
    records = act(repealed + "\n3. Ceremonies.—A marriage may be solemnized. ")
    assert [r["section"] for r in records] == ["1", "3"]
    assert "by the" not in text(records, "1")


def test_what_a_state_changed_is_left_out():
    records = act(
        "2. Penalty.—He shall be punished. \n"
        "STATE AMENDMENT \nHaryana \n“2. Penalty.—He shall not. \n",
        "3. Other.—Not the Act's own. \n[Vide Haryana Act 38 of 1976, s. 2] \n"
        "3. Cognizance.—No court shall try it. \n"
        # a later block of the same print has only the State's name above it
        "Haryana \nFor section 3, substitute:— \n[Vide Haryana Act 38 of 1976, s. 4] \n"
        "4. Rules.—The State of Haryana may make rules. ",
    )
    assert [r["section"] for r in records] == ["1", "2", "3", "4"]
    assert text(records, "2") == "He shall be punished."
    assert text(records, "3") == "No court shall try it."
    assert text(records, "4") == "The State of Haryana may make rules."


def test_a_state_amendment_that_does_not_close_is_an_error():
    with pytest.raises(ValueError, match="Vide"):
        act("2. Penalty.—Fine. \nSTATE AMENDMENT \nKerala. \nSubstitute this. ")


@pytest.mark.parametrize(
    "end", ["STATEMENT OF OBJECTS AND REASONS", "THE FIRST SCHEDULE", "———————"]
)
def test_the_act_ends_before_what_is_printed_after_it(end):
    records = act(f"2. Savings.—Nothing changes. \n{end} \nThis Bill revises the law. ")
    assert text(records, "2") == "Nothing changes."


def test_chapters_are_numbered_and_their_titles_dropped():
    records = act(
        "CHAPTER II \nPOWERS AND DUTIES OF OFFICERS, \nSERVICE PROVIDERS, ETC. \n"
        "2. Duties.—He shall report. \n"
        "3. More duties.—He shall assist. "
    )
    assert [(r["section"], r["chapter"]) for r in records][1:] == [
        ("2", "Chapter II"),
        ("3", "Chapter II"),
    ]
    assert text(records, "2") == "He shall report."


def test_an_act_with_headings_but_no_chapters_keeps_the_headings_as_chapters():
    records = act("HINDU MARRIAGES \n2. Conditions.—A marriage may be solemnized. ")
    assert [r["chapter"] for r in records] == ["Preliminary", "Hindu marriages"]
    assert "MARRIAGES" not in text(records, "1")


def test_an_act_with_neither_has_an_empty_chapter():
    page = (
        "4 \nACT NO. 8 OF 1939 \nIt is hereby enacted as \nfollows: –– \n"
        "1. Short title.—This Act. \nIndiaCode"
    )
    assert india_code_sections([page]) == [
        {"section": "1", "chapter": "", "text": "This Act."}
    ]


def test_a_print_with_no_enacting_words_is_an_error():
    with pytest.raises(ValueError, match="enact"):
        india_code_sections([CONTENTS])
