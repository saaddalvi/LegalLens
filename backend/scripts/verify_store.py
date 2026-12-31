"""Check that a built store holds what the sources parse to now.

    python scripts/verify_store.py [--store PATH]

Prints a line for each Provision that differs and exits 1 if any does, or 2 if the store or
the sources cannot be read. It reads a copy of the store and embeds nothing.
"""

import argparse
import logging
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from chromadb.errors import ChromaError
from corpus_diff import changes

from legallens.core.models import Provision
from legallens.law.build_corpus import BACKEND_DIR, parse_all, read_sources
from legallens.law.corpus import Corpus


def read_store(path: Path) -> list[Provision]:
    """Every Provision in the store, read from a copy: opening a store can write to it, and
    makes one where there is none."""
    if not (path / "chroma.sqlite3").exists():
        raise FileNotFoundError(f"No Chroma store at {path}")
    with TemporaryDirectory() as tmp:
        copy = shutil.copytree(path, Path(tmp) / "store")
        corpus = Corpus(copy, embedder=None)  # reading embeds nothing
        stored = [p for act in corpus.act_counts() for p in corpus.list_act(act)]
    if not stored:
        raise ValueError(f"The store at {path} has no Provisions")
    return stored


def differences(stored: list[Provision], parsed: list[Provision]) -> list[str]:
    return changes(
        stored, parsed, removed="only in the store", added="only in the sources"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--store",
        type=Path,
        default=Path(os.environ.get("CHROMA_PATH", BACKEND_DIR / "data" / "chroma")),
    )
    args = ap.parse_args(argv)

    # pypdf warns about fonts on every page it reads, which would bury the differences.
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    try:
        stored = read_store(args.store)
        sources = read_sources(
            BACKEND_DIR / "data" / "raw",
            BACKEND_DIR / "sources" / "constitution_patches.json",
        )
        parsed = parse_all(**sources)
    # a missing or unreadable file, a wrong hash, a patch that no longer fits
    except (OSError, RuntimeError, ValueError, ChromaError) as e:
        print(e, file=sys.stderr)
        return 2
    lines = differences(stored, parsed)
    print("\n".join([*lines, f"{len(lines)} differences"]))
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
