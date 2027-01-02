"""The nine family Acts, as they come out of the real India Code prints."""

import re
from functools import cache
from pathlib import Path

import pytest

from legallens.core.models import Provision
from legallens.law.ingestion.everyday_acts import (
    EVERYDAY_ACTS,
    FAMILY_ACTS,
    parse_everyday_act,
)
from legallens.law.ingestion.india_code import india_code_sections
from legallens.law.ingestion.notes import apply_notes, load_notes
from legallens.law.ingestion.sources import (
    EVERYDAY_PDFS,
    load_family_acts,
    read_everyday_pdf_pages,
)

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
needs_pdfs = pytest.mark.skipif(
    not all(
        (RAW_DIR / "everyday" / EVERYDAY_PDFS[k].filename).exists()
        for k in (*FAMILY_ACTS, "sma_ic")
    ),
    reason="the source PDFs are not in backend/data/raw",
)


@cache
def records() -> dict[str, list[dict]]:
    return load_family_acts(RAW_DIR)


def flat(act: str, number: str) -> str:
    return " ".join(
        next(r["text"] for r in records()[act] if r["section"] == number).split()
    )


def numbers(last: int, *inserted: str, gone: tuple[int, ...] = ()) -> list[str]:
    """1 to `last` with the `inserted` lettered sections in place and the repealed ones out."""
    plain = [str(n) for n in range(1, last + 1) if n not in gone]
    return sorted([*plain, *inserted], key=lambda s: (int(re.match(r"\d+", s)[0]), s))


SECTIONS = {
    "hma": numbers(29, "13A", "13B", "21A", "21B", "21C", "23A", "28A", gone=(6,)),
    "sma": numbers(51, "21A", "27A", "39A", "40A", "40B", "40C"),
    "dv": numbers(37),
    "dpa": numbers(10, "4A", "8A", "8B"),
    "sca": numbers(32),
    "shariat": numbers(6, gone=(5,)),
    "dmma": numbers(5),
    "mw86": numbers(7),
    "mw19": numbers(8),
}


@needs_pdfs
@pytest.mark.parametrize("act", SECTIONS)
def test_every_live_section_is_there_once_and_in_order(act):
    assert [r["section"] for r in records()[act]] == SECTIONS[act]


def test_the_nine_acts_are_in_force_with_those_counts():
    assert set(FAMILY_ACTS) == set(SECTIONS)
    for key, act in FAMILY_ACTS.items():
        assert EVERYDAY_ACTS[key] is act
        assert act.status == "in_force"
        assert act.expected_count == (len(SECTIONS[key]), len(SECTIONS[key]))


@needs_pdfs
@pytest.mark.parametrize(
    "act, number, words",
    [
        ("hma", "13", "treated the petitioner with cruelty; or"),
        ("hma", "13B", "living separately for a period of one year or more"),
        ("sma", "27", "treated the petitioner with cruelty; or"),
        ("dv", "12", "may present an application to the Magistrate"),
        ("dv", "31", "imprisonment of either description for a term which may extend to one year"),
        ("dpa", "3", "not be less than five years, and with fine which shall not be less than fifteen thousand rupees"),
        ("dpa", "8", "shall be non-bailable and non-compoundable."),
        ("sca", "9", "shall not exceed ten thousand rupees per month"),
        ("dmma", "2", "whereabouts of the husband have not been known for a period of four years"),
        ("mw86", "3", "maintenance to be made and paid to her within the iddat period"),
        ("mw19", "4", "imprisonment for a term which may extend to three years"),
    ],
)  # fmt: skip
def test_the_words_people_ask_about(act, number, words):
    assert words in flat(act, number)


@needs_pdfs
@pytest.mark.parametrize(
    "act, words",
    [
        ("sma", "on such date as the Central Government"),
        ("dv", "on such date as the Central Government"),
        ("dpa", "on such date as the Central Government"),
        ("dv", "(2) It extends to the whole of India. (3)"),
        ("shariat", "(2) It extends to the whole of India."),
        ("dmma", "(2) It extends to the whole of India."),
    ],
)
def test_no_footnote_digit_is_left_in_section_1(act, words):
    assert words in flat(act, "1")
    assert not re.search(r"\d\.?$|date ?\d", flat(act, "1"))


@needs_pdfs
def test_words_the_prints_run_together_are_parted():
    assert "(b) no court shall take cognizance" in flat("dpa", "7")
    assert "institution or organisation recognised in this behalf" in flat("dpa", "7")
    assert "sub-section (1) of section 12, the Magistrate" in flat("dv", "19")
    assert "under sections 12, 18, 19, 20, 21, 22 and 23" in flat("dv", "28")


@needs_pdfs
def test_no_state_amendment_is_in_the_text():
    every = " ".join(r["text"] for recs in records().values() for r in recs)
    assert not re.search(r"Haryana|Uttar Pradesh|Kerala|Vide", every)
    # the Uttar Pradesh clause on cruelty, and the Haryana limit of one year
    assert "persistently or repeatedly treated" not in flat("hma", "13")
    assert "Deputy Superintendent" not in flat("dpa", "7")


@needs_pdfs
def test_leprosy_is_no_ground_for_divorce():
    """The Personal Laws (Amendment) Act, 2019 (6 of 2019) took it out of all of these."""
    for act, number in (("hma", "13"), ("sma", "27"), ("dmma", "2")):
        assert "leprosy" not in flat(act, number)


@needs_pdfs
def test_the_special_marriage_act_is_word_for_word_the_print_of_2026():
    """The print as on 15 April 2026 has words cut in two by spaces, so an older print is the
    source; but for spaces and the shape of dashes and quotes, the two must be the same."""

    def squeeze(text: str) -> str:
        text = re.sub(r"[—–―-]", "-", re.sub(r"\s+", "", text))
        return re.sub(r"[“”‖]", '"', re.sub(r"[‘’]", "'", text))

    newest = india_code_sections(read_everyday_pdf_pages(RAW_DIR, "sma_ic"))
    ours = {r["section"]: squeeze(r["text"]) for r in records()["sma"]}
    # what the newest print's text layer adds: the footnote mark on "date" in section 1, and the
    # heading "CHAPTER V III", cut in two, after section 41
    theirs = {
        r["section"]: squeeze(r["text"])
        .replace("suchdate4as", "suchdateas")
        .removesuffix("CHAPTERVIIIMISCELLANEOUS")
        for r in newest
    }
    assert ours == theirs


def provisions() -> dict[tuple[str, str], Provision]:
    parsed = [p for k, recs in records().items() for p in parse_everyday_act(k, recs)]
    acts = {p.act for p in parsed}
    noted = apply_notes(parsed, [n for n in load_notes() if n["act"] in acts])
    return {(p.act, p.number): p for p in noted}


@needs_pdfs
def test_a_note_says_the_court_struck_out_adult_male():
    section = provisions()["Protection of Women from Domestic Violence Act", "2"]
    assert "means any adult male person" in " ".join(section.text.split())
    assert section.note.startswith(
        'The Supreme Court struck the words "adult male" out of clause (q)'
    )
    assert "a woman can be a respondent too" in section.note


@needs_pdfs
@pytest.mark.parametrize(
    "act, number, cited, now",
    [
        ("Hindu Marriage Act", "13", "section 125 of the Code of Criminal", "Bharatiya Nagarik Suraksha Sanhita 144"),
        ("Hindu Marriage Act", "17", "sections 494 and 495 of the Indian Penal", "Bharatiya Nyaya Sanhita 82"),
        ("Special Marriage Act", "9", "section 193 of the Indian Penal", "Bharatiya Nyaya Sanhita 229"),
        ("Maintenance and Welfare of Parents and Senior Citizens Act", "12", "Chapter IX of the Code of Criminal", "Chapter X of the Bharatiya Nagarik Suraksha Sanhita (sections 144 to 147)"),
        ("Special Marriage Act", "27", "section 125 of the Code of Criminal", "Bharatiya Nagarik Suraksha Sanhita 144"),
        ("Special Marriage Act", "43", "section 495 of the Indian Penal", "Bharatiya Nyaya Sanhita 82"),
        ("Special Marriage Act", "44", "section 494 and section 495 of the Indian Penal", "Bharatiya Nyaya Sanhita 82"),
        ("Special Marriage Act", "45", "section 199 of the Indian Penal", "Bharatiya Nyaya Sanhita 236"),
        ("Protection of Women from Domestic Violence Act", "5", "section 498A of the Indian Penal", "Bharatiya Nyaya Sanhita 85 and 86"),
        ("Protection of Women from Domestic Violence Act", "20", "section 125 of the Code of Criminal", "Bharatiya Nagarik Suraksha Sanhita 144"),
        ("Protection of Women from Domestic Violence Act", "31", "section 498A of the Indian Penal", "Bharatiya Nyaya Sanhita 85 and 86"),
        ("Muslim Women (Protection of Rights on Divorce) Act", "5", "sections 125 to 128 of the Code of Criminal", "Bharatiya Nagarik Suraksha Sanhita 144 to 147"),
    ],
)  # fmt: skip
def test_a_note_names_what_replaced_a_section_of_the_old_codes(act, number, cited, now):
    section = provisions()[act, number]
    assert cited in " ".join(section.text.split())
    assert now in section.note and "1 July 2024" in section.note


@needs_pdfs
def test_a_note_says_the_2019_act_reaches_jammu_and_kashmir():
    section = provisions()["Muslim Women (Protection of Rights on Marriage) Act", "1"]
    assert "except the State of Jammu and Kashmir" in " ".join(section.text.split())
    assert "31 October 2019" in section.note


@needs_pdfs
@pytest.mark.parametrize(
    "act",
    ["Muslim Personal Law (Shariat) Application Act", "Dissolution of Muslim Marriages Act"],
)  # fmt: skip
def test_a_note_keeps_the_puducherry_exception_that_is_only_in_a_footnote(act):
    section = provisions()[act, "1"]
    assert "Renoncants" not in section.text
    assert "does not apply to the Renoncants" in section.note


@needs_pdfs
def test_a_note_says_the_husbands_duty_does_not_end_with_the_iddat_period():
    section = provisions()["Muslim Women (Protection of Rights on Divorce) Act", "3"]
    assert "paid to her within the iddat period" in " ".join(section.text.split())
    assert "not confined to the iddat period" in section.note
    assert "Danial Latifi, 2001" in section.note


@needs_pdfs
@pytest.mark.parametrize("number", ["3", "5"])
def test_a_note_says_a_divorced_muslim_woman_can_use_the_general_law_too(number):
    section = provisions()["Muslim Women (Protection of Rights on Divorce) Act", number]
    assert "Mohd. Abdul Samad, 2024" in section.note
    assert "Bharatiya Nagarik Suraksha Sanhita 144" in section.note
