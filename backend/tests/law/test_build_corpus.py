"""The build command: it embeds, which is paid and slow, only what the report finds nothing wrong
with, and replaces a store only then."""

import shutil
import sys

import pytest
from conftest import ART_21, FakeEmbedder

from legallens.law import build_corpus
from legallens.law.corpus import Corpus
from legallens.law.ingestion import Report


@pytest.fixture
def live(tmp_path, monkeypatch):
    """A store to replace, holding one Provision, and sources of one other."""
    out = tmp_path / "chroma"
    Corpus(out, FakeEmbedder()).add([ART_21])
    sources = {
        "constitution_records": [
            {"article": 14, "title": "Equality", "description": "The State shall not."}
        ],
        "patches": [],
    }
    monkeypatch.setattr(build_corpus, "read_sources", lambda *_: sources)
    monkeypatch.setenv("VOYAGE_API_KEY", "not-a-key")
    monkeypatch.setattr(sys, "argv", ["build_corpus", "--out", str(out)])
    return out


def numbers(store, copy):
    """The Articles in a store. Read from a copy, as Chroma keeps a store it opened in memory."""
    shutil.copytree(store, copy)
    return [p.number for p in Corpus(copy, FakeEmbedder()).list_act(ART_21.act)]


def test_a_warning_stops_the_build_before_anything_is_embedded(
    live, monkeypatch, capsys
):
    def no_embedder():
        pytest.fail("an embedder was made")

    monkeypatch.setattr(build_corpus, "VoyageEmbedder", no_embedder)
    assert build_corpus.main() == 1
    printed = capsys.readouterr()
    assert "Constitution of India: 1 Chunks" in printed.out
    assert "WARNING: Indian Penal Code: no Chunks" in printed.err
    assert [p.name for p in live.parent.iterdir()] == ["chroma"]
    assert numbers(live, live.with_name("copy")) == ["21"]


def test_a_build_without_a_warning_replaces_the_store(live, monkeypatch):
    monkeypatch.setattr(build_corpus, "VoyageEmbedder", FakeEmbedder)
    monkeypatch.setattr(build_corpus, "build_report", lambda *_, **__: Report({}, []))
    assert build_corpus.main() == 0
    assert [p.name for p in live.parent.iterdir()] == ["chroma"]
    assert numbers(live, live.with_name("copy")) == ["14"]
