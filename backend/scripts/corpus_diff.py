"""Show which Provisions a change to the parsers or sources touches.

    python scripts/corpus_diff.py save FILE     # before the change: write the parse to FILE
    python scripts/corpus_diff.py compare FILE  # after it: one line per changed Provision

Parses the sources `build_corpus` reads, from their default places, without embedding them.
"""

import argparse
import logging
import sys
from pathlib import Path

from pydantic import TypeAdapter

from legallens.core.models import Provision
from legallens.law.build_corpus import BACKEND_DIR, parse_all, read_sources

PROVISIONS = TypeAdapter(list[Provision])


def _by_number(provisions: list[Provision]) -> dict[tuple[str, str], Provision]:
    found: dict[tuple[str, str], Provision] = {}
    for p in provisions:
        if (p.act, p.number) in found:
            raise ValueError(f"Two Provisions are {p.act} {p.number}")
        found[p.act, p.number] = p
    return found


def changes(
    before: list[Provision],
    after: list[Provision],
    removed: str = "removed",
    added: str = "added",
) -> list[str]:
    """One line for each Provision that differs: the fields that do, or removed or added."""
    old, new = _by_number(before), _by_number(after)
    lines = []
    for (act, number), was in old.items():
        now = new.get((act, number))
        if now is None:
            lines.append(f"{act} {number}: {removed}")
            continue
        fields = [
            f for f in Provision.model_fields if getattr(was, f) != getattr(now, f)
        ]
        if fields:
            lines.append(f"{act} {number}: {', '.join(fields)}")
    lines += [
        f"{act} {number}: {added}" for act, number in new if (act, number) not in old
    ]
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["save", "compare"])
    ap.add_argument("file", type=Path)
    args = ap.parse_args()

    # pypdf warns about fonts on every page it reads, which would bury the changes.
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    try:
        sources = read_sources(
            BACKEND_DIR / "data" / "raw",
            BACKEND_DIR / "sources" / "constitution_patches.json",
        )
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 2
    provisions = parse_all(**sources)

    if args.command == "save":
        args.file.write_bytes(PROVISIONS.dump_json(provisions))
        print(f"Saved {len(provisions)} Provisions to {args.file}")
        return 0
    lines = changes(PROVISIONS.validate_json(args.file.read_bytes()), provisions)
    print("\n".join([*lines, f"{len(lines)} changes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
