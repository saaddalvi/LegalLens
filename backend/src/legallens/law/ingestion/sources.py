"""Fetching the pinned open dataset the Constitution is built from."""

import hashlib
import json
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .criminal_codes import CRIMINAL_ACTS
from .everyday_acts import EVERYDAY_ACTS, FAMILY_ACTS
from .india_code import india_code_sections
from .mapping_tables import (
    parse_bns_table,
    parse_bsa_table,
    parse_corresponding_table,
)
from .pdf_text import (
    contract_act_sections,
    crpc_sections,
    gazette_pages,
    gazette_sections,
    iea_sections,
    kanoon_ipc_sections,
    model_tenancy_sections,
    pdf_pages,
    tpa_lease_sections,
)
from .record_patches import apply_record_patches

# civictech-India/constitution-of-india, pinned so the Corpus builds reproducibly.
DATASET_URL = (
    "https://raw.githubusercontent.com/civictech-India/constitution-of-india/"
    "48871da69fd03cf2f85aa845f0f99da815adf17b/constitution_of_india.json"
)
DATASET_SHA256 = "4ac17b53c465760709bf3a9467647ba8c32150d0c6269099f23e0893280e8b06"


def fetch_constitution(dest: Path) -> list[dict]:
    """Download the dataset to `dest` if absent, check its hash, and return the records."""
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(DATASET_URL, timeout=60) as resp:
            data = resp.read()
        _check_hash(data, DATASET_URL)
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(dest)  # never leave a truncated file at the final path
    data = dest.read_bytes()
    _check_hash(data, str(dest))
    return json.loads(data.decode("utf-8"))


def _check_hash(data: bytes, where: str) -> None:
    digest = hashlib.sha256(data).hexdigest()
    if digest != DATASET_SHA256:
        raise RuntimeError(f"{where} has sha256 {digest}, expected {DATASET_SHA256}")


def load_patches(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["patches"]


@dataclass(frozen=True)
class PinnedPdf:
    filename: str  # under `<raw dir>/criminal/`
    sha256: str
    description: str


# Official texts and mapping tables the criminal-law Acts are built from. None can be fetched
# automatically (India Code returns 504s and the Gazette needs a manual download), so they sit
# gitignored in backend/data/raw/criminal/ and are pinned by hash.
CRIMINAL_PDFS: dict[str, PinnedPdf] = {
    "bns": PinnedPdf(
        "bns_gaz.pdf",
        "67c92f7869420685e6cdc29b1bdde19fff91312b10241b3ed3e1163c5399600b",
        "Bharatiya Nyaya Sanhita, 2023: Gazette of India Extraordinary 250883",
    ),
    "bnss": PinnedPdf(
        "bnss_gaz.pdf",
        "5e60e2afe30d0fe7eca4f8126301146b76c86a444e690581f81eb564843517fe",
        "Bharatiya Nagarik Suraksha Sanhita, 2023: Gazette of India Extraordinary 250884",
    ),
    "bsa": PinnedPdf(
        "bsa_gaz.pdf",
        "31ee68ea57b5303bf6697b5d8cb2004b9eb9180d7e9cbcbbdbf5bccab7cda5c1",
        "Bharatiya Sakshya Adhiniyam, 2023: Gazette of India Extraordinary 250882",
    ),
    "crpc": PinnedPdf(
        "crpc_ic.pdf",
        "5bb6514251a9ec6375b2c894cef5280dab0d1c3cca1e0f4a1e57f29b54033d72",
        "Code of Criminal Procedure, 1973: India Code handle 15272",
    ),
    "iea": PinnedPdf(
        "iea_1872.pdf",
        "62b33659545e001223a99364447e9314d5372f1791db5cccadd87a08c267eb91",
        "Indian Evidence Act, 1872: India Code consolidated text, last updated 13-3-2020",
    ),
    "ipc": PinnedPdf(
        "ipc_ik.pdf",
        "64b4e5bacc7a0c9f49f2858b160088e927e2e51f8baf001afe26c225832669a3",
        "Indian Penal Code, 1860: Indian Kanoon print of the text as of 7 February 2022 (unofficial)",
    ),
    "ipc_ic_2012": PinnedPdf(
        "ipc_ic_2012.pdf",
        "ef8945c5d1b02904da67959e245b87bd5751ed5563d03ab0079758909f145309",
        "Indian Penal Code, 1860: India Code text from before 2013, kept to check the Kanoon text",
    ),
    "ipc_unknown_2016": PinnedPdf(
        "ipc_unknown_2016.pdf",
        "de4e710af30ef968474a17e2e7d3d147daf2175e15c98137983eb101a46ec80e",
        "Indian Penal Code, 1860: unattributed text from about 2016, kept to check the Kanoon text",
    ),
    "ncrb_bns": PinnedPdf(
        "ncrb_bns.pdf",
        "a83f12a93e32c9e0b39a85f75850a448dc4682b1b44b2d6bd680165bb9931549",
        "NCRB Sankalan: BNS with its corresponding-section table against the IPC",
    ),
    "ncrb_bnss": PinnedPdf(
        "ncrb_bnss.pdf",
        "b943f18662141aaae93a17f94a4387534934b5f4809bf9672ed47e10600bdec5",
        "NCRB Sankalan: BNSS with its corresponding-section table against the CrPC",
    ),
    "ncrb_bsa": PinnedPdf(
        "bsa_ncrb.pdf",
        "cd6f6e04eea925672f5590347cfa832c01ab0f36b26eb45800fcd30828e89334",
        "NCRB Sankalan: BSA with its corresponding-section table against the Evidence Act",
    ),
}


PageReader = Callable[[Path], list[str]]  # a PDF's text, page by page


def read_pinned_pdf_pages(
    raw_dir: Path, key: str, reader: PageReader = pdf_pages
) -> list[str]:
    """The text of a pinned criminal-law source PDF, page by page, after checking its hash."""
    return _read_pinned(raw_dir / "criminal", CRIMINAL_PDFS[key], reader)


def _read_pinned(folder: Path, pdf: PinnedPdf, reader: PageReader) -> list[str]:
    path = folder / pdf.filename
    if not path.exists():
        raise FileNotFoundError(
            f"{pdf.filename} ({pdf.description}) is missing: put it at {path}"
        )
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != pdf.sha256:
        raise RuntimeError(f"{path} has sha256 {digest}, expected {pdf.sha256}")
    return reader(path)


# Texts of the consumer, tenancy, labour and family Acts, in backend/data/raw/everyday/, pinned by hash.
# The CPA and the four Labour Codes are the Gazette of India Extraordinary prints as enacted.
# India Code serves 504s, so the Transfer of Property Act is an unofficial print instead.
EVERYDAY_PDFS: dict[str, PinnedPdf] = {
    "contract": PinnedPdf(
        "contract_act_ld.pdf",
        "e04d6ab4616b0e083957d78b0ce70a5354d3171738a57e1db6dd60285b577373",
        "Indian Contract Act, 1872 (No. 9 of 1872): the Legislative Department's bare-act text with "
        "its amendment footnotes, as mirrored by Drishti Judiciary (not served by India Code, which 504s)",
    ),
    "cpa": PinnedPdf(
        "cpa_prs.pdf",
        "0ae7f82ab5b77d50087cd4cd2dd2dbc12755c0bdb31371fdefd042b020d50756",
        "Consumer Protection Act, 2019 (No. 35 of 2019): Gazette print, via PRS India",
    ),
    "wages": PinnedPdf(
        "wages_gaz.pdf",
        "0819c6b8942ce380ecd9c2bc31daf6c0d441034cde020fb499c57dfcbab451bd",
        "Code on Wages, 2019 (No. 29 of 2019): egazette.gov.in 210356",
    ),
    "ir": PinnedPdf(
        "ir_prs.pdf",
        "43cadbd9ed08dd00dfba43571253eaf63d655f9fc411df5b9a1059de8d40ce09",
        "Industrial Relations Code, 2020 (No. 35 of 2020): Gazette print CG-DL-E-29092020-222118, via PRS India",
    ),
    "ss": PinnedPdf(
        "ss_prs.pdf",
        "975235e57b8b8c3f4a09f6c9f0dbb2bfc663c15faf3715108ea33113ef565be7",
        "Code on Social Security, 2020 (No. 36 of 2020): Gazette print CG-DL-E-29092020-222111, via PRS India",
    ),
    "osh": PinnedPdf(
        "osh_prs.pdf",
        "9ce8f68b88f725fbce4fadfb45d9ddc3ed7a5f59d92a2ebd3d5bd7ebb1c83891",
        "Occupational Safety, Health and Working Conditions Code, 2020 (No. 37 of 2020): Gazette print CG-DL-E-29092020-222112, via PRS India",
    ),
    "tpa": PinnedPdf(
        "tpa_ila.pdf",
        "56a363929cefe94696f890eb3240bcfb4aa64527e30ecfed7a8d3a1dfede1646",
        "Transfer of Property Act, 1882: International Insolvency Institute print (unofficial); only Chapter V is used",
    ),
    "mta": PinnedPdf(
        "mta_livelaw.pdf",
        "d408b32be6e0167abb259330cbc3cb55addda48e953a69188398a0eb5fda98a9",
        "Model Tenancy Act, 2021: the Ministry of Housing and Urban Affairs text as printed by LiveLaw (unofficial copy)",
    ),
    "ss_ic": PinnedPdf(
        "ss_ic.pdf",
        "53ad67f75fbc874fd837274e9e887fac7a21cc55c7454398b2cdb96046fd7967",
        "Code on Social Security, 2020: India Code text as on 21 November 2025, kept to check the Gazette print",
    ),
    "hma": PinnedPdf(
        "hma_ic.pdf",
        "f219e8e6c6e6cf4b2f73b3b7dcbfabcddc3ccd2cc11d98cdf6b2757cb74d9e9e",
        "Hindu Marriage Act, 1955 (25 of 1955): India Code text as on 15 April 2026",
    ),
    "sma": PinnedPdf(
        "sma_2019.pdf",
        "a4f09d373db411bd2611a71c1e069c4a01b64102f0ed38ac2ba1e5b721a1d815",
        "Special Marriage Act, 1954 (43 of 1954): India Code text of 2019, before Act 6 of 2019; act_patches.json brings it to the text of 2026",
    ),
    "sma_ic": PinnedPdf(
        "sma_ic.pdf",
        "2c8b872a83e150d8bf56a830d0a8bb3529c6d7e07e69945dd3921566b19108c5",
        "Special Marriage Act, 1954: India Code text as on 15 April 2026, kept to check the older print: its text layer has spaces inside words",
    ),
    "dv": PinnedPdf(
        "dv_ic.pdf",
        "4a68d6fc010dd293e5cf3f53821bf4abbd835dfd437235b139321aee6e7325ea",
        "Protection of Women from Domestic Violence Act, 2005 (43 of 2005): India Code text as on 27 September 2026",
    ),
    "dpa": PinnedPdf(
        "dpa_ic.pdf",
        "034a4d078ba34e0f4bf5039b46a836a8277ee2260a8a02b5f6d7d0b57e5f999f",
        "Dowry Prohibition Act, 1961 (28 of 1961): India Code text as on 30 July 2026",
    ),
    "sca": PinnedPdf(
        "sca_ic.pdf",
        "dc0417c33294052f5faf08510607c9d65d19ebb4c4379874680b5319f8a383d2",
        "Maintenance and Welfare of Parents and Senior Citizens Act, 2007 (56 of 2007): India Code text as on 13 April 2026",
    ),
    "shariat": PinnedPdf(
        "shariat_ic.pdf",
        "fd438241bebe4b36c77e336656b1e560450e21daf44bf32173d8d4cbfe1f8f4d",
        "Muslim Personal Law (Shariat) Application Act, 1937 (26 of 1937): India Code text, undated (file made in February 2020)",
    ),
    "dmma": PinnedPdf(
        "dmma_ic.pdf",
        "c74b2f54a8bf0544d0396a5f72b2c22d7f6497982609dcb7d507498619ef1d6a",
        "Dissolution of Muslim Marriages Act, 1939 (8 of 1939): India Code text, undated (file made in November 2019)",
    ),
    "mw86": PinnedPdf(
        "mw86_ic.pdf",
        "bab9d2150f24cc260094f5aa531f8881eb8f01cff07f2b6c3471db64bf36c7a5",
        "Muslim Women (Protection of Rights on Divorce) Act, 1986 (25 of 1986): India Code text as on 1 July 2026",
    ),
    "mw19": PinnedPdf(
        "mw19_ic.pdf",
        "47cc04f72de7ac74c22c83c9902858fd6d79340ceeb3ddac85b277e689c25aab",
        "Muslim Women (Protection of Rights on Marriage) Act, 2019 (20 of 2019): India Code text as on 1 July 2026",
    ),
}


def read_everyday_pdf_pages(
    raw_dir: Path, key: str, reader: PageReader = pdf_pages
) -> list[str]:
    return _read_pinned(raw_dir / "everyday", EVERYDAY_PDFS[key], reader)


# Corrections to any Act's text, by `CRIMINAL_ACTS` and `EVERYDAY_ACTS` key.
ACT_PATCHES = Path(__file__).resolve().parents[4] / "sources" / "act_patches.json"


def _load_act_patches(path: Path) -> dict[str, dict]:
    patches = json.loads(path.read_text(encoding="utf-8"))
    unknown = sorted(set(patches) - set(CRIMINAL_ACTS) - set(EVERYDAY_ACTS))
    if unknown:
        raise ValueError(f"{path.name} names unknown Acts: {unknown}")
    return patches


def _apply_act_patches(
    records: dict[str, list[dict]], patches: dict[str, dict]
) -> dict[str, list[dict]]:
    return {
        key: apply_record_patches(recs, patches.get(key, {}), key)
        for key, recs in records.items()
    }


def load_everyday_acts(
    raw_dir: Path, act_patches: Path = ACT_PATCHES
) -> dict[str, list[dict]]:
    """Section records for the Contract Act and the consumer, tenancy, labour and family Acts,
    by `EVERYDAY_ACTS` key.

    The fixes in `act_patches` are applied to what the adapters read.
    """
    patches = _load_act_patches(act_patches)
    gazette = ("cpa", "wages", "ir", "ss", "osh")
    records = {
        key: gazette_sections(read_everyday_pdf_pages(raw_dir, key, gazette_pages))
        for key in gazette
    }
    records["contract"] = contract_act_sections(
        read_everyday_pdf_pages(raw_dir, "contract")
    )
    records["tpa"] = tpa_lease_sections(read_everyday_pdf_pages(raw_dir, "tpa"))
    records["mta"] = model_tenancy_sections(read_everyday_pdf_pages(raw_dir, "mta"))
    records |= _family_records(raw_dir)
    assert set(records) == set(EVERYDAY_ACTS)
    return _apply_act_patches(records, patches)


def _family_records(raw_dir: Path) -> dict[str, list[dict]]:
    return {
        key: india_code_sections(read_everyday_pdf_pages(raw_dir, key))
        for key in FAMILY_ACTS
    }


def load_family_acts(
    raw_dir: Path, act_patches: Path = ACT_PATCHES
) -> dict[str, list[dict]]:
    """The part of `load_everyday_acts` that is the family Acts, by `FAMILY_ACTS` key."""
    return _apply_act_patches(_family_records(raw_dir), _load_act_patches(act_patches))


# Fixes to the Indian Kanoon IPC text; a change to the law's words is checked against the other copies.
IPC_PATCHES = Path(__file__).resolve().parents[4] / "sources" / "ipc_patches.json"


def load_criminal_codes(
    raw_dir: Path, ipc_patches: Path = IPC_PATCHES, act_patches: Path = ACT_PATCHES
) -> tuple[dict[str, list[dict]], list[dict]]:
    """Section records for all six Acts, and the BNSS-CrPC, BSA-IEA and BNS-IPC mappings.

    The IPC comes from the Indian Kanoon print, the only copy that is both complete and current,
    with the fixes in `ipc_patches`. No copy of it is official and current. The fixes in
    `act_patches` are applied after each Act's adapter and the IPC's own.
    """
    patches = _load_act_patches(act_patches)
    records = {
        **{
            key: gazette_sections(read_pinned_pdf_pages(raw_dir, key, gazette_pages))
            for key in ("bns", "bnss", "bsa")
        },
        "crpc": crpc_sections(read_pinned_pdf_pages(raw_dir, "crpc")),
        "iea": iea_sections(read_pinned_pdf_pages(raw_dir, "iea")),
        "ipc": apply_record_patches(
            kanoon_ipc_sections(read_pinned_pdf_pages(raw_dir, "ipc")),
            json.loads(ipc_patches.read_text(encoding="utf-8")),
            "ipc",
        ),
    }
    table = parse_corresponding_table(
        read_pinned_pdf_pages(raw_dir, "ncrb_bnss"),
        new_act=CRIMINAL_ACTS["bnss"].name,
        old_act=CRIMINAL_ACTS["crpc"].name,
        old_title="Code of Criminal Procedure, 1973",
    )
    bsa_table = parse_bsa_table(
        read_pinned_pdf_pages(raw_dir, "ncrb_bsa"),
        new_act=CRIMINAL_ACTS["bsa"].name,
        old_act=CRIMINAL_ACTS["iea"].name,
    )
    bns_table = parse_bns_table(
        read_pinned_pdf_pages(raw_dir, "ncrb_bns"),
        new_act=CRIMINAL_ACTS["bns"].name,
        old_act=CRIMINAL_ACTS["ipc"].name,
    )
    mappings = table.mappings + bsa_table.mappings + bns_table.mappings
    return _apply_act_patches(records, patches), mappings
