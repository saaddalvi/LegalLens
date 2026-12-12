import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from .citation_check import check_citations
from .core.language import Language, detect_language
from .core.llm import LLM
from .core.models import (
    AskResponse,
    Citation,
    FallbackSource,
    LawTurn,
    Provision,
    TrustLabel,
)
from .corpus import Corpus
from .fallback import WebFallback
from .refs import find_references, split_refs

TOP_K = 10  # the evaluation found expected Provisions ranked 6th-10th by the embeddings

# Verdict thresholds on the Grader's relevance score (recorded in ADR 0004).
CORRECT_THRESHOLD = 0.7
INCORRECT_THRESHOLD = 0.3

Verdict = Literal["correct", "ambiguous", "incorrect"]

CANNOT_ANSWER_RELIABLY: dict[Language, str] = {
    "en": (
        "LegalLens cannot answer reliably: it could not confirm this answer's citations "
        "against the Corpus. Please try rephrasing your question."
    ),
    "hi": (
        "LegalLens भरोसेमंद उत्तर नहीं दे सकता: यह उत्तर के उद्धरणों की पुष्टि Corpus से "
        "नहीं कर सका। कृपया अपना प्रश्न दूसरे शब्दों में पूछें।"
    ),
}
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

StageCallback = Callable[[str], None]


@dataclass
class Decisions:
    """What the corrective loop decided on the way to an answer. None means the decision
    was never reached (no Grader in plain RAG, no Fallback after a Correct verdict)."""

    grader_score: float | None = None
    # In a Contract conversation: the Grader's score for the Contract's Clauses.
    clause_score: float | None = None
    verdict: Verdict | None = None
    fallback_sources: int | None = None  # how many sources the Fallback returned
    # Whether the first generation cited a Provision missing from the Corpus and so needed a
    # rewrite; None when no generation with Provisions was checked.
    citation_recheck: bool | None = None
    # The rewrite was still unverified, so the answer was blocked.
    citation_blocked: bool = False


log = logging.getLogger(__name__)


class Cancelled(Exception):
    """The reader left: stop at the next Stage boundary. Error handling must let it through."""


def verdict_for(score: float) -> Verdict:
    if score >= CORRECT_THRESHOLD:
        return "correct"
    if score <= INCORRECT_THRESHOLD:
        return "incorrect"
    return "ambiguous"


def refusal(message: dict[Language, str], language: Language) -> AskResponse:
    """A "cannot answer" message: no source supports it, so its Trust label is "none"."""
    return AskResponse(
        answer=message[language],
        answer_language=language,
        trust_label="none",
        citations=[],
        fallback_sources=[],
    )


def retrieve(query: str, corpus: Corpus) -> list[Provision]:
    """Chunks for a Query: Provisions it names, then matches without a Superseding provision, then the superseded ones.

    A repealed Provision brings along its Superseding provision so the answer can point
    to current law. Search matches that have a Superseding provision rank behind those that do not.
    """
    named = [p for ref in find_references(query) if (p := corpus.get(*ref))]
    found = [
        p for p in corpus.search(query, TOP_K) if (p.act, p.number) not in _ids(named)
    ]
    found.sort(key=lambda p: bool(p.superseded_by))  # stable: keeps similarity order
    chunks = named + found
    for p in list(chunks):
        for ref in split_refs(p.superseded_by):
            if ref not in _ids(chunks) and (current := corpus.get(*ref)):
                chunks.append(current)
    return chunks


def _ids(provisions: list[Provision]) -> set[tuple[str, str]]:
    return {(p.act, p.number) for p in provisions}


def with_superseding(citations: list[Citation], corpus: Corpus) -> list[Citation]:
    """Add the current Provision for every cited repealed one, so users see its text."""
    out = list(citations)
    cited = {(c.act, c.number) for c in citations}
    for c in citations:
        for ref in split_refs(c.superseded_by):
            if ref not in cited and (current := corpus.get(*ref)):
                cited.add(ref)
                out.append(Citation(**current.model_dump()))
    return out


def search_fallback(
    query: str, *, llm: LLM, fallback: WebFallback
) -> list[FallbackSource]:
    """Rewrite the Query and run the Fallback; any provider failure yields no sources."""
    try:
        return fallback.search(llm.rewrite(query))
    except Cancelled:
        raise
    except Exception:
        log.exception("web Fallback failed")
        return []


def standalone_or_original(
    query: str, history: Sequence[LawTurn], language: Language, *, llm: LLM
) -> str:
    """The Follow-up rewritten to stand on its own, or the Query as asked when the
    rewrite fails: a vaguer search is better than no answer."""
    try:
        rewritten = llm.standalone_law_query(query, history, language)
    except Cancelled:
        raise
    except Exception:
        log.exception("follow-up rewrite failed")
        return query
    return rewritten.strip() or query


def _answer(
    query: str,
    provisions: list[Provision],
    sources: list[FallbackSource],
    *,
    corpus: Corpus,
    llm: LLM,
    trust_label: TrustLabel,
    language: Language,
    history: Sequence[LawTurn],
    on_stage: StageCallback | None = None,
    decisions: Decisions,
) -> AskResponse:
    """Generate, verifying Citations against the Corpus (one regeneration, then block)."""
    stage = on_stage or (lambda _id: None)
    if not provisions:
        # Fallback-only answer: web sources are listed, never cited as Provisions.
        stage("generation")
        gen = llm.generate(
            query, provisions, sources, language=language, history=history
        )
        return AskResponse(
            answer=gen.answer,
            answer_language=language,
            trust_label=trust_label,
            citations=[],
            fallback_sources=sources,
        )
    stage("generation")
    gen = llm.generate(
            query, provisions, sources, language=language, history=history
        )
    stage("citation_check")
    result = check_citations(gen.citations, corpus=corpus)
    decisions.citation_recheck = not result.all_valid
    if not result.all_valid:
        stage("citation_recheck")
        gen = llm.generate(
            query, provisions, sources, language=language, history=history
        )
        result = check_citations(gen.citations, corpus=corpus)
    if not result.all_valid:
        decisions.citation_blocked = True
        log.warning("answer blocked: a Citation could not be verified after a rewrite")
        return refusal(CANNOT_ANSWER_RELIABLY, language)
    return AskResponse(
        answer=gen.answer,
        answer_language=language,
        trust_label=trust_label,
        citations=with_superseding(result.valid, corpus),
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
) -> AskResponse:
    """Corrective RAG (ADR 0001); with crag=False, the plain-RAG baseline.

    `decisions` is filled in as the pipeline decides (the Grader's score and Verdict, how many
    Fallback sources came back, whether a Citation forced a rewrite or blocked the answer).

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
        search_query = standalone_or_original(query, history, language, llm=llm)

    stage("retrieval")
    provisions = retrieve(search_query, corpus)
    if not crag:
        return _answer(
            query,
            provisions,
            [],
            corpus=corpus,
            llm=llm,
            trust_label="corpus",
            language=language,
            history=history,
            on_stage=on_stage,
            decisions=decisions,
        )

    stage("grading")
    score = llm.grade(search_query, provisions)
    verdict = verdict_for(score)
    decisions.grader_score = round(score, 2)
    decisions.verdict = verdict
    if verdict == "correct":
        return _answer(
            query,
            provisions,
            [],
            corpus=corpus,
            llm=llm,
            trust_label="corpus",
            language=language,
            history=history,
            on_stage=on_stage,
            decisions=decisions,
        )

    stage("fallback")
    sources = search_fallback(search_query, llm=llm, fallback=fallback)
    decisions.fallback_sources = len(sources)
    if verdict == "ambiguous":
        if not sources:
            return _answer(
                query,
                provisions,
                [],
                corpus=corpus,
                llm=llm,
                trust_label="corpus",
                language=language,
                history=history,
                on_stage=on_stage,
                decisions=decisions,
            )
        return _answer(
            query,
            provisions,
            sources,
            corpus=corpus,
            llm=llm,
            trust_label="corpus_and_fallback",
            language=language,
            history=history,
            on_stage=on_stage,
            decisions=decisions,
        )
    if not sources:
        return refusal(CANNOT_ANSWER_NO_SOURCES, language)
    return _answer(
        query,
        [],
        sources,
        corpus=corpus,
        llm=llm,
        trust_label="fallback",
        language=language,
        history=history,
        on_stage=on_stage,
        decisions=decisions,
    )
