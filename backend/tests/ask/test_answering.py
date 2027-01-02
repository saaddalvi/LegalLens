"""The Answerer's interface: a Query in, an answer out, with its Stages, Decisions and
failures. The real Corpus and the real corrective loop run; only the LLM and the Fallback are fakes."""

import re
import threading

import httpx
import pytest
from conftest import (
    ART_21,
    HINDI_QUERY,
    IPC_302,
    QUERY,
    WEB,
    AlwaysHallucinatingLLM,
    BrokenLLM,
    FakeEmbedder,
    FakeFallback,
    FakeLLM,
    GenerationFailsLLM,
    HallucinatingThenValidLLM,
    OutOfScopeLLM,
    RecordingFallback,
    RewritingLLM,
    ScopeFailsLLM,
    generation,
)
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda

from legallens.ask.answer_cache import AnswerCache
from legallens.ask.answering import HISTORY_TURNS, Answered, Cancelled, StageFailed
from legallens.ask.retrieval import TOP_K
from legallens.core.gemini import Gemini
from legallens.core.llm import (
    GeminiLLM,
    Generation,
    ProvisionRef,
    RelevanceScore,
    ScopeDecision,
)
from legallens.core.models import AskResponse, LawTurn, Provision, ProvisionKey

HINDI_LIBERTY = "क्या मुझे व्यक्तिगत स्वतंत्रता से वंचित किया जा सकता है?"
HINDI_ANSWER = "अनुच्छेद 21 के अनुसार, कानून की प्रक्रिया के बिना किसी को जीवन या स्वतंत्रता से वंचित नहीं किया जा सकता।"


def devanagari(text) -> bool:
    return bool(re.search(r"[ऀ-ॿ]", text))


@pytest.fixture(params=[False, True], ids=["in_turn", "overlapped"])
def overlap(request) -> bool:
    """Every test here holds whether the model calls are made one after another or overlap."""
    return request.param


@pytest.fixture
def make_answerer(make_answerer, overlap):
    def make(*args, **kw):
        return make_answerer(*args, overlap=overlap, **kw)

    return make


def ask(answerer, query=QUERY, **kw) -> Answered:
    return answerer.answer(query, endpoint="ask", **kw)


def staged(answerer, query=QUERY):
    """The Stages the Answerer reports for a Query, and its result."""
    seen = []
    answered = ask(answerer, query, on_stage=seen.append)
    return seen, answered


# ── Verdict routing ────────────────────────────────────────────────────────


def test_a_correct_verdict_answers_from_the_corpus_alone(make_answerer):
    fb = RecordingFallback()
    answered = ask(make_answerer(FakeLLM(score=0.9), fb))
    r = answered.response
    assert r.trust_label == "corpus"
    assert r.fallback_sources == []
    assert r.citations
    assert r.citations[0].text == ART_21.text  # verbatim, from the Corpus
    assert fb.queries == []
    d = answered.decisions
    assert (d.grader_score, d.verdict, d.fallback_sources) == (0.9, "correct", None)
    assert d.citation_recheck is False and d.citation_blocked is False


def test_an_incorrect_verdict_answers_from_the_fallback_with_a_rewritten_query(
    make_answerer,
):
    fb = RecordingFallback()
    llm = RewritingLLM(score=0.1)
    answered = ask(make_answerer(llm, fb))
    r = answered.response
    assert fb.queries == [f"rewritten: {QUERY}"]
    assert r.trust_label == "fallback"
    assert r.fallback_sources == [WEB]
    assert r.citations == []
    assert list(llm.sources_seen) == [WEB]
    d = answered.decisions
    assert (d.grader_score, d.verdict, d.fallback_sources) == (0.1, "incorrect", 1)
    assert d.citation_recheck is None  # no Provision was cited, so none was checked


def test_an_ambiguous_verdict_combines_the_corpus_and_the_fallback(make_answerer):
    fb = RecordingFallback()
    answered = ask(make_answerer(RewritingLLM(score=0.5), fb))
    r = answered.response
    assert fb.queries == [f"rewritten: {QUERY}"]
    assert r.trust_label == "corpus_and_fallback"
    assert r.fallback_sources == [WEB]
    assert r.citations
    d = answered.decisions
    assert (d.verdict, d.fallback_sources) == ("ambiguous", 1)


@pytest.mark.parametrize(
    "fb", [RecordingFallback(fail=True), RecordingFallback(results=())]
)
def test_ambiguous_with_a_failed_or_empty_fallback_degrades_to_the_corpus_alone(
    make_answerer, fb
):
    answered = ask(make_answerer(FakeLLM(score=0.5), fb))
    r = answered.response
    assert r.trust_label == "corpus"
    assert r.fallback_sources == []
    assert r.citations
    assert answered.decisions.fallback_sources == 0


@pytest.mark.parametrize(
    "fb", [RecordingFallback(fail=True), RecordingFallback(results=())]
)
def test_incorrect_with_a_failed_or_empty_fallback_says_it_cannot_answer(
    make_answerer, fb
):
    r = ask(make_answerer(FakeLLM(score=0.1), fb)).response
    assert "cannot answer" in r.answer.lower()
    assert r.trust_label == "none"  # neither the Corpus nor the Fallback supports it
    assert r.citations == []
    assert r.fallback_sources == []


def test_a_fallback_only_answer_never_returns_citations_even_if_the_model_cites(
    make_answerer,
):
    class CitingLLM(FakeLLM):
        def generate(self, query, provisions, sources=(), language="en", history=()):
            return generation(
                answer="x", citations=[ProvisionRef(act=ART_21.act, number="21")]
            )

    r = ask(make_answerer(CitingLLM(score=0.1), RecordingFallback())).response
    assert r.citations == []


def test_a_failed_rewrite_degrades_like_a_failed_fallback(make_answerer):
    class BrokenRewriteLLM(FakeLLM):
        def rewrite(self, query):
            raise RuntimeError("quota")

    r = ask(make_answerer(BrokenRewriteLLM(score=0.5), RecordingFallback())).response
    assert r.trust_label == "corpus"


def test_plain_rag_never_grades_or_falls_back(make_answerer):
    fb = RecordingFallback()
    answered = ask(make_answerer(FakeLLM(score=0.0), fb, crag=False))
    assert fb.queries == []
    assert answered.response.trust_label == "corpus"
    assert answered.response.citations
    d = answered.decisions
    assert (d.grader_score, d.verdict, d.fallback_sources) == (None, None, None)


class CitesNothingLLM(FakeLLM):
    def generate(self, query, provisions, sources=(), language="en", history=()):
        return generation(answer="Vaguely.", citations=[])


@pytest.mark.parametrize(
    ("score", "label"),
    [(0.9, "none"), (0.5, "fallback")],
    ids=["provisions_only", "provisions_and_web"],
)
def test_the_corpus_counts_towards_the_trust_label_only_when_cited(
    make_answerer, score, label
):
    llm = CitesNothingLLM(score=score)
    r = ask(make_answerer(llm, RecordingFallback())).response
    assert r.citations == []
    assert r.trust_label == label


def test_a_plain_rag_answer_that_cites_nothing_has_no_trust_label(make_answerer):
    r = ask(make_answerer(CitesNothingLLM(), crag=False)).response
    assert r.trust_label == "none"


def test_the_llm_sees_the_fifteen_best_matches(make_answerer):
    wages = [
        Provision(
            act="Code on Wages",
            chapter="Chapter II",
            number=str(n),
            status="in_force",
            text=f"employer pays wages {n}",
        )
        for n in range(1, 17)
    ]
    llm = FakeLLM()
    ask(make_answerer(llm, provisions=wages), "employer pays wages")
    assert len(llm.seen) == TOP_K == 15


def test_a_repealed_provision_is_cited_with_its_status(make_answerer):
    r = ask(
        make_answerer(FakeLLM()), "punishment for murder death imprisonment"
    ).response
    assert r.citations[0].status == "repealed"


def test_a_long_provision_is_cited_whole_when_a_query_matches_one_part(make_answerer):
    filler = " ".join(["registers records authority prescribed notice period"] * 14)
    key = "(7) Whoever dishonestly takes a movable phone commits theft."
    long = Provision(
        act="Test Code",
        chapter="Chapter I",
        number="303",
        status="in_force",
        text="\n".join([filler] * 3 + [key] + [filler] * 3),
    )
    decoys = [
        Provision(
            act="Test Code",
            chapter="Chapter II",
            number=str(400 + i),
            status="in_force",
            text=f"A short note on phone theft, item {i}.",
        )
        for i in range(17)
    ]

    class Wide(FakeEmbedder):
        dim = 4096

    answerer = make_answerer(FakeLLM(), provisions=[long, *decoys], embedder=Wide())
    c = ask(
        answerer, "Whoever dishonestly takes a movable phone commits theft"
    ).response.citations[0]
    assert (c.act, c.number) == ("Test Code", "303")
    assert c.text == long.text


# ── Stages ─────────────────────────────────────────────────────────────────

GRADED = ["scope_check", "retrieval", "grading"]
CHECKED = ["generation", "citation_check"]

STAGE_CASES = {
    "correct": (lambda: FakeLLM(score=0.9), None, GRADED + CHECKED),
    "ambiguous": (lambda: FakeLLM(score=0.5), None, GRADED + ["fallback"] + CHECKED),
    "incorrect": (
        lambda: FakeLLM(score=0.1),
        None,
        GRADED + ["fallback", "generation"],
    ),
    "failed_fallback": (
        lambda: FakeLLM(score=0.1),
        RecordingFallback(fail=True),
        GRADED + ["fallback"],
    ),
    "recheck": (
        HallucinatingThenValidLLM,
        None,
        GRADED + CHECKED + ["citation_recheck"],
    ),
    "blocked": (AlwaysHallucinatingLLM, None, GRADED + CHECKED + ["citation_recheck"]),
    "out_of_scope": (OutOfScopeLLM, None, ["scope_check"]),
}


@pytest.mark.parametrize("case", STAGE_CASES)
def test_stages_are_reported_in_order_for_every_path(make_answerer, case):
    make_llm, fb, expected = STAGE_CASES[case]
    seen, _ = staged(make_answerer(make_llm(), fb))
    assert [s.id for s in seen] == expected


def test_stage_labels_are_plain_language_never_verdict_words(make_answerer):
    for make_llm, fb, _ in STAGE_CASES.values():
        seen, _ = staged(make_answerer(make_llm(), fb))
        for stage in seen:
            words = set(re.findall(r"\w+", stage.label.lower()))
            assert (
                stage.label
                and not {"correct", "ambiguous", "incorrect", "verdict"} & words
            )


def test_english_stage_labels_are_english(make_answerer):
    seen, _ = staged(make_answerer(FakeLLM()))
    assert seen[0].label == "Checking your question"
    assert not any(devanagari(s.label) for s in seen)


def test_a_hindi_query_gets_hindi_stage_labels(make_answerer):
    seen, _ = staged(make_answerer(FakeLLM()), HINDI_QUERY)
    assert seen
    assert all(devanagari(s.label) for s in seen)


# ── Refusal ────────────────────────────────────────────────────────────────


class ScopedLLM(FakeLLM):
    def __init__(self, decision: ScopeDecision):
        super().__init__()
        self.decision = decision
        self.generated = False

    def classify(self, query, history=()):
        return self.decision

    def generate(self, query, provisions, sources=(), language="en", history=()):
        self.generated = True
        return super().generate(query, provisions, sources, language)


def test_a_non_indian_law_query_is_refused_with_a_reason_and_a_reformulation(
    make_answerer,
):
    decision = ScopeDecision(
        category="not_indian_law",
        reason="This question is about US law, which LegalLens does not cover.",
        suggested_reformulation="Ask what Indian law says about the same situation.",
    )
    llm = ScopedLLM(decision)
    answered = ask(make_answerer(llm), "What is the US tax code?")
    r = answered.response
    assert r.response_type == "refusal"
    assert r.refusal_reason == decision.reason
    assert r.suggested_reformulation == decision.suggested_reformulation
    assert r.citations == []
    assert r.trust_label == "none"  # no source supports a refusal
    assert not llm.generated
    assert answered.decisions.grader_score is None  # refused before retrieval


@pytest.mark.parametrize("category", ["personal_advice", "not_indian_law"])
def test_a_refusal_without_a_reason_gets_a_default_reason(make_answerer, category):
    llm = ScopedLLM(ScopeDecision(category=category))
    r = ask(make_answerer(llm), "Best pizza in Rome?").response
    assert r.response_type == "refusal"
    assert r.refusal_reason
    assert not llm.generated


@pytest.mark.parametrize("suggestion", ["", "   "])
def test_a_refusal_with_no_suggested_query_offers_none(make_answerer, suggestion):
    # A suggestion is asked as it stands, so a stock one that cannot name the
    # reader's situation is worse than none.
    llm = ScopedLLM(
        ScopeDecision(category="personal_advice", suggested_reformulation=suggestion)
    )
    r = ask(make_answerer(llm), "Should I sue?").response
    assert r.suggested_reformulation is None


def test_an_in_scope_query_is_not_refused(make_answerer):
    llm = ScopedLLM(ScopeDecision(category="in_scope"))
    r = ask(make_answerer(llm)).response
    assert r.response_type == "answer"
    assert r.refusal_reason is None
    assert r.citations
    assert llm.generated


# ── Hindi ──────────────────────────────────────────────────────────────────

HINDI_TO_ENGLISH = {"स्वतंत्रता": "liberty", "व्यक्तिगत": "personal", "वंचित": "deprived"}


class MultilingualFakeEmbedder(FakeEmbedder):
    """Stands in for a multilingual model: Hindi words land where their English ones do."""

    def embed(self, texts, *, is_query):
        def translate(t):
            for hi, en in HINDI_TO_ENGLISH.items():
                t = t.replace(hi, en)
            return t

        return super().embed([translate(t) for t in texts], is_query=is_query)


class LanguageAwareLLM(FakeLLM):
    """Answers in the language it is asked for, citing the top Provision."""

    def generate(self, query, provisions, sources=(), language="en", history=()):
        top = provisions[0]
        answer = (
            HINDI_ANSWER if language == "hi" else f"Summary of {top.act} {top.number}."
        )
        return generation(
            answer=answer, citations=[ProvisionRef(act=top.act, number=top.number)]
        )


@pytest.fixture
def hindi_answerer(make_answerer):
    def make(llm=None, **kw):
        return make_answerer(
            llm or LanguageAwareLLM(),
            provisions=[ART_21, IPC_302],
            embedder=MultilingualFakeEmbedder(),
            **kw,
        )

    return make


def test_a_hindi_query_retrieves_the_article_and_is_answered_in_hindi(hindi_answerer):
    r = ask(hindi_answerer(), HINDI_LIBERTY).response
    top = r.citations[0]
    assert (top.act, top.number) == ("Constitution of India", "21")
    assert top.text == ART_21.text  # the citation stays the English Provision
    assert r.answer_language == "hi"
    assert devanagari(r.answer)


def test_an_english_query_is_answered_in_english(hindi_answerer):
    r = ask(hindi_answerer()).response
    assert r.answer_language == "en"
    assert not devanagari(r.answer)


def test_a_mixed_script_query_that_is_mostly_hindi_is_hindi(hindi_answerer):
    r = ask(hindi_answerer(), "Article 21 क्या है और स्वतंत्रता का अधिकार क्या है?").response
    assert r.answer_language == "hi"


def test_a_hindi_refusal_is_in_hindi(hindi_answerer):
    class Refusing(LanguageAwareLLM):
        def classify(self, query, history=()):
            return ScopeDecision(category="personal_advice")

    r = ask(hindi_answerer(Refusing()), "क्या मुझे मुकदमा करना चाहिए?").response
    assert (r.response_type, r.answer_language) == ("refusal", "hi")
    assert devanagari(r.refusal_reason)
    assert r.suggested_reformulation is None


def test_a_hindi_refusal_keeps_the_reason_the_llm_gave(hindi_answerer):
    class Refusing(LanguageAwareLLM):
        def classify(self, query, history=()):
            return ScopeDecision(
                category="personal_advice", reason="मैं सलाह नहीं दे सकता।"
            )

    r = ask(hindi_answerer(Refusing()), "क्या मुझे मुकदमा करना चाहिए?").response
    assert r.refusal_reason == "मैं सलाह नहीं दे सकता।"


def test_a_hindi_cannot_answer_message_is_in_hindi(hindi_answerer):
    r = ask(
        hindi_answerer(LanguageAwareLLM(score=0.0), fallback=FakeFallback()),
        HINDI_LIBERTY,
    ).response
    assert r.trust_label == "none"
    assert r.answer_language == "hi" and devanagari(r.answer)


def test_a_hindi_unreliable_citations_message_is_in_hindi(hindi_answerer):
    r = ask(hindi_answerer(AlwaysHallucinatingLLM()), HINDI_LIBERTY).response
    assert r.answer_language == "hi" and devanagari(r.answer)


# ── Citation recheck and block ─────────────────────────────────────────────


def test_a_hallucinated_citation_triggers_one_regeneration(make_answerer):
    llm = HallucinatingThenValidLLM()
    answered = ask(make_answerer(llm, provisions=[ART_21]))
    refs = [(c.act, c.number) for c in answered.response.citations]
    assert llm.calls == 2
    assert ("Indian Penal Code", "420") not in refs
    assert ("Constitution of India", "21") in refs
    assert answered.decisions.citation_recheck is True
    assert answered.decisions.citation_blocked is False


def test_a_citation_still_hallucinated_after_the_rewrite_is_blocked(make_answerer):
    llm = AlwaysHallucinatingLLM()
    answered = ask(make_answerer(llm, provisions=[ART_21]))
    assert llm.calls == 2
    assert answered.response.citations == []
    assert answered.response.trust_label == "none"
    assert "cannot answer reliably" in answered.response.answer.lower()
    assert answered.decisions.citation_recheck is True
    assert answered.decisions.citation_blocked is True


# ── Sources that were not shown ────────────────────────────────────────────

WAGES_QUERY = "employer pays wages"
# More Provisions than the model is shown, all closer to the Query than IPC 302.
WAGES = [
    Provision(
        act="Code on Wages",
        chapter="Chapter II",
        number=str(n),
        status="in_force",
        text=f"employer pays wages {n}",
    )
    for n in range(1, 18)
]
SHOWN = ProvisionRef(act="Code on Wages", number="1")
NOT_SHOWN = ProvisionRef(act=IPC_302.act, number=IPC_302.number)
GHOST = ProvisionRef(act="Indian Penal Code", number="420")


class InTurnLLM(FakeLLM):
    """Returns the given Generations in turn, the last one for any call after it. An
    exception among them is raised."""

    def __init__(self, *generations, score=0.9):
        super().__init__(score)
        self.generations = generations
        self.calls = 0

    def generate(self, query, provisions, sources=(), language="en", history=()):
        self.seen = provisions
        self.calls += 1
        result = self.generations[min(self.calls, len(self.generations)) - 1]
        if isinstance(result, Exception):
            raise result
        return result


class WebInTurnLLM(InTurnLLM):
    """Gives its Generations in turn for the web sources alone. When calls overlap, an answer
    from the Provisions is asked for too, before the Verdict drops them; were it used, the
    answer would say so."""

    def generate(self, query, provisions, sources=(), language="en", history=()):
        if not sources:
            return generation("From the dropped Provisions.")
        return super().generate(query, provisions, sources, language, history)


@pytest.fixture
def ask_wages(make_answerer):
    """Asks about wages, with IPC 302 in the Corpus but never shown to the model."""

    def run(llm, **kw):
        seen, answered = staged(
            make_answerer(llm, provisions=[*WAGES, IPC_302], **kw), WAGES_QUERY
        )
        # Named by the model below, so the tests would prove nothing if it were shown.
        shown = {(p.act, p.number) for p in answered.report.provisions}
        assert (NOT_SHOWN.act, NOT_SHOWN.number) not in shown
        assert (SHOWN.act, SHOWN.number) in shown
        return [s.id for s in seen], answered

    return run


def rechecks(answered) -> tuple:
    d = answered.decisions
    return d.citation_recheck, d.unshown_recheck, d.citation_blocked


def test_an_unshown_source_is_rewritten_once_then_dropped_and_the_answer_kept(
    ask_wages,
):
    llm = InTurnLLM(
        generation("First.", [NOT_SHOWN]), generation("Second.", [NOT_SHOWN])
    )
    stages, answered = ask_wages(llm)
    r = answered.response
    assert llm.calls == 2
    assert stages[-3:] == CHECKED + ["citation_recheck"]
    assert r.answer == "Second."
    assert [p.text for p in r.points] == ["Second."]
    assert r.points[0].citations == []
    assert r.citations == []
    assert rechecks(answered) == (False, True, False)


def test_a_rewrite_that_names_only_shown_sources_replaces_the_first_answer(ask_wages):
    llm = InTurnLLM(generation("First.", [NOT_SHOWN]), generation("Second.", [SHOWN]))
    _, answered = ask_wages(llm)
    r = answered.response
    assert r.answer == "Second."
    assert r.points[0].citations == [ProvisionKey(act=SHOWN.act, number=SHOWN.number)]
    assert [(c.act, c.number) for c in r.citations] == [(SHOWN.act, SHOWN.number)]
    assert r.trust_label == "corpus"
    assert rechecks(answered) == (False, True, False)


def test_a_rewrite_that_hallucinates_leaves_the_first_answer(ask_wages):
    llm = InTurnLLM(
        generation("First.", [SHOWN, NOT_SHOWN]), generation("Second.", [GHOST])
    )
    _, answered = ask_wages(llm)
    r = answered.response
    assert llm.calls == 2
    assert r.answer == "First."
    assert [c.number for c in r.points[0].citations] == [SHOWN.number]
    assert [c.number for c in r.citations] == [SHOWN.number]
    assert rechecks(answered) == (False, True, False)


@pytest.mark.parametrize(
    "rewrite",
    [Generation(points=[]), generation("Second.")],
    ids=["no_points", "no_sources"],
)
def test_a_rewrite_without_sources_leaves_a_sourced_first_answer(ask_wages, rewrite):
    llm = InTurnLLM(generation("First.", [SHOWN, NOT_SHOWN]), rewrite)
    _, answered = ask_wages(llm)
    r = answered.response
    assert llm.calls == 2
    assert r.answer == "First."
    assert [p.text for p in r.points] == ["First."]
    assert [c.number for c in r.points[0].citations] == [SHOWN.number]
    assert [c.number for c in r.citations] == [SHOWN.number]
    assert r.trust_label == "corpus"
    assert rechecks(answered) == (False, True, False)


def test_a_rewrite_with_no_points_leaves_even_a_first_answer_without_sources(ask_wages):
    llm = InTurnLLM(generation("First.", [NOT_SHOWN]), Generation(points=[]))
    _, answered = ask_wages(llm)
    assert answered.response.answer == "First."
    assert answered.response.trust_label == "none"
    assert rechecks(answered) == (False, True, False)


def test_a_rewrite_without_sources_replaces_a_first_answer_without_any(ask_wages):
    llm = InTurnLLM(generation("First.", [NOT_SHOWN]), generation("Second."))
    _, answered = ask_wages(llm)
    assert answered.response.answer == "Second."
    assert rechecks(answered) == (False, True, False)


def test_a_web_source_is_kept_over_a_rewrite_that_names_none(make_answerer):
    llm = WebInTurnLLM(
        generation("First.", web_sources=[1, 2]), generation("Second."), score=0.1
    )
    answered = ask(make_answerer(llm, RecordingFallback()))
    r = answered.response
    assert llm.calls == 2
    assert r.answer == "First."
    assert r.points[0].web == [WEB.url]
    assert rechecks(answered) == (None, True, False)


def test_a_hallucination_rewritten_without_sources_keeps_the_rewrite(ask_wages):
    llm = InTurnLLM(generation("First.", [SHOWN, GHOST]), generation("Second."))
    _, answered = ask_wages(llm)
    assert answered.response.answer == "Second."
    assert rechecks(answered) == (True, False, False)


EMPTY = "empty"  # a reply with no Points


class ScriptedChat:
    """Gemini's chat model, for a real GeminiLLM: finds every Query in scope and answered by
    the Provisions, then answers with the given sources in turn. EMPTY among them is an
    answer with no Points, and an exception is raised."""

    def __init__(self, *replies):
        self.replies = list(replies)

    def with_structured_output(self, schema):
        def run(_prompt):
            if schema is ScopeDecision:
                return ScopeDecision(category="in_scope")
            if schema is RelevanceScore:
                return RelevanceScore(score=0.9)
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            if reply == EMPTY:
                return schema.model_validate({"points": []})
            point = {"text": "First.", "provisions": reply, "web_sources": []}
            return schema.model_validate({"points": [point]})

        return RunnableLambda(run)


TIMEOUT = httpx.ReadTimeout("The read operation timed out")
CUT_SHORT = OutputParserException("Invalid json output", llm_output='{"points": [')


def gemini(chat) -> GeminiLLM:
    return GeminiLLM(Gemini("m", chat_factory=lambda name: chat))


@pytest.mark.parametrize("error", [TIMEOUT, CUT_SHORT], ids=["timeout", "cut_short"])
def test_a_rewrite_the_model_fails_to_write_leaves_the_first_answer(ask_wages, error):
    chat = ScriptedChat([SHOWN, NOT_SHOWN], error)
    _, answered = ask_wages(gemini(chat))
    r = answered.response
    assert chat.replies == []  # the rewrite was tried
    assert r.answer == "First."
    assert [c.number for c in r.points[0].citations] == [SHOWN.number]
    assert rechecks(answered) == (False, True, False)


def test_a_failed_rewrite_of_a_hallucination_fails_the_request(ask_wages):
    with pytest.raises(StageFailed) as caught:
        ask_wages(gemini(ScriptedChat([GHOST], TIMEOUT)))
    assert caught.value.stage == "citation_recheck"


def test_an_empty_answer_is_neither_saved_nor_cached(make_answerer, caplog):
    cache, saved = AnswerCache(), []
    answerer = make_answerer(gemini(ScriptedChat(EMPTY, EMPTY)), cache=cache)
    with pytest.raises(StageFailed) as caught:
        ask(answerer, save=saved.append)
    assert caught.value.stage == "generation"
    assert saved == [] and cache.get(QUERY) is None
    assert "AnsweringCallFailed <- NoPoints" in caplog.text


def test_a_hallucination_with_an_empty_rewrite_fails_the_request(ask_wages):
    with pytest.raises(StageFailed) as caught:
        ask_wages(gemini(ScriptedChat([GHOST], EMPTY, EMPTY)))
    assert caught.value.stage == "citation_recheck"


def test_an_empty_rewrite_leaves_a_usable_first_answer(ask_wages):
    _, answered = ask_wages(gemini(ScriptedChat([SHOWN, NOT_SHOWN], EMPTY, EMPTY)))
    assert answered.response.answer == "First."
    assert rechecks(answered) == (False, True, False)


def test_an_error_that_is_not_the_models_fails_the_request(ask_wages):
    bug = RuntimeError("a bug")
    with pytest.raises(StageFailed) as caught:
        ask_wages(InTurnLLM(generation("First.", [NOT_SHOWN]), bug))
    assert caught.value.__cause__ is bug


def test_a_hallucination_rewritten_with_an_unshown_source_keeps_the_rewrite(ask_wages):
    llm = InTurnLLM(
        generation("First.", [GHOST]), generation("Second.", [SHOWN, NOT_SHOWN])
    )
    _, answered = ask_wages(llm)
    r = answered.response
    assert llm.calls == 2
    assert r.answer == "Second."
    assert [c.number for c in r.points[0].citations] == [SHOWN.number]
    assert rechecks(answered) == (True, False, False)


def test_an_answer_left_with_no_source_is_labelled_none_and_not_cached(ask_wages):
    cache = AnswerCache()
    llm = InTurnLLM(generation("Kept.", [NOT_SHOWN]))
    _, answered = ask_wages(llm, cache=cache)
    assert answered.response.answer == "Kept."
    assert answered.response.trust_label == "none"
    assert cache.get(WAGES_QUERY) is None


def test_a_web_only_answer_ties_its_points_to_web_sources(make_answerer):
    llm = WebInTurnLLM(generation("From the web.", web_sources=[1]), score=0.1)
    answered = ask(make_answerer(llm, RecordingFallback()))
    r = answered.response
    assert llm.calls == 1
    assert r.points[0].web == [WEB.url]
    assert r.trust_label == "fallback"
    assert rechecks(answered) == (None, False, False)


def test_a_web_only_answer_naming_an_unlisted_source_is_rewritten(make_answerer):
    llm = WebInTurnLLM(
        generation("First.", web_sources=[2]),
        generation("Second.", web_sources=[1]),
        score=0.1,
    )
    seen, answered = staged(make_answerer(llm, RecordingFallback()))
    assert answered.response.answer == "Second."
    assert answered.response.points[0].web == [WEB.url]
    assert [s.id for s in seen][-2:] == ["generation", "citation_recheck"]
    assert rechecks(answered) == (None, True, False)


def test_a_point_with_no_source_does_not_cause_a_rewrite(ask_wages):
    llm = InTurnLLM(generation("Nothing states this."))
    _, answered = ask_wages(llm)
    assert llm.calls == 1
    assert answered.response.points[0].citations == []
    assert rechecks(answered) == (False, False, False)


def test_a_cannot_answer_message_and_a_refusal_have_no_points(make_answerer):
    for llm in (FakeLLM(score=0.1), AlwaysHallucinatingLLM(), OutOfScopeLLM()):
        r = ask(make_answerer(llm, FakeFallback())).response
        assert r.trust_label == "none"
        assert r.points == []


# ── Cache ──────────────────────────────────────────────────────────────────


class CountingLLM(FakeLLM):
    """Counts scope checks: one per question that reaches the corrective loop."""

    def __init__(self, score=1.0):
        super().__init__(score)
        self.questions = 0

    def classify(self, query, history=()):
        self.questions += 1
        return super().classify(query, history)


def test_a_repeated_query_is_served_from_the_cache_with_no_stages(make_answerer):
    llm = CountingLLM()
    answerer = make_answerer(llm, cache=AnswerCache())
    first = ask(answerer)
    seen, second = staged(answerer, "  can I be DEPRIVED of   personal liberty? ")
    assert second.response == first.response
    assert seen == []
    assert llm.questions == 1


def test_a_different_query_is_not_served_from_the_cache(make_answerer):
    llm = CountingLLM()
    answerer = make_answerer(llm, cache=AnswerCache())
    ask(answerer)
    ask(answerer, "What is the punishment for murder?")
    assert llm.questions == 2


def test_a_cannot_answer_message_is_not_cached(make_answerer):
    llm = CountingLLM(score=0.0)  # the Fallback finds nothing
    answerer = make_answerer(llm, FakeFallback(), cache=AnswerCache())
    assert ask(answerer).response.trust_label == "none"
    ask(answerer)
    assert llm.questions == 2


def test_a_refusal_is_cached(make_answerer):
    class CountingOutOfScope(OutOfScopeLLM):
        questions = 0

        def classify(self, query, history=()):
            self.questions += 1
            return super().classify(query, history)

    llm = CountingOutOfScope()
    answerer = make_answerer(llm, cache=AnswerCache())
    first = ask(answerer, "What is the US tax code?").response
    assert first.response_type == "refusal"
    assert ask(answerer, "What is the US tax code?").response == first
    assert llm.questions == 1


def test_no_cache_means_every_question_runs(make_answerer):
    llm = CountingLLM()
    answerer = make_answerer(llm)
    ask(answerer)
    ask(answerer)
    assert llm.questions == 2


def test_a_cache_hit_has_no_decisions_to_report(make_answerer):
    answerer = make_answerer(FakeLLM(score=0.9), cache=AnswerCache())
    ask(answerer)
    d = ask(answerer).decisions
    assert (d.grader_score, d.verdict, d.fallback_sources) == (None, None, None)


# ── Cancellation ───────────────────────────────────────────────────────────


def test_a_cancel_set_before_the_first_stage_stops_the_work_at_once(make_answerer):
    llm = CountingLLM()
    cancel = threading.Event()
    cancel.set()
    seen = []
    with pytest.raises(Cancelled):
        ask(make_answerer(llm), cancel=cancel, on_stage=seen.append)
    assert seen == [] and llm.questions == 0


def test_a_cancel_is_noticed_at_the_next_stage_boundary(make_answerer, overlap):
    cancel = threading.Event()
    llm = FakeLLM(score=0.9)
    seen = []

    def on_stage(stage):
        seen.append(stage.id)
        if stage.id == "retrieval":
            cancel.set()

    with pytest.raises(Cancelled):
        ask(make_answerer(llm), cancel=cancel, on_stage=on_stage)
    assert seen == ["scope_check", "retrieval"]  # grading never started
    if not overlap:  # a call that was started ahead is not taken back
        assert llm.seen == []  # nothing was generated


def test_a_cancel_during_the_fallback_stage_is_not_swallowed(make_answerer, overlap):
    cancel, seen = threading.Event(), []

    class CancellingFallback:
        def search(self, query):
            cancel.set()  # the client leaves while the web search runs
            raise RuntimeError("provider down")  # the pipeline degrades past this

    llm = FakeLLM(score=0.5)
    with pytest.raises(Cancelled):
        ask(
            make_answerer(llm, CancellingFallback()),
            cancel=cancel,
            on_stage=lambda s: seen.append(s.id),
        )
    assert seen[-1] == "fallback"  # the generation Stage never started
    if not overlap:
        assert llm.seen == []


def test_a_cancel_that_arrives_when_the_answer_is_done_still_returns_it(make_answerer):
    cancel = threading.Event()
    answered = ask(
        make_answerer(FakeLLM(score=0.9)),
        cancel=cancel,
        on_stage=lambda s: s.id == "citation_check" and cancel.set(),
    )
    assert answered.response.citations  # no Stage followed, so nothing to cancel


# ── Failures ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("llm", "stage"),
    [
        (ScopeFailsLLM(), "scope_check"),
        (BrokenLLM(), "grading"),
        (GenerationFailsLLM(score=0.9), "generation"),
    ],
)
def test_a_failure_raises_one_typed_error_naming_the_stage(make_answerer, llm, stage):
    with pytest.raises(StageFailed) as caught:
        ask(make_answerer(llm))
    assert caught.value.stage == stage


def test_a_failed_answer_is_not_cached(make_answerer):
    cache = AnswerCache()
    with pytest.raises(StageFailed):
        ask(make_answerer(GenerationFailsLLM(score=0.9), cache=cache))
    assert cache.get(QUERY) is None


# ── What an answer searched for ────────────────────────────────────────────

FOLLOW_UP = "What about that?"
STANDALONE = "Punishment for murder"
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


class FollowUpLLM(FakeLLM):
    def standalone_law_query(self, query, history):
        return STANDALONE


def numbers(provisions) -> set[str]:
    return {p.number for p in provisions}


def test_an_answered_follow_up_reports_its_rewrite_and_the_provisions_for_it(
    make_answerer,
):
    report = ask(make_answerer(FollowUpLLM()), FOLLOW_UP, history=EARLIER).report
    assert (report.search_query, report.rewrite_failed) == (STANDALONE, False)
    assert report.provisions[0].number == IPC_302.number  # found for the rewrite
    assert numbers(report.provisions) == {ART_21.number, IPC_302.number}


def test_without_history_the_search_query_is_the_query(make_answerer):
    report = ask(make_answerer(FakeLLM())).report
    assert (report.search_query, report.rewrite_failed) == (QUERY, False)
    assert report.provisions


def test_provisions_are_reported_though_an_incorrect_verdict_drops_them(make_answerer):
    answered = ask(make_answerer(FakeLLM(score=0.1), RecordingFallback()))
    assert answered.response.citations == []  # none reached generation
    assert numbers(answered.report.provisions) == {ART_21.number, IPC_302.number}


def test_plain_rag_reports_its_search_too(make_answerer):
    report = ask(make_answerer(FakeLLM(), crag=False)).report
    assert report.search_query == QUERY and report.provisions


@pytest.mark.parametrize(
    ("rewrite", "failed"), [(RuntimeError("gemini 503"), True), ("  ", False)]
)
def test_only_a_rewrite_call_that_errors_is_reported_as_failed(
    make_answerer, rewrite, failed
):
    class NoRewriteLLM(FakeLLM):
        def standalone_law_query(self, query, history):
            if isinstance(rewrite, Exception):
                raise rewrite
            return rewrite

    report = ask(make_answerer(NoRewriteLLM()), FOLLOW_UP, history=EARLIER).report
    assert (report.search_query, report.rewrite_failed) == (FOLLOW_UP, failed)
    assert report.provisions


def test_a_failure_after_retrieval_still_carries_the_report(make_answerer):
    class FailsToWrite(GenerationFailsLLM):
        def standalone_law_query(self, query, history):
            return STANDALONE

    with pytest.raises(StageFailed) as caught:
        ask(make_answerer(FailsToWrite(score=0.9)), FOLLOW_UP, history=EARLIER)
    report = caught.value.report
    assert (report.search_query, report.rewrite_failed) == (STANDALONE, False)
    assert numbers(report.provisions) == {ART_21.number, IPC_302.number}


def test_a_scope_check_refusal_searched_for_nothing(make_answerer):
    report = ask(make_answerer(OutOfScopeLLM()), history=EARLIER).report
    assert (report.search_query, report.provisions) == (None, None)


def test_a_cache_hit_has_no_report(make_answerer):
    answerer = make_answerer(FakeLLM(), cache=AnswerCache())
    assert ask(answerer).report
    assert ask(answerer).report is None


# ── What saving, caching and leaving do to each other ──────────────────────


def cannot_save(_response):
    raise RuntimeError("database down")


def test_a_cancel_during_the_follow_up_rewrite_is_not_swallowed(make_answerer):
    cancel, rewriting, seen = threading.Event(), threading.Event(), []

    def on_stage(stage):
        seen.append(stage.id)
        if stage.id == "follow_up":
            rewriting.set()

    class LeavesWhileRewriting(FakeLLM):
        def standalone_law_query(self, *args):
            assert rewriting.wait(timeout=5)
            cancel.set()
            raise RuntimeError("provider down")

    with pytest.raises(Cancelled):
        ask(
            make_answerer(LeavesWhileRewriting()),
            FOLLOW_UP,
            history=EARLIER,
            cancel=cancel,
            on_stage=on_stage,
        )
    assert seen == ["scope_check", "follow_up"]


def test_a_cached_answer_is_saved_and_a_failed_save_fails_it(make_answerer):
    answerer = make_answerer(FakeLLM(), cache=AnswerCache())
    first, saved = ask(answerer).response, []
    assert ask(answerer, save=saved.append).response == first
    assert saved == [first]
    with pytest.raises(StageFailed) as caught:
        ask(answerer, save=cannot_save)
    assert (caught.value.stage, caught.value.report) == (None, None)


def test_an_answer_that_could_not_be_saved_is_still_cached(make_answerer):
    cache = AnswerCache()
    with pytest.raises(StageFailed) as caught:
        ask(make_answerer(FakeLLM(), cache=cache), save=cannot_save)
    assert caught.value.stage == "citation_check"
    assert caught.value.report.provisions
    assert cache.get(QUERY) is not None


def test_only_the_last_turns_reach_the_model(make_answerer):
    got = []

    class Listening(FollowUpLLM):
        def classify(self, query, history=()):
            got.extend(t.query for t in history)
            return super().classify(query, history)

    turns = [
        LawTurn(query=str(n), response=EARLIER[0].response)
        for n in range(HISTORY_TURNS + 2)
    ]
    ask(make_answerer(Listening()), history=turns)
    assert got == [str(n) for n in range(2, HISTORY_TURNS + 2)]


# ── What a failure leaves in the log ───────────────────────────────────────


class QuotingLLM(FakeLLM):
    """Fails in the one method named, with an error that quotes the Query, as a parsing error
    quotes the model's reply."""

    def __init__(self, *, score, fails):
        super().__init__(score)
        self.fails = fails

    def _fail_if(self, method):
        if method == self.fails:
            raise ValueError(f"cannot parse: {QUERY}")

    def classify(self, query, history=()):
        self._fail_if("classify")
        return super().classify(query, history)

    def standalone_law_query(self, query, history):
        self._fail_if("standalone_law_query")
        return query

    def grade(self, query, provisions):
        self._fail_if("grade")
        return super().grade(query, provisions)

    def rewrite(self, query):
        self._fail_if("rewrite")
        return super().rewrite(query)

    def generate(self, *args, **kwargs):
        self._fail_if("generate")
        return super().generate(*args, **kwargs)


@pytest.mark.parametrize(
    ("fails", "stage"),
    [("classify", "scope_check"), ("grade", "grading"), ("generate", "generation")],
)
def test_a_failed_stage_is_logged_without_what_its_error_quotes(
    make_answerer, caplog, fails, stage
):
    with pytest.raises(StageFailed):
        ask(make_answerer(QuotingLLM(score=0.9, fails=fails)))
    assert QUERY not in caplog.text
    assert f"answering failed in stage {stage}: ValueError at " in caplog.text


@pytest.mark.parametrize(
    ("fails", "history", "logged"),
    [
        ("standalone_law_query", EARLIER, "follow-up rewrite failed"),
        ("rewrite", (), "web Fallback failed"),
    ],
)
def test_a_failure_the_answer_survives_is_logged_without_what_it_quotes(
    make_answerer, caplog, fails, history, logged
):
    answered = ask(make_answerer(QuotingLLM(score=0.5, fails=fails)), history=history)
    assert answered.response.answer
    assert QUERY not in caplog.text
    assert f"{logged}: ValueError at " in caplog.text
