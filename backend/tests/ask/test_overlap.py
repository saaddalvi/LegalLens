"""Overlapping the model calls of one answer: they do run together, and nothing but the time
differs from making them one after another."""

import threading

import pytest
from conftest import (
    ART_21,
    IPC_302,
    QUERY,
    WEB,
    AlwaysHallucinatingLLM,
    FakeEmbedder,
    FakeFallback,
    FakeLLM,
    HallucinatingThenValidLLM,
    OutOfScopeLLM,
    RecordingFallback,
    generation,
)

from legallens.core.llm import ProvisionRef
from legallens.core.models import AskResponse, LawTurn

WAIT = 5  # seconds before a test gives up on calls that should be running together
EARLIER = [
    LawTurn(
        query=QUERY,
        response=AskResponse(
            answer="Article 21 protects it.",
            answer_language="en",
            trust_label="corpus",
            citations=[],
            fallback_sources=[],
        ),
    )
]


class TellingLLM(FakeLLM):
    """Its answer spells out everything it was given, so two answers are equal only when they
    were asked for with the same inputs."""

    def classify(self, query, history=()):
        self.scoped = (query, len(history))
        return super().classify(query, history)

    def standalone_law_query(self, query, history):
        return f"murder: {query}"

    def grade(self, query, provisions):
        self.graded = (query, [p.number for p in provisions])
        return super().grade(query, provisions)

    def rewrite(self, query):
        return f"web: {query}"

    def generate(self, query, provisions, sources=(), language="en", history=()):
        given = [p.number for p in provisions], [s.url for s in sources]
        cited = [ProvisionRef(act=p.act, number=p.number) for p in provisions]
        return generation(
            f"{query} {given} {language} {len(history)}",
            cited,
            range(1, len(sources) + 1),
        )


PATHS = {
    "correct": (lambda: TellingLLM(0.9), RecordingFallback, ()),
    "ambiguous": (lambda: TellingLLM(0.5), RecordingFallback, ()),
    "ambiguous, nothing on the web": (lambda: TellingLLM(0.5), FakeFallback, ()),
    "incorrect": (lambda: TellingLLM(0.1), RecordingFallback, ()),
    "incorrect, nothing on the web": (lambda: TellingLLM(0.1), FakeFallback, ()),
    "follow-up": (lambda: TellingLLM(0.9), RecordingFallback, EARLIER),
    "follow-up, ambiguous": (lambda: TellingLLM(0.5), RecordingFallback, EARLIER),
    "refusal": (OutOfScopeLLM, RecordingFallback, ()),
    "rewritten": (HallucinatingThenValidLLM, RecordingFallback, ()),
    "blocked": (AlwaysHallucinatingLLM, RecordingFallback, ()),
}


@pytest.mark.parametrize("crag", [True, False], ids=["crag", "plain"])
@pytest.mark.parametrize("path", PATHS)
def test_the_answer_is_the_same_as_when_the_calls_are_made_in_turn(
    make_corpus, path, crag
):
    from legallens.ask.answering import Answerer

    make_llm, make_fallback, history = PATHS[path]
    corpus = make_corpus(
        [ART_21]
    )  # IPC 420, which the hallucinating fakes cite, is not in it
    came_out = []
    for overlap in (False, True):
        stages, llm, web = [], make_llm(), make_fallback()
        answered = Answerer(
            corpus=corpus, llm=llm, fallback=web, crag=crag, overlap=overlap
        ).answer(
            QUERY,
            endpoint="ask",
            history=history,
            on_stage=lambda s, stages=stages: stages.append(s.id),
        )
        given = [getattr(llm, name, None) for name in ("scoped", "graded")]
        searched = getattr(web, "queries", None)
        came_out.append((answered, stages, given, searched))
    assert came_out[0] == came_out[1]


def test_the_scope_check_the_grader_and_the_answer_run_at_the_same_time(make_answerer):
    together = threading.Barrier(3, timeout=WAIT)  # breaks unless all three are running

    class Meeting(FakeLLM):
        def classify(self, query, history=()):
            together.wait()
            return super().classify(query, history)

        def grade(self, query, provisions):
            together.wait()
            return super().grade(query, provisions)

        def generate(self, *args, **kw):
            together.wait()
            return super().generate(*args, **kw)

    answered = make_answerer(Meeting(), overlap=True).answer(QUERY, endpoint="ask")
    assert answered.response.citations


def test_a_follow_up_is_rewritten_during_the_scope_check(make_answerer):
    together = threading.Barrier(2, timeout=WAIT)

    class Meeting(TellingLLM):
        def classify(self, query, history=()):
            together.wait()
            return super().classify(query, history)

        def standalone_law_query(self, query, history):
            together.wait()
            return super().standalone_law_query(query, history)

    answered = make_answerer(Meeting(), overlap=True).answer(
        QUERY, endpoint="ask", history=EARLIER
    )
    assert answered.report.rewrite_failed is False
    assert answered.response.citations


def test_an_unwanted_answer_may_fail_without_failing_the_question(make_answerer):
    class FailsWithoutTheWeb(TellingLLM):
        def generate(self, query, provisions, sources=(), **kw):
            if not sources:
                raise RuntimeError("gemini 503")
            return super().generate(query, provisions, sources, **kw)

    llm = FailsWithoutTheWeb(0.5)
    answered = make_answerer(llm, overlap=True).answer(QUERY, endpoint="ask")
    assert answered.response.trust_label == "corpus_and_fallback"
    assert answered.response.fallback_sources == [WEB]


class SearchFails(FakeEmbedder):
    def embed(self, texts, *, is_query):
        if is_query:
            raise RuntimeError("voyage down")
        return super().embed(texts, is_query=is_query)


def test_a_refusal_stands_though_the_search_begun_ahead_fails(make_answerer):
    answerer = make_answerer(OutOfScopeLLM(), embedder=SearchFails(), overlap=True)
    answered = answerer.answer(QUERY, endpoint="ask")
    assert answered.response.response_type == "refusal"
    assert answered.report.provisions is None


def test_an_unwanted_answer_is_not_waited_for(make_answerer):
    finish = threading.Event()

    class SlowToAnswer(OutOfScopeLLM):
        def generate(self, *args, **kw):
            finish.wait(timeout=WAIT)
            return super().generate(*args, **kw)

    try:
        answered = make_answerer(SlowToAnswer(), overlap=True).answer(
            QUERY, endpoint="ask"
        )
        assert answered.response.response_type == "refusal"
        assert not finish.is_set()
    finally:
        finish.set()


def test_nothing_more_is_asked_once_the_query_is_refused(make_corpus):
    """And nothing reaches the web: that waits for the Verdict."""
    from legallens.ask.answering import Answerer

    refused, searched = threading.Event(), threading.Event()

    class SlowSearch(FakeEmbedder):
        def embed(self, texts, *, is_query):
            if is_query:
                refused.wait(timeout=WAIT)
                searched.set()
            return super().embed(texts, is_query=is_query)

    asked = []

    class Recording(OutOfScopeLLM):
        def grade(self, *args):
            asked.append("grade")
            return 0.0

        def rewrite(self, query):
            asked.append("rewrite")
            return query

        def generate(self, *args, **kw):
            asked.append("generate")
            return super().generate(*args, **kw)

    web = RecordingFallback()
    before = set(threading.enumerate())
    answerer = Answerer(
        corpus=make_corpus([ART_21, IPC_302], SlowSearch()),
        llm=Recording(),
        fallback=web,
        overlap=True,
    )
    answered = answerer.answer(QUERY, endpoint="ask")
    assert answered.response.response_type == "refusal"
    refused.set()
    assert searched.wait(timeout=WAIT)
    for thread in set(threading.enumerate()) - before:
        thread.join(timeout=WAIT)
    assert asked == [] and web.queries == []
