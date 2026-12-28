import importlib.util
from pathlib import Path

import pytest

from legallens.core.models import Provision

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "corpus_diff.py"
spec = importlib.util.spec_from_file_location("corpus_diff", SCRIPT)
corpus_diff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(corpus_diff)
changes = corpus_diff.changes


def p(number, **fields):
    base = {"act": "Act", "chapter": "Chapter I", "status": "in_force", "text": "a"}
    return Provision(number=number, **{**base, **fields})


def test_changes_names_each_provision_and_what_differs():
    before = [p("1", text="a"), p("2", chapter="Chapter I"), p("3")]
    after = [p("1", text="b"), p("2", chapter="Chapter II"), p("4")]
    assert changes(before, after) == [
        "Act 1: text",
        "Act 2: chapter",
        "Act 3: removed",
        "Act 4: added",
    ]


def test_changes_compares_every_field_of_a_provision():
    fields = [f for f in Provision.model_fields if f not in ("act", "number")]
    before = p("1")
    after = before.model_copy(update={f: "changed" for f in fields})
    assert changes([before], [after]) == [f"Act 1: {', '.join(fields)}"]


def test_changes_refuses_two_provisions_with_one_number():
    with pytest.raises(ValueError, match="Act 1"):
        changes([p("1"), p("1", text="b")], [p("1")])
