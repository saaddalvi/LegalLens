from pathlib import Path

import pytest

from legallens.law.build_corpus import BACKEND_DIR, parse_all, read_sources
from legallens.law.ingestion import apply_mappings, build_report, parse_criminal_code
from legallens.law.ingestion.report import EXPECTED_COUNTS
from legallens.law.ingestion.sources import (
    CRIMINAL_PDFS,
    EVERYDAY_PDFS,
    load_criminal_codes,
    read_pinned_pdf_pages,
)

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
HAVE_PDFS = all(
    (RAW_DIR / "criminal" / p.filename).exists() for p in CRIMINAL_PDFS.values()
)
# read_sources would download a missing dataset
HAVE_SOURCES = (
    HAVE_PDFS
    and (RAW_DIR / "constitution_of_india.json").exists()
    and all(
        (RAW_DIR / "everyday" / p.filename).exists() for p in EVERYDAY_PDFS.values()
    )
)


def test_a_pdf_that_does_not_match_its_pinned_hash_is_refused(tmp_path):
    (tmp_path / "criminal").mkdir()
    (tmp_path / "criminal" / "bns_gaz.pdf").write_bytes(b"not the Gazette")
    with pytest.raises(RuntimeError, match="sha256"):
        read_pinned_pdf_pages(tmp_path, "bns")


def test_a_missing_pdf_says_which_file_to_put_where(tmp_path):
    with pytest.raises(FileNotFoundError, match="bns_gaz.pdf"):
        read_pinned_pdf_pages(tmp_path, "bns")


def test_every_source_is_pinned_by_sha256():
    assert set(CRIMINAL_PDFS) == {
        "bns",
        "bnss",
        "bsa",
        "crpc",
        "iea",
        "ipc",
        "ipc_ic_2012",
        "ipc_unknown_2016",
        "ncrb_bns",
        "ncrb_bnss",
        "ncrb_bsa",
    }
    for pdf in CRIMINAL_PDFS.values():
        assert len(pdf.sha256) == 64 and int(pdf.sha256, 16) >= 0


@pytest.mark.skipif(
    not HAVE_PDFS, reason="official PDFs are not in backend/data/raw/criminal"
)
def test_real_pdfs_ingest_to_the_published_section_counts_with_clean_mappings():
    records, mappings = load_criminal_codes(RAW_DIR)
    assert {k: len(v) for k, v in records.items()} == {
        "bns": 358,
        "bnss": 531,
        "bsa": 170,
        "crpc": 535,
        "iea": 185,
        "ipc": 575,
    }
    provisions = [p for k, rs in records.items() for p in parse_criminal_code(k, rs)]
    linked = {(p.act, p.number): p for p in apply_mappings(provisions, mappings)}
    assert linked["Code of Criminal Procedure", "154"].superseded_by == (
        "Bharatiya Nagarik Suraksha Sanhita 173"
    )
    assert linked["Bharatiya Nagarik Suraksha Sanhita", "35"].supersedes == (
        "Code of Criminal Procedure 41; Code of Criminal Procedure 41A"
    )
    iea = "Indian Evidence Act"
    assert linked[iea, "3"].superseded_by == "Bharatiya Sakshya Adhiniyam 2"
    assert linked[iea, "65B"].superseded_by == "Bharatiya Sakshya Adhiniyam 63"
    assert linked[iea, "22A"].superseded_by is None  # deleted, with no counterpart
    assert linked["Bharatiya Sakshya Adhiniyam", "22"].supersedes == (
        "Indian Evidence Act 24; Indian Evidence Act 28; Indian Evidence Act 29"
    )
    assert linked["Bharatiya Sakshya Adhiniyam", "61"].supersedes is None  # new section
    ipc = "Indian Penal Code"
    bns = "Bharatiya Nyaya Sanhita"
    assert linked[ipc, "302"].superseded_by == f"{bns} 103"
    assert linked[bns, "103"].supersedes == f"{ipc} 302"
    assert linked[ipc, "304A"].superseded_by == f"{bns} 106"
    assert (
        linked[ipc, "124A"].superseded_by is None
    )  # sedition: deleted, not carried over
    assert linked[bns, "111"].supersedes is None  # organised crime: a new section
    assert linked[ipc, "333"].text.startswith(
        "Whoever voluntarily causes grievous hurt"
    )
    assert (
        "Mithu" not in linked[ipc, "303"].text
    )  # Kanoon's case-law note is not statute text
    assert build_report(provisions).warnings == []


@pytest.mark.skipif(not HAVE_SOURCES, reason="the sources are not in backend/data/raw")
def test_the_whole_corpus_has_nothing_the_build_would_refuse():
    # build() reports only after embedding, which is paid and slow
    sources = read_sources(
        RAW_DIR, BACKEND_DIR / "sources" / "constitution_patches.json"
    )
    report = build_report(parse_all(**sources), required=list(EXPECTED_COUNTS))
    assert report.warnings == []
