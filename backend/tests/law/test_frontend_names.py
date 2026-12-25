"""The frontend is deployed apart from the backend, so it keeps its own copy of the Acts and the
names people use for them. An Act missing from it would silently lose its links on screen."""

import json
from pathlib import Path

from legallens.law.refs import ACT_ALIASES

COPY = Path(__file__).parents[3] / "frontend/src/lib/act-names.json"


def test_the_frontends_acts_and_aliases_match_the_backends():
    copy = json.loads(COPY.read_text(encoding="utf-8"))
    assert copy == {act: list(aliases) for act, aliases in ACT_ALIASES.items()}
