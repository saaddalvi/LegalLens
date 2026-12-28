import hashlib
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


def files(path):
    return {
        f.relative_to(path): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in path.rglob("*")
        if f.is_file()
    }


def test_differences_name_the_fields_and_the_side_a_provision_is_on():
    stored = [p("1"), p("2"), p("3")]
    parsed = [p("1"), p("2", text="b", note="Not in force."), p("4")]
    assert verify_store.differences(stored, parsed) == [
        "Act 2: text, note",
        "Act 3: only in the store",
        "Act 4: only in the sources",
    ]


def test_a_store_is_read_whole_and_left_as_it_was(tmp_path):
    long = p("2", text="word\n" * 400, supersedes="Old 2", note="Not in force.")
    provisions = [p("1", superseded_by="New 1"), long]
    Corpus(tmp_path, FlatEmbedder()).add(provisions)
    before = files(tmp_path)
    assert verify_store.read_store(tmp_path) == provisions
    assert files(tmp_path) == before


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
