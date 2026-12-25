"""The Gazette's margin notes, told from the law by where and how small they are printed."""

from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from legallens.law.ingestion.pdf_text import gazette_pages, gazette_sections
from legallens.law.ingestion.sources import (
    CRIMINAL_PDFS,
    EVERYDAY_PDFS,
    load_everyday_acts,
    read_pinned_pdf_pages,
)

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
BODY, NOTE = 10, 8  # points
LEFT, TEXT, RIGHT = 58, 118, 487  # the left notes, the law, the right notes


def print_page(path: Path, lines: list[tuple[int, int, int, str]]) -> Path:
    """A one-page PDF of (type size, x, y, text), drawn in the order given."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Times-Roman"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    # The Gazette sets a 1-point font and scales it in the text matrix.
    drawn = "\n".join(
        f"BT /F1 1 Tf {size} 0 0 {size} {x} {y} Tm ({text}) Tj ET"
        for size, x, y, text in lines
    )
    stream = DecodedStreamObject()
    stream.set_data(drawn.encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(path)
    return path


def test_a_short_last_line_of_the_law_is_kept_when_margin_notes_follow_it(tmp_path):
    path = print_page(
        tmp_path / "page.pdf",
        [
            (BODY, TEXT, 700, "1. Whoever does so shall be liable to such punishment as is hereinbefore"),
            (BODY, TEXT, 688, "mentioned."),
            (NOTE, LEFT, 700, "Attempt to"),
            (NOTE, LEFT, 690, "murder."),
            (NOTE, RIGHT, 700, "30 of 2019."),
        ],
    )  # fmt: skip
    [section] = gazette_sections(gazette_pages(path))
    assert section["text"].split("\n") == [
        "Whoever does so shall be liable to such punishment as is hereinbefore",
        "mentioned.",
    ]


def test_notes_drawn_between_two_lines_of_the_law_are_left_out_however_few(tmp_path):
    path = print_page(
        tmp_path / "page.pdf",
        [
            (BODY, TEXT, 700, "1. The first line of the section, which carries on below"),
            (NOTE, RIGHT, 700, "Force."),
            (BODY, TEXT, 688, "to its end."),
        ],
    )  # fmt: skip
    [section] = gazette_sections(gazette_pages(path))
    assert " ".join(section["text"].split()) == (
        "The first line of the section, which carries on below to its end."
    )


def test_small_type_in_the_column_of_the_law_is_kept(tmp_path):
    path = print_page(
        tmp_path / "page.pdf",
        [(BODY, TEXT, 700, "1. A table follows."), (NOTE, TEXT, 688, "Three years.")],
    )
    assert gazette_sections(gazette_pages(path))[0]["text"].endswith("Three years.")


def _have(folder: str, pdfs) -> bool:
    return all((RAW_DIR / folder / p.filename).exists() for p in pdfs)


@pytest.mark.skipif(
    not _have("criminal", [CRIMINAL_PDFS[k] for k in ("bns", "bnss", "bsa")]),
    reason="official PDFs are not in backend/data/raw/criminal",
)
@pytest.mark.parametrize(
    "act, number, words",
    [
        ("bns", "101", "A has therefore abetted murder."),
        ("bns", "109", "to such punishment as is hereinbefore mentioned."),
        ("bns", "209", "and shall also be liable to fine."),
        ("bnss", "44", "is detained therein."),
        ("bsa", "168", "except in the cases hereinbefore excepted."),
    ],
)
def test_the_criminal_codes_keep_the_last_words_of_a_page(act, number, words):
    records = gazette_sections(read_pinned_pdf_pages(RAW_DIR, act, gazette_pages))
    [text] = [r["text"] for r in records if r["section"] == number]
    assert words in " ".join(text.split())


@pytest.mark.skipif(
    not _have("everyday", EVERYDAY_PDFS.values()),
    reason="PDFs are not in backend/data/raw/everyday",
)
def test_the_everyday_acts_keep_the_last_words_of_a_page():
    records = load_everyday_acts(RAW_DIR)
    for act, number, words in [
        ("cpa", "55", "to his disadvantage after his appointment."),
        ("wages", "38", "entitled to receive the balance, if any."),
        ("ir", "36", "be admitted in any Court."),
        ("ss", "20", "may be specified in the notification."),
        ("osh", "24", "as they may agree for such purpose."),
    ]:
        [text] = [r["text"] for r in records[act] if r["section"] == number]
        assert " ".join(text.split()).endswith(words), (act, number)
