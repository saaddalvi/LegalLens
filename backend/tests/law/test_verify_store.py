import importlib.util
import sys
from pathlib import Path

import chromadb
import pytest

from legallens.core.models import Provision
from legallens.law.corpus import Corpus

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.append(str(SCRIPTS))  # the script imports its neighbour, corpus_diff
spec = importlib.util.spec_from_file_location(
    "verify_store", SCRIPTS / "verify_store.py"
)
verify_store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify_store)


class FlatEmbedder:
    def embed(self, texts, is_query):
        return [[1.0, 0.0] for _ in texts]


def p(number, **fields):
    base = {"act": "Act", "chapter": "Chapter I", "status": "in_force", "text": "a"}
    return Provision(number=number, **{**base, **fields})


def test_differences_name_the_fields_and_the_side_a_provision_is_on():
    stored = [p("1"), p("2"), p("3")]
    parsed = [p("1"), p("2", text="b", note="Not in force."), p("4")]
    assert verify_store.differences(stored, parsed) == [
        "Act 2: text, note",
        "Act 3: only in the store",
        "Act 4: only in the sources",
    ]


def test_a_store_is_read_whole_from_a_copy(tmp_path, monkeypatch):
    long = p("2", text="word\n" * 400, supersedes="Old 2", note="Not in force.")
    provisions = [p("1", superseded_by="New 1"), long]
    Corpus(tmp_path, FlatEmbedder()).add(provisions)
    opened = []

    def spy(path, embedder):
        opened.append(Path(path))
        return Corpus(path, embedder)

    monkeypatch.setattr(verify_store, "Corpus", spy)
    assert verify_store.read_store(tmp_path) == provisions
    # opening a store writes to it, so the original must never be opened
    assert opened and not any(o.is_relative_to(tmp_path) for o in opened)


def test_a_store_built_before_notes_has_none(tmp_path):
    meta = p("1").model_dump(exclude={"note"})
    meta |= {"superseded_by": "", "supersedes": "", "piece": 0}
    chromadb.PersistentClient(path=str(tmp_path)).create_collection("provisions").add(
        ids=["Act|1|0"], embeddings=[[1.0, 0.0]], metadatas=[meta]
    )
    assert verify_store.read_store(tmp_path) == [p("1")]


def test_a_path_with_no_store_fails_and_is_not_made_into_one(tmp_path, capsys):
    missing = tmp_path / "nowhere"
    assert verify_store.main(["--store", str(missing)]) == 2
    assert "No Chroma store" in capsys.readouterr().err
    assert not missing.exists()


def test_a_store_with_no_provisions_is_an_error(tmp_path):
    Corpus(tmp_path, FlatEmbedder())
    with pytest.raises(ValueError, match="no Provisions"):
        verify_store.read_store(tmp_path)


@pytest.mark.parametrize("text, code", [("a", 0), ("b", 1)])
def test_the_exit_code_says_whether_anything_differs(
    tmp_path, monkeypatch, capsys, text, code
):
    Corpus(tmp_path, FlatEmbedder()).add([p("1")])
    monkeypatch.setattr(verify_store, "read_sources", lambda *_: {})
    monkeypatch.setattr(verify_store, "parse_all", lambda: [p("1", text=text)])
    assert verify_store.main(["--store", str(tmp_path)]) == code
    assert f"{code} differences" in capsys.readouterr().out


def test_a_store_that_cannot_be_read_is_not_a_difference(tmp_path, capsys):
    (tmp_path / "chroma.sqlite3").write_text("not a database")
    assert verify_store.main(["--store", str(tmp_path)]) == 2
    assert "not a database" in capsys.readouterr().err


@pytest.mark.parametrize(
    "step, error",
    [
        ("read_sources", RuntimeError("x.pdf has sha256 0, expected 1")),
        ("parse_all", ValueError("a patch no longer fits")),
    ],
)
def test_sources_that_cannot_be_parsed_are_not_a_difference(
    tmp_path, monkeypatch, capsys, step, error
):
    def fail(*_):
        raise error

    Corpus(tmp_path, FlatEmbedder()).add([p("1")])
    monkeypatch.setattr(verify_store, "read_sources", lambda *_: {})
    monkeypatch.setattr(verify_store, step, fail)
    assert verify_store.main(["--store", str(tmp_path)]) == 2
    assert str(error) in capsys.readouterr().err
