"""A note on a Provision that is not law as it stands: applied by the build, stored and read back."""

from datetime import date
from pathlib import Path

import pytest
from conftest import ART_21, IPC_302, FakeEmbedder

from legallens.ask.database import turns
from legallens.core.models import Provision
from legallens.law.build_corpus import build, parse_all
from legallens.law.corpus import Corpus
from legallens.law.ingestion.criminal_codes import parse_criminal_code
from legallens.law.ingestion.everyday_acts import parse_everyday_act
from legallens.law.ingestion.notes import apply_notes, load_notes
from legallens.law.ingestion.sources import (
    CRIMINAL_PDFS,
    EVERYDAY_PDFS,
    load_criminal_codes,
    load_everyday_acts,
)

NOTE = "Sub-section (2) is not in force."
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
CONSTITUTION = [
    {"article": 0, "title": "PREAMBLE", "description": "WE, THE PEOPLE OF INDIA"},
    {"article": 21, "title": "Life", "description": "No person shall be deprived."},
]


def noted(act, number, note=NOTE):
    return {"act": act, "number": number, "note": note}


def test_a_note_is_put_on_its_provision_only():
    given = [ART_21, IPC_302]
    out = apply_notes(given, [noted(ART_21.act, ART_21.number)])
    assert [p.note for p in out] == [NOTE, None]
    assert out[0].text == ART_21.text
    assert given[0].note is None


def test_a_note_for_a_missing_provision_is_an_error():
    with pytest.raises(ValueError, match="Bharatiya Nyaya Sanhita 999"):
        apply_notes([ART_21], [noted("Bharatiya Nyaya Sanhita", "999")])


def test_two_notes_for_one_provision_are_an_error():
    one = noted(ART_21.act, ART_21.number)
    with pytest.raises(ValueError, match="Constitution of India 21"):
        apply_notes([ART_21], [one, one])


def test_a_note_is_stored_and_read_back(tmp_path):
    corpus = Corpus(tmp_path, FakeEmbedder())
    corpus.add([ART_21.model_copy(update={"note": NOTE}), IPC_302])
    assert corpus.get(ART_21.act, ART_21.number).note == NOTE
    assert corpus.get(IPC_302.act, IPC_302.number).note is None
    assert corpus.get(ART_21.act, ART_21.number).text == ART_21.text


def test_a_note_is_not_embedded(tmp_path):
    seen = []

    class Recording(FakeEmbedder):
        def embed(self, texts, *, is_query):
            seen.extend(texts)
            return super().embed(texts, is_query=is_query)

    Corpus(tmp_path, Recording()).add([ART_21.model_copy(update={"note": NOTE})])
    assert seen == [ART_21.text]


def test_a_provision_stored_before_notes_has_none(tmp_path):
    corpus = Corpus(tmp_path, FakeEmbedder())
    meta = {
        **ART_21.model_dump(include={"act", "chapter", "number", "status", "text"}),
        "superseded_by": "",
        "supersedes": "",
        "piece": 0,
    }
    corpus._col.upsert(
        ids=[f"{ART_21.act}|{ART_21.number}|0"],
        embeddings=FakeEmbedder().embed([ART_21.text], is_query=False),
        documents=[ART_21.text],
        metadatas=[meta],
    )
    assert corpus.get(ART_21.act, ART_21.number).note is None


def test_an_answer_saved_before_notes_still_opens():
    citation = ART_21.model_dump(exclude={"note"})
    response = {
        "answer": "Liberty.",
        "answer_language": "en",
        "trust_label": "corpus",
        "citations": [citation],
        "fallback_sources": [],
    }
    [turn] = turns(
        [
            ("user", {"turn": "t", "text": "Q"}),
            ("assistant", {"turn": "t", "response": response}),
        ]
    )
    assert turn.response.citations[0].note is None


def test_the_build_applies_the_notes_and_stores_them(tmp_path):
    notes = [noted("Constitution of India", "21")]
    assert [p.note for p in parse_all(CONSTITUTION, [], notes=notes)][-1] == NOTE
    corpus = Corpus(tmp_path, FakeEmbedder())
    build(corpus, CONSTITUTION, patches=[], notes=notes)
    assert corpus.get("Constitution of India", "21").note == NOTE


@pytest.mark.skipif(
    not all(
        (RAW_DIR / "criminal" / p.filename).exists() for p in CRIMINAL_PDFS.values()
    ),
    reason="the source PDFs are not in backend/data/raw",
)
def test_the_recorded_note_is_on_bns_106():
    records = load_criminal_codes(RAW_DIR)[0]["bns"]
    [note] = [
        n
        for n in load_notes()
        if (n["act"], n["number"]) == ("Bharatiya Nyaya Sanhita", "106")
    ]
    provisions: list[Provision] = apply_notes(
        parse_criminal_code("bns", records), [note]
    )
    [section] = [p for p in provisions if p.note]
    assert (section.act, section.number) == ("Bharatiya Nyaya Sanhita", "106")
    assert "escapes without reporting" in " ".join(section.text.split())
    assert section.note == note["note"]


@pytest.fixture(scope="module")
def noted_everyday_provisions() -> dict[tuple[str, str], Provision]:
    provisions = [
        p
        for key, records in load_everyday_acts(RAW_DIR).items()
        for p in parse_everyday_act(key, records)
    ]
    acts = {p.act for p in provisions}
    notes = [n for n in load_notes() if n["act"] in acts]
    return {(p.act, p.number): p for p in apply_notes(provisions, notes)}


@pytest.mark.skipif(
    not all(
        (RAW_DIR / "everyday" / p.filename).exists() for p in EVERYDAY_PDFS.values()
    ),
    reason="the source PDFs are not in backend/data/raw",
)
@pytest.mark.parametrize(
    "act, number, enacted, note",
    [
        (
            "Code on Wages",
            "42",
            "(10) The Central Advisory Board referred to in sub-section (1) and the State",
            (
                "In sub-sections (10) and (11), the words on State Advisory Boards "
                "are not in force: no start date was found for them. The rest of "
                "this section is in force."
            ),
        ),
        (
            "Code on Wages",
            "67",
            "(s) the manner of regulating the procedure by the Central Advisory Board and",
            (
                "In sub-section (2), clauses (s) and (t) are in force for the "
                "Central Advisory Board only: no start date was found for their "
                "words on State Advisory Boards. The rest of this section is in "
                "force."
            ),
        ),
        (
            "Consumer Protection Act",
            "1",
            "except the State of Jammu and Kashmir",
            (
                "This Act also applies in the Union territories of Jammu and "
                "Kashmir and Ladakh, by a central order of 30 October 2019 (S.O. "
                "3912(E)). The exception in sub-section (2) no longer has effect."
            ),
        ),
        (
            "Consumer Protection Act",
            "34",
            "does not exceed one crore rupees",
            (
                "The limit in sub-section (1) is now fifty lakh rupees, not one "
                "crore, under rules of 30 December 2021 (G.S.R. 912(E))."
            ),
        ),
        (
            "Consumer Protection Act",
            "47",
            "exceeds rupees one crore, but does not exceed rupees ten crore",
            (
                "The limits in sub-section (1)(a)(i) are now above fifty lakh "
                "rupees and up to two crore, under rules of 30 December 2021 "
                "(G.S.R. 912(E)). The limit for unfair contracts in (1)(a)(ii) is "
                "unchanged."
            ),
        ),
        (
            "Consumer Protection Act",
            "58",
            "exceeds rupees ten crore",
            (
                "The limit in sub-section (1)(a)(i) is now above two crore rupees, "
                "not ten crore, under rules of 30 December 2021 (G.S.R. 912(E)). "
                "The limit for unfair contracts in (1)(a)(ii) is unchanged."
            ),
        ),
        (
            "Code on Social Security",
            "16",
            "shall be ten per cent. of the wages",
            (
                "The rate in sub-section (1)(a) is now twelve per cent. of wages, "
                "not ten, for most establishments, by a notification of 1 July 2026"
                " (S.O. 3582(E)) in force from 21 November 2025. The exceptions are"
                " the jute, beedi, brick and coir (other than spinning) industries,"
                " guar gum factories, and establishments with an approved "
                "insolvency resolution or repayment plan."
            ),
        ),
    ],
)
def test_a_note_says_how_the_law_differs_from_the_words_of_the_act(
    noted_everyday_provisions, act, number, enacted, note
):
    section = noted_everyday_provisions[act, number]
    assert enacted in " ".join(section.text.split())
    assert section.note == note


def test_every_recorded_note_says_when_and_against_what_it_was_checked():
    for note in load_notes():
        assert set(note) == {"act", "number", "note", "checked", "source"}
        assert all(note.values())
        date.fromisoformat(note["checked"])
