"""The Law pipeline: the scope check, the Follow-up rewrite and the order of the shared steps
(shared.py) for a Query in a Law conversation."""

from collections.abc import Sequence

from ..core.language import Language, detect_language
from ..core.llm import LLM, Generation
from ..core.models import AskResponse, FallbackSource, LawTurn, Provision
from ..law.corpus import Corpus
from .citation_check import check_citations
from .fallback import WebFallback
from .shared import (
    CANNOT_ANSWER_RELIABLY,
    CORRECT_THRESHOLD,
    INCORRECT_THRESHOLD,
    TOP_K,
    Cancelled,
    Decisions,
    SearchReport,
    StageCallback,
    Verdict,
    consult_corpus,
    generate_checked,
    refusal,
    retrieve,
    rewrite_follow_up,
    trust_label,
    verdict_for,
    with_superseding,
)

__all__ = [
    "CORRECT_THRESHOLD",
    "INCORRECT_THRESHOLD",
    "TOP_K",
    "Cancelled",
    "Decisions",
    "Verdict",
    "answer_query",
    "retrieve",
    "standalone_or_original",
    "verdict_for",
]

CANNOT_ANSWER_NO_SOURCES: dict[Language, str] = {
    "en": (
        "LegalLens cannot answer this question: the Corpus does not cover it and the web "
        "search could not supply reliable sources. Please try rephrasing your question."
    ),
    "hi": (
        "LegalLens इस प्रश्न का उत्तर नहीं दे सकता: Corpus में यह विषय नहीं है और वेब खोज से "
        "भरोसेमंद स्रोत नहीं मिले। कृपया अपना प्रश्न दूसरे शब्दों में पूछें।"
    ),
}

DEFAULT_REFUSAL_REASON: dict[Language, str] = {
    "en": "LegalLens only explains Indian law and cannot advise on personal decisions.",
    "hi": "LegalLens केवल भारतीय कानून समझाता है और निजी फैसलों पर सलाह नहीं दे सकता।",
}


def standalone_or_original(
    query: str,
    history: Sequence[LawTurn],
    language: Language,
    *,
    llm: LLM,
    report: SearchReport | None = None,
) -> str:
    """The Follow-up rewritten to stand on its own, or the Query as asked. `report`, if
    given, is told when the rewrite call errored."""

    def rewrite() -> str:
        try:
            return llm.standalone_law_query(query, history, language)
        except Exception:
            if report:
                report.rewrite_failed = True
            raise

    return rewrite_follow_up(query, rewrite, private=False)


def _answer(
    query: str,
    provisions: list[Provision],
    sources: list[FallbackSource],
    *,
    corpus: Corpus,
    llm: LLM,
    language: Language,
    history: Sequence[LawTurn],
    stage: StageCallback,
    decisions: Decisions,
) -> AskResponse:
    """Generate, verifying Citations against the Corpus. A Fallback-only answer has none to
    verify: web sources are listed, never cited as Provisions."""

    def checked(gen: Generation):
        result = check_citations(gen.citations, corpus=corpus)
        return result.all_valid, result.valid

    done = generate_checked(
        lambda: llm.generate(
            query, provisions, sources, language=language, history=history
        ),
        checked if provisions else None,
        stage=stage,
        decisions=decisions,
    )
    if done is None:
        return refusal(CANNOT_ANSWER_RELIABLY, language)
    gen, valid = done
    citations = with_superseding(valid or [], corpus)
    return AskResponse(
        answer=gen.answer,
        answer_language=language,
        trust_label=trust_label(citations=citations, sources=sources),
        citations=citations,
        fallback_sources=sources,
    )


def answer_query(
    query: str,
    *,
    history: Sequence[LawTurn] = (),
    corpus: Corpus,
    llm: LLM,
    fallback: WebFallback,
    crag: bool = True,
    on_stage: StageCallback | None = None,
    decisions: Decisions,
    report: SearchReport,
) -> AskResponse:
    """Corrective RAG (ADR 0001); with crag=False, the plain-RAG baseline.

    `decisions` is filled in as the pipeline decides (the Grader's score and Verdict, how many
    Fallback sources came back, whether a Citation forced a rewrite or blocked the answer).
    `report` is filled in likewise with what was searched for and retrieved.

    Out-of-scope queries are refused first, before any retrieval. The Grader scores retrieved Chunks into a Verdict. Correct: answer from Chunks.
    Ambiguous: Chunks plus Fallback results. Incorrect: Fallback results only. A
    Fallback failure degrades to a Corpus-only answer (ambiguous) or an explicit
    "cannot answer" (incorrect).

    `history` is the earlier turns of the Query's Conversation, oldest first. With any, the
    Query is a Follow-up: the scope check reads it with them, and a standalone rewrite of it
    drives retrieval, the Grader and the Fallback. Generation gets the Query as asked,
    alongside the history.
    """
    stage = on_stage or (lambda _id: None)
    language = detect_language(query)
    stage("scope_check")
    scope = llm.classify(query, history)
    if scope.category != "in_scope":
        reason = scope.reason or DEFAULT_REFUSAL_REASON[language]
        return AskResponse(
            response_type="refusal",
            answer=reason,
            answer_language=language,
            trust_label="none",
            citations=[],
            fallback_sources=[],
            refusal_reason=reason,
            # Asked as it stands, so there is no stock one to stand in for it.
            suggested_reformulation=scope.suggested_reformulation.strip() or None,
        )

    search_query = query  # what is searched for and graded
    if history:
        stage("follow_up")
        search_query = standalone_or_original(
            query, history, language, llm=llm, report=report
        )
    report.search_query = search_query

    if crag:
        provisions, sources = consult_corpus(
            search_query,
            web_query=search_query,
            corpus=corpus,
            llm=llm,
            fallback=fallback,
            stage=stage,
            decisions=decisions,
            private=False,
            report=report,
        )
        if decisions.verdict == "incorrect" and not sources:
            return refusal(CANNOT_ANSWER_NO_SOURCES, language)
    else:
        stage("retrieval")
        provisions, sources = retrieve(search_query, corpus), []
        report.provisions = provisions
    return _answer(
        query,
        provisions,
        sources,
        corpus=corpus,
        llm=llm,
        language=language,
        history=history,
        stage=stage,
        decisions=decisions,
    )
