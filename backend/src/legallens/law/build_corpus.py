"""Build the Corpus from source texts: `python -m legallens.build_corpus`.

Downloads the pinned Constitution dataset (checking its hash), applies the recorded patches,
reads the pinned criminal-law PDFs from `<raw-dir>/criminal/` (all six Acts and the three
old-to-new mappings) and the Contract Act, consumer, tenancy and labour PDFs from
`<raw-dir>/everyday/`, reports Chunk counts per Act, and writes a fresh vector store. Exits
non-zero, before embedding anything, if any count or Chunk looks wrong, so a bad parse is not
silently shipped.

The Chunks are embedded with Voyage, so VOYAGE_API_KEY must be set. Without a payment method
on the Voyage account (10,000 tokens a minute) the build takes about 80 minutes.
"""

import argparse
import os
import shutil
import sys
from pathlib import Path

from ..core.embeddings import VoyageEmbedder
from ..core.models import Provision
from .corpus import Corpus
from .ingestion import (
    Report,
    apply_mappings,
    build_report,
    parse_constitution,
    parse_criminal_code,
    parse_everyday_act,
)
from .ingestion.constitution import ACT as CONSTITUTION
from .ingestion.criminal_codes import CRIMINAL_ACTS
from .ingestion.everyday_acts import EVERYDAY_ACTS
from .ingestion.notes import apply_notes, load_notes
from .ingestion.sources import (
    fetch_constitution,
    load_criminal_codes,
    load_everyday_acts,
    load_patches,
)

BACKEND_DIR = Path(__file__).resolve().parents[3]


def read_sources(raw_dir: Path, patches: Path) -> dict:
    """The keyword arguments for `parse_all`. Fetches the Constitution dataset if it is missing;
    raises FileNotFoundError if a PDF is."""
    records = fetch_constitution(raw_dir / "constitution_of_india.json")
    criminal_codes, mappings = load_criminal_codes(raw_dir)
    return {
        "constitution_records": records,
        "patches": load_patches(patches),
        "criminal_codes": criminal_codes,
        "mappings": mappings,
        "everyday_acts": load_everyday_acts(raw_dir),
        "notes": load_notes(),
    }


def parse_all(
    constitution_records: list[dict],
    patches: list[dict],
    criminal_codes: dict[str, list[dict]] | None = None,
    mappings: list[dict] | None = None,
    everyday_acts: dict[str, list[dict]] | None = None,
    notes: list[dict] | None = None,
) -> list[Provision]:
    """`criminal_codes` maps an Act key (ipc, crpc, iea, bns, bnss, bsa) to section records;
    `everyday_acts` does the same for the Contract Act and the consumer, tenancy and labour Acts
    (contract, cpa, tpa, mta, wages, ir, ss, osh)."""
    provisions = parse_constitution(constitution_records, patches)
    for key, records in (criminal_codes or {}).items():
        provisions += parse_criminal_code(key, records)
    for key, records in (everyday_acts or {}).items():
        provisions += parse_everyday_act(key, records)
    return apply_notes(apply_mappings(provisions, mappings or []), notes or [])


def build(
    corpus: Corpus,
    constitution_records: list[dict],
    patches: list[dict],
    criminal_codes: dict[str, list[dict]] | None = None,
    mappings: list[dict] | None = None,
    required_acts: list[str] | None = None,
    everyday_acts: dict[str, list[dict]] | None = None,
    notes: list[dict] | None = None,
) -> Report:
    """Parse the sources (see `parse_all`), store them and report on what was stored.
    `main` reports first instead, and stores nothing if there is a warning."""
    provisions = parse_all(
        constitution_records,
        patches,
        criminal_codes,
        mappings,
        everyday_acts,
        notes=notes,
    )
    corpus.add(provisions)
    return build_report(provisions, required=required_acts or [])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out",
        type=Path,
        default=Path(os.environ.get("CHROMA_PATH", BACKEND_DIR / "data" / "chroma")),
    )
    ap.add_argument("--raw-dir", type=Path, default=BACKEND_DIR / "data" / "raw")
    ap.add_argument(
        "--patches",
        type=Path,
        default=BACKEND_DIR / "sources" / "constitution_patches.json",
    )
    args = ap.parse_args()

    if not os.environ.get("VOYAGE_API_KEY", "").strip():
        print(
            "Set VOYAGE_API_KEY: the Corpus is embedded with Voyage.", file=sys.stderr
        )
        return 2

    out = args.out.resolve()
    if out.exists() and not (out / "chroma.sqlite3").exists():
        print(f"Refusing to replace {out}: it is not a Chroma store", file=sys.stderr)
        return 2

    try:
        sources = read_sources(args.raw_dir, args.patches)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 2
    # Report before embedding, which is paid and slow.
    provisions = parse_all(**sources)
    report = build_report(
        provisions,
        required=[
            CONSTITUTION,
            *(a.name for a in CRIMINAL_ACTS.values()),
            *(a.name for a in EVERYDAY_ACTS.values()),
        ],
    )
    for act, n in sorted(report.counts.items()):
        print(f"  {act}: {n} Chunks")
    for warning in report.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    if report.warnings:
        print(f"Nothing was embedded; {out} is left as it was", file=sys.stderr)
        return 1

    # Build beside the target and swap in only a finished store, so a build that fails part way
    # never destroys a good one.
    staging = out.with_name(out.name + ".building")
    shutil.rmtree(staging, ignore_errors=True)
    corpus = Corpus(staging, VoyageEmbedder())
    corpus.add(provisions)
    stored = corpus.count()
    del corpus
    shutil.rmtree(out, ignore_errors=True)
    staging.rename(out)
    print(f"Built Corpus at {out} ({stored} Chunks stored)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
