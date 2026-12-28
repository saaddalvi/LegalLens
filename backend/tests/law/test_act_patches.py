"""The corrections in sources/act_patches.json, as they come out of the real sources."""

import json
import re
from datetime import date
from functools import cache
from pathlib import Path

import pytest

from legallens.law.build_corpus import parse_all, read_sources
from legallens.law.ingestion.sources import (
    CRIMINAL_PDFS,
    EVERYDAY_PDFS,
    load_criminal_codes,
    load_everyday_acts,
)

BACKEND = Path(__file__).resolve().parents[2]
RAW_DIR = BACKEND / "data" / "raw"
HAVE_PDFS = all(
    (RAW_DIR / folder / p.filename).exists()
    for folder, pdfs in (("criminal", CRIMINAL_PDFS), ("everyday", EVERYDAY_PDFS))
    for p in pdfs.values()
)
needs_pdfs = pytest.mark.skipif(
    not HAVE_PDFS, reason="the source PDFs are not in backend/data/raw"
)


@cache
def records() -> dict[str, list[dict]]:
    return {**load_criminal_codes(RAW_DIR)[0], **load_everyday_acts(RAW_DIR)}


def section(act: str, number: str) -> str:
    return next(r["text"] for r in records()[act] if r["section"] == number)


@needs_pdfs
def test_a_tenancy_notice_need_not_expire_with_the_month():
    text = section("tpa", "106")
    assert "expiring with the end" not in text
    assert "immoveable" not in text
    assert re.findall(r"(?m)^\((\d)\)", text) == ["1", "2", "3", "4"]
    assert "shall commence from the date of receipt of notice" in " ".join(text.split())


@needs_pdfs
def test_bail_sub_sections_are_whole_and_in_order():
    text = section("bnss", "480")
    assert re.findall(r"(?m)^\((\d)\)", text) == ["1", "2", "3", "4", "5", "6", "7"]
    assert (
        "at the discretion of such officer or Court, on the execution by him of a bond "
        "for his appearance as hereinafter provided."
    ) in " ".join(text.split())


@pytest.mark.parametrize("load", [load_criminal_codes, load_everyday_acts])
def test_patches_for_an_unknown_act_are_an_error(tmp_path, load):
    patches = tmp_path / "act_patches.json"
    patches.write_text(json.dumps({"nonsuch": {"replacements": []}}))
    # tmp_path holds no PDFs: the patches are refused before any is read
    with pytest.raises(ValueError, match="nonsuch"):
        load(tmp_path, act_patches=patches)


def flat(act: str, number: str) -> str:
    return " ".join(section(act, number).split())


@needs_pdfs
@pytest.mark.parametrize(
    "act, number, last_words",
    [
        ("contract", "23", "under the Indian Penal Code (45 of 1860)."),
        ("bsa", "50", "reputation or disposition has been shown."),
        ("iea", "16", "through the Dead Letter Office, are relevant."),
        ("osh", "58", "or any class of contractors."),
        ("mta", "40", "the question of title or ownership of premises."),
        ("ipc", "95", "would complain of such harm."),
    ],
)
def test_a_section_ends_with_its_own_words(act, number, last_words):
    assert flat(act, number).endswith(last_words)


@needs_pdfs
def test_no_footnote_digit_is_left_in_the_corrected_evidence_act_sections():
    for number, words in {
        "1": "but not to affidavits presented",
        "3": "all Judges and Magistrates, and all persons",
        "5": "prescribed by the Code of Civil Procedure.",
        "25": "made to a police-officer, shall",
        "26": "presence of a Magistrate, shall",
        "30": "attempt to commit, the offence. Illustrations",
    }.items():
        assert words in flat("iea", number)
    assert "Procedure, any Court records" in flat("iea", "3")
    assert "“Document” means any matter" in flat("iea", "3")
    assert "Words printed lithographed" in section("iea", "3")
    assert "1882 (10 of 1882)" in flat("iea", "26")


@needs_pdfs
def test_amendment_notes_and_side_headings_are_not_in_the_text():
    assert "Subs. by" not in section("ipc", "376")
    assert "fine]\n(2) Whoever" in section("ipc", "376")
    assert "Ins. by" not in "".join(
        section("ipc", n) for n in ("153AA", "153B", "166A", "174A")
    )
    assert flat("ipc", "216B").startswith(
        "[Definition of “harbour” in sections 212, 216 and 216A.] Rep. by the Indian Penal"
    )
    assert "between landlord and tenant; (f) any other" in flat("mta", "19")
    assert "to the opposite party; (e) the Rent Court" in flat("mta", "35")
    assert "prescribed, by–– (a) delivering" in flat("mta", "38")
    assert section("crpc", "378").count("under clause (a)] or an order") == 2


@needs_pdfs
@pytest.mark.parametrize(
    "act, number, gone, present",
    [
        (
            "cpa",
            "55",
            [],
            [
                (
                    "the age of sixty-seven years. (1A) Notwithstanding anything contained in this Act,"
                    " the qualifications, manner of selection, appointment, salaries and allowances,"
                    " resignation, removal and other conditions of service and eligibility for"
                    " reappointment of a President and members of the National Commission under this"
                    " Act shall be governed by the provisions of the Tribunals Reforms Act, 2026."
                    " (2) Neither the salary"
                ),
            ],
        ),
        (
            "ir",
            "44",
            [
                "the Finance Act, 2017",
                "below the rank of Joint Secretary",
                "or a Tribunal, then",
                "sub-section (4) or sub-section (5)",
            ],
            [
                (
                    "single Administrative Member. (4) Notwithstanding anything contained in this Act,"
                    " the qualifications, manner of selection, appointment, salaries and allowances,"
                    " resignation, removal and other conditions of service and eligibility for"
                    " reappointment of Judicial Member and Administrative Member of an Industrial"
                    " Tribunal under this Act shall be governed by the provisions of the Tribunals"
                    " Reforms Act, 2026. (5) The term of office"
                ),
                (
                    "(9) If, for any reason, a vacancy (other than a temporary absence) occurs in a"
                    " National Industrial Tribunal or the Tribunal constituted by the State Government"
                    " under sub-section (1), then, such vacancy shall be filled up in such manner as"
                    " may be prescribed, without prejudice to sub-section (5), and the proceeding shall"
                    " be continued before such National Industrial Tribunal or the Tribunal constituted"
                    " by the State Government, from the stage at which the vacancy is filled. (10) The"
                ),
            ],
        ),
        (
            "ir",
            "104",
            ["may specify that the provisions of", "repealed by like notifications"],
            [
                (
                    "(1) The following enactments shall stand repealed on and from the date appointed in"
                    " the notification issued under sub-section (3) of section 1, namely:— (a) the"
                    " Trade Unions Act, 1926; (b) the Industrial Employment (Standing Orders) Act,"
                    " 1946; and (c) the Industrial Disputes Act, 1947. (1A) Notwithstanding such repeal"
                    " under sub-section (1), the functioning of the Tribunals and statutory authorities"
                    " functioning under the Acts so repealed shall continue to function till such"
                    " Tribunals and other statutory authorities becomes functional under this Code."
                    " (2) Notwithstanding such repeal"
                ),
            ],
        ),
    ],
)
def test_the_acts_of_2026_are_applied(act, number, gone, present):
    text = flat(act, number)
    assert [words for words in gone if words in text] == []
    assert [words for words in present if words not in text] == []


@needs_pdfs
@pytest.mark.parametrize(
    "act, number, gone, present",
    [
        # words the source's print lacks or gets wrong
        (
            "crpc",
            "110",
            "dangerous to render",
            "so desperate and dangerous as to render",
        ),
        (
            "crpc",
            "125",
            "section in living",
            "under this section is living in adultery, or",
        ),
        (
            "crpc",
            "125",
            "that they are living separately by mutual consent.",
            "by mutual consent, the Magistrate shall cancel the order.",
        ),
        (
            "contract",
            "225",
            "injurycaused",
            "in respect of injury caused to such agent",
        ),
        (
            "ss",
            "41",
            "dependant or disablement benefit",
            "availing dependants’ benefit or disablement benefit",
        ),
        ("ss", "53", "(Condition of", "(Conditions of Service)"),
        ("ss", "142", "The Targeted Delivery", "the Aadhaar (Targeted Delivery"),
        ("ss", "154", "competnet", "competent"),
        # footnote numbers
        ("iea", "14", "fact. 2", "shall also be a relevant fact. Illustrations"),
        ("iea", "24", "2promise", "inducement, threat or promise having reference"),
        ("iea", "100", "1(10", "Indian Succession Act, 1865 (10 of 1865) as to"),
        ("contract", "53", "1from", "entitled to compensation from the other party"),
        # a clause the Criminal Law (Amendment) Act, 2018 omitted
        (
            "ipc",
            "376",
            "when she is under sixteen",
            "knowing her to be pregnant; or(j)commits rape, on a woman incapable",
        ),
        # the list the same Act put in, printed after a word it replaced
        (
            "ipc",
            "228A",
            "section 376A, [section 376A",
            "under section 376, [section 376A, section 376AB, section 376B,",
        ),
    ],
)
def test_a_wrong_word_is_gone_and_the_right_one_is_there(act, number, gone, present):
    text = flat(act, number)
    assert gone not in text
    assert present in text


def currency() -> list[dict]:
    path = BACKEND / "sources" / "currency.json"
    return json.loads(path.read_text(encoding="utf-8"))["acts"]


@needs_pdfs
@pytest.mark.skipif(
    not (RAW_DIR / "constitution_of_india.json").exists(),
    reason="the Constitution dataset is not in backend/data/raw",
)
def test_every_act_in_force_says_what_date_it_is_current_to():
    provisions = parse_all(
        **read_sources(RAW_DIR, BACKEND / "sources" / "constitution_patches.json")
    )
    in_force = {p.act for p in provisions if p.status == "in_force"}
    assert sorted(entry["act"] for entry in currency()) == sorted(in_force)


def test_an_act_with_no_date_says_why():
    for entry in currency():
        assert entry["sources"]
        date.fromisoformat(entry["checked"])
        for amendment in entry["amendments"]:
            date.fromisoformat(amendment["in_force"])
        if entry["current_to"] is None:
            assert entry["unconfirmed"]
        else:
            date.fromisoformat(entry["current_to"])
