"""LegalLens's own notes on Provisions (sources/provision_notes.json).

A note says that part of a Provision is not in force or has no effect yet, that a later Act, rule or
order changes its effect, or that a court has struck part of it down. Each names its Provision by
`act` and `number`, and records when and against what it was `checked` (`source`).
"""

import json
from pathlib import Path

from ...core.models import Provision

NOTES = Path(__file__).resolve().parents[4] / "sources" / "provision_notes.json"


def load_notes(path: Path = NOTES) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def apply_notes(provisions: list[Provision], notes: list[dict]) -> list[Provision]:
    """`provisions` with each note on its Provision. A note that fits none, or a second one
    for the same Provision, is an error."""
    by_key: dict[tuple[str, str], str] = {}
    for n in notes:
        key = (n["act"], n["number"])
        if key in by_key:
            raise ValueError(f"two notes for {n['act']} {n['number']}")
        by_key[key] = n["note"]
    missing = set(by_key) - {(p.act, p.number) for p in provisions}
    if missing:
        names = ", ".join(f"{act} {number}" for act, number in sorted(missing))
        raise ValueError(f"notes for Provisions that do not exist: {names}")
    return [
        p.model_copy(update={"note": by_key[p.act, p.number]})
        if (p.act, p.number) in by_key
        else p
        for p in provisions
    ]
