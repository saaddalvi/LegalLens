"""What POST /ask/stream does itself: Server-Sent Events framing, keepalives, the error frame,
and stopping the work when the reader leaves. How a Query is answered is tested at the
Answerer (test_answering.py)."""

import json
import logging
import threading
import time

import pytest
from conftest import (
    QUERY,
    BrokenLLM,
    FakeEmbedder,
    FakeFallback,
    FakeLLM,
    FakeVerifier,
    GenerationFailsLLM,
    MemoryDatabase,
    ScopeFailsLLM,
    parse_sse,
    post_then_leave,
    signed_in,
)

from legallens import main
from legallens.ask.answer_cache import AnswerCache
from legallens.ask.request_log import LOGGER_NAME
from legallens.core import sse
from legallens.law.corpus import Corpus
from legallens.main import create_app


@pytest.fixture
def make_app(make_corpus):
    def make(llm, **kw):
        return create_app(
            verifier=FakeVerifier(),
            corpus=make_corpus(),
            llm=llm,
            fallback=FakeFallback(),
            database=MemoryDatabase(),
            **kw,
        )

    return make


def stream(app, query=QUERY):
    r = signed_in(app).post("/ask/stream", json={"query": query})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    return parse_sse(r.text)


def names(events):
    return [n for n, _ in events]


def test_stages_then_one_answer_frame_equal_to_ask(make_app):
    app = make_app(FakeLLM(score=0.9))
    events = stream(app)
    assert names(events) == ["stage"] * 5 + ["conversation", "answer"]
    assert events[0] == (
        "stage",
        {"id": "scope_check", "label": "Checking your question"},
    )
    assert events[-1][1] == signed_in(app).post("/ask", json={"query": QUERY}).json()


def test_a_failure_streams_the_stages_so_far_then_one_error_frame_naming_the_stage(
    make_app,
):
    events = stream(make_app(GenerationFailsLLM(score=0.9)))
    assert [d["id"] for n, d in events if n == "stage"] == [
        "scope_check",
        "retrieval",
        "grading",
        "generation",
    ]
    assert names(events)[-1] == "error" and names(events).count("error") == 1
    assert events[-1][1]["stage"] == "generation"
    assert "unavailable" in events[-1][1]["message"]
    assert "answer" not in names(events)


@pytest.mark.parametrize(
    ("llm", "stage"), [(ScopeFailsLLM(), "scope_check"), (BrokenLLM(), "grading")]
)
def test_the_error_frame_carries_the_failed_stage(make_app, llm, stage):
    assert stream(make_app(llm))[-1][1]["stage"] == stage


def test_unavailable_dependencies_give_503_before_the_stream_starts(
    tmp_path, monkeypatch
):
    def broken_llm():
        raise RuntimeError("no api key")

    monkeypatch.setattr(main, "GeminiLLM", broken_llm)
    app = create_app(
        verifier=FakeVerifier(),
        corpus=Corpus(tmp_path / "c", FakeEmbedder()),
        fallback=FakeFallback(),
        database=MemoryDatabase(),
    )
    r = signed_in(app).post("/ask/stream", json={"query": QUERY})
    assert r.status_code == 503
    assert not r.headers["content-type"].startswith("text/event-stream")


def test_a_slow_stage_is_covered_by_keepalive_comments(make_app, monkeypatch):
    monkeypatch.setattr(sse, "KEEPALIVE_SECONDS", 0.02)

    class SlowLLM(FakeLLM):
        def classify(self, query, history=()):
            time.sleep(0.2)
            return super().classify(query, history)

    r = signed_in(make_app(SlowLLM())).post("/ask/stream", json={"query": QUERY})
    assert ": keepalive\n\n" in r.text
    assert names(parse_sse(r.text))[-1] == "answer"


def test_a_cache_hit_streams_no_stages(make_app):
    app = make_app(FakeLLM(), cache=AnswerCache())
    answer = signed_in(app).post("/ask", json={"query": QUERY}).json()
    events = stream(app)
    assert names(events) == ["conversation", "answer"]
    assert events[-1][1] == answer


@pytest.mark.parametrize("overlap", [False, True])
def test_a_reader_who_leaves_cancels_the_work(make_app, caplog, overlap):
    caplog.set_level(logging.INFO, logger=LOGGER_NAME)
    gate = threading.Event()

    class GatedLLM(FakeLLM):
        graded = False

        def classify(self, query, history=()):
            gate.wait(timeout=5)  # the reader leaves while this runs
            return super().classify(query, history)

        def grade(self, query, provisions):
            self.graded = True
            return super().grade(query, provisions)

    llm = GatedLLM()
    sent = post_then_leave(
        make_app(llm, overlap=overlap),
        "/ask/stream",
        json.dumps({"query": QUERY}).encode(),
        "application/json",
        after=b"scope_check",  # the first Stage was sent
        on_left=gate.set,
    )
    assert sent.startswith(b"event: stage")

    deadline = time.monotonic() + 5
    while "client_gone" not in caplog.text and time.monotonic() < deadline:
        time.sleep(0.01)
    assert '"outcome": "client_gone"' in caplog.text
    if not overlap:  # the Grader was started ahead, while the reader was there
        assert not llm.graded
