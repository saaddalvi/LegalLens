"""The corrections in sources/act_patches.json, as they come out of the real sources."""

import json
import re
from functools import cache
from pathlib import Path

import pytest

from legallens.law.ingestion.sources import (
    CRIMINAL_PDFS,
    EVERYDAY_PDFS,
    load_criminal_codes,
    load_everyday_acts,
)

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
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
