"""Answering a follow-up Query in a Contract conversation, beside `Answerer` (answering.py).

A ContractAnswerer takes the same collaborators as an Answerer (Corpus, LLM, WebFallback) plus
the Clauses of the user's Contract, and speaks the same interface: earlier turns and a save
step in, Stages through `on_stage`, cancellation through `cancel`, an `Answered` or a typed
error back, and one request log line. It blocks, as an Answerer does.

The steps: the scope check (extended for Contract conversations), for a Follow-up its rewrite
into a standalone Query, retrieval of the Contract's Clauses and the Grader on them, the
Corpus part (the Fallback included), generation with the last few turns as context, and the
check that each Point's Clauses and other sources were shown. Contract text stays inside this
module's calls to the model and the store: errors are logged by type only, and the Fallback's
web Query is built from the user's own Queries alone (ADR 0006).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from threading import Event
from typing import Protocol

from ..ask.answering import STAGE_LABELS
from ..ask.citation_check import CheckedPoints, check_points
from ..ask.fallback import WebFallback
from ..ask.shared import (
    Answered,
    CheckOutcome,
    Decisions,
    Stage,
    StageCallback,
    consult_corpus,
    generate_checked,
    refusal,
    rewrite_follow_up,
    run,
    trust_label,
    verdict_for,
    with_superseding,
)
from ..core.embeddings import Embedder
from ..core.language import Language, detect_language
from ..core.llm import LLM, ConversationLLM, Generation
from ..core.models import (
    AskResponse,
    ClauseReference,
    ContractAnswer,
    ConversationTurn,
    FallbackSource,
    Point,
    Provision,
)
from ..law.corpus import Corpus
from .brief import clause_number
from .database import ClauseHit

__all__ = ["ContractAnswerer", "ContractStore"]

CLAUSE_PIECES = 5  # Clause pieces fetched by similarity
MAX_CLAUSES = 5  # whole Clauses the model is shown

_NAMED_CLAUSE = re.compile(r"\bclause\s+(\d+(?:\.\d+)*(?:\([a-z]+\))*)", re.IGNORECASE)

STAGE_LABELS_CONTRACT: dict[str, dict[Language, str]] = {
    **{
        k: STAGE_LABELS[k]
        for k in (
            "scope_check",
            "follow_up",
            "retrieval",
            "grading",
            "fallback",
            "generation",
        )
    },
    "clause_retrieval": {
        "en": "Searching your Contract",
        "hi": "आपके Contract में खोज हो रही है",
    },
    "clause_grading": {
        "en": "Checking whether your Contract answers your question",
        "hi": "जाँच हो रही है कि आपका Contract आपके प्रश्न का उत्तर देता है या नहीं",
    },
    "citation_check": {
        "en": "Verifying Clause references and citations",
        "hi": "Clause संदर्भों और उद्धरणों की पुष्टि हो रही है",
    },
    "citation_recheck": {
        "en": "A reference could not be verified; rewriting and rechecking",
        "hi": "एक संदर्भ की पुष्टि नहीं हो सकी; उत्तर दोबारा लिखकर जाँचा जा रहा है",
    },
}

CONTRACT_SILENT: dict[Language, str] = {
    "en": "Your Contract does not address this question.",
    "hi": "आपका Contract इस प्रश्न को संबोधित नहीं करता।",
}
CONTRACT_SILENT_NO_LAW: dict[Language, str] = {
    "en": (
        "Your Contract does not address this question, and LegalLens could not find reliable "
        "law or sources on it either. Please try rephrasing your question."
    ),
    "hi": (
        "आपका Contract इस प्रश्न को संबोधित नहीं करता, और LegalLens को इस पर भरोसेमंद कानून या "
        "स्रोत भी नहीं मिले। कृपया अपना प्रश्न दूसरे शब्दों में पूछें।"
    ),
}
CANNOT_VERIFY_REFERENCE: dict[Language, str] = {
    "en": (
        "LegalLens cannot answer reliably: a reference to the Contract or the law could not "
        "be verified. Please try rephrasing your question."
    ),
    "hi": (
        "LegalLens भरोसेमंद उत्तर नहीं दे सकता: Contract या कानून के एक संदर्भ की पुष्टि नहीं हो "
        "सकी। कृपया अपना प्रश्न दूसरे शब्दों में पूछें।"
    ),
}
PERSONAL_ADVICE_REASON: dict[Language, str] = {
    "en": (
        "LegalLens can explain what your Contract and Indian law say, but it cannot advise "
        "whether to sign, accept or take any other step."
    ),
    "hi": (
        "LegalLens बता सकता है कि आपका Contract और भारतीय कानून क्या कहते हैं, पर यह सलाह नहीं दे "
        "सकता कि आप हस्ताक्षर करें, स्वीकार करें या कोई और कदम उठाएँ।"
    ),
}
UNRELATED_REASON: dict[Language, str] = {
    "en": "That question is not about your Contract or the law that governs it.",
    "hi": "यह प्रश्न आपके Contract या उस पर लागू कानून के बारे में नहीं है।",
}
ASK_POINTER: dict[Language, str] = {
    "en": "For general questions about Indian law, use Ask a question.",
    "hi": "भारतीय कानून के सामान्य प्रश्नों के लिए “Ask a question” पेज का उपयोग करें।",
}
SUGGESTED: dict[Language, str] = {
    "en": "What does my Contract say about this, and what does Indian law provide?",
    "hi": "इस बारे में मेरा Contract क्या कहता है, और भारतीय कानून क्या प्रावधान करता है?",
}


class ContractStore(Protocol):
    """The Clauses of a user's Contract. Every call is scoped to one user's one Contract, so
    nothing of another Contract or another user can come back."""

    def search_clauses(
        self, user_id: str, contract_id: str, vector: list[float], k: int = ...
    ) -> list[ClauseHit]: ...

    def get_clauses(self, user_id: str, contract_id: str) -> dict[str, str]: ...


class _ContractAndLLM(LLM, ConversationLLM, Protocol):
    pass


def _web_query(query: str, history: Sequence[ConversationTurn]) -> str:
    """What the Fallback's web search is made from: the user's own Queries in this Contract
    conversation and nothing else. Answers and the standalone Query can carry Contract text,
    so neither may come in here (ADR 0006)."""
    if not history:
        return query
    earlier = "\n".join(t.query for t in history)
    return (
        f"{query}\n\nAsked earlier in the same conversation, only to show what this "
        f"question refers to:\n{earlier}"
    )


def _as_contract(response: AskResponse, **extra) -> ContractAnswer:
    return ContractAnswer(**response.model_dump(), **extra)


class ContractAnswerer:
    def __init__(
        self,
        *,
        corpus: Corpus,
        llm: _ContractAndLLM,
        fallback: WebFallback,
        store: ContractStore,
        embedder: Embedder,
    ):
        self._corpus, self._llm, self._fallback = corpus, llm, fallback
        self._store, self._embedder = store, embedder

    def answer(
        self,
        user_id: str,
        contract_id: str,
        query: str,
        *,
        endpoint: str,
        history: Sequence[ConversationTurn] = (),
        on_stage: Callable[[Stage], None] | None = None,
        cancel: Event | None = None,
        save: Callable[[ContractAnswer], None] | None = None,
    ) -> Answered:
        """Answer a Query about one of the user's Contracts, writing the request log line
        whatever the outcome.

        `history` is the earlier turns of the Query's Contract conversation, oldest first; only
        the last HISTORY_TURNS are used. `on_stage` hears each Stage as it starts. `cancel`,
        once set, stops the work at the next Stage boundary with `Cancelled`. `save` is given
        the answer unless the work was cancelled. Any other failure, one of `save` included,
        is raised as `StageFailed`; its cause is logged by type only, since it may quote the
        Contract. There is no answer cache: Contract answers are private to the Contract.
        """

        def work(
            history: Sequence[ConversationTurn],
            stage: StageCallback,
            decisions: Decisions,
        ) -> ContractAnswer:
            return self._answer(
                user_id, contract_id, query, list(history), stage, decisions
            )

        return run(
            query,
            work,
            endpoint=endpoint,
            labels=STAGE_LABELS_CONTRACT,
            history=history,
            private=True,
            on_stage=on_stage,
            cancel=cancel,
            save=save,
        )

    def _answer(
        self,
        user_id: str,
        contract_id: str,
        query: str,
        history: list[ConversationTurn],
        stage: StageCallback,
        decisions: Decisions,
    ) -> ContractAnswer:
        llm = self._llm
        language = detect_language(query)

        stage("scope_check")
        scope = llm.classify_contract_query(query, history)
        if scope.category == "personal_advice":
            reason = scope.reason or PERSONAL_ADVICE_REASON[language]
            return self._refused(reason, scope.suggested_reformulation, language)
        if scope.category == "unrelated":
            reason = scope.reason or UNRELATED_REASON[language]
            return self._refused(
                f"{reason} {ASK_POINTER[language]}",
                scope.suggested_reformulation,
                language,
                redirect_to_ask=True,
            )

        # What is searched for and graded: a Follow-up made to stand on its own.
        standalone = query
        if history:
            stage("follow_up")
            standalone = rewrite_follow_up(
                query,
                lambda: llm.standalone_query(query, history, language),
                private=True,
            )

        stage("clause_retrieval")
        all_clauses = self._store.get_clauses(user_id, contract_id)
        if not all_clauses:
            raise LookupError("no such Contract")
        found = self._find_clauses(user_id, contract_id, standalone, all_clauses)

        stage("clause_grading")
        clause_score = llm.grade_clauses(standalone, found)
        decisions.clause_score = round(clause_score, 2)
        # Clauses that do not bear on the Query are not shown to the model at all.
        clauses = found if verdict_for(clause_score) != "incorrect" else []

        provisions, sources = consult_corpus(
            standalone,
            web_query=_web_query(query, history),
            corpus=self._corpus,
            llm=llm,
            fallback=self._fallback,
            stage=stage,
            decisions=decisions,
            private=True,
        )
        if not (clauses or provisions or sources):
            return _as_contract(refusal(CONTRACT_SILENT_NO_LAW, language))
        return self._generate(
            query, clauses, provisions, sources, history, language, stage, decisions
        )

    def _find_clauses(
        self, user_id: str, contract_id: str, query: str, all_clauses: dict[str, str]
    ) -> list[ClauseReference]:
        """The Clauses the Query names ("clause 7.2"), then those closest to it."""
        vector = self._embedder.embed([query], is_query=True)[0]
        hits = self._store.search_clauses(user_id, contract_id, vector, CLAUSE_PIECES)
        numbers = [m for m in _NAMED_CLAUSE.findall(query) if m in all_clauses]
        numbers += [h.number for h in hits]
        ordered = list(dict.fromkeys(numbers))[:MAX_CLAUSES]
        return [ClauseReference(number=n, text=all_clauses[n]) for n in ordered]

    def _generate(
        self,
        query: str,
        clauses: list[ClauseReference],
        provisions: list[Provision],
        sources: list[FallbackSource],
        history: list[ConversationTurn],
        language: Language,
        stage: StageCallback,
        decisions: Decisions,
    ) -> ContractAnswer:
        """Generate, checking that each Point's Clauses and other sources were shown to the
        model."""

        def generate() -> Generation:
            return self._llm.generate_contract_answer(
                query, clauses, provisions, sources, history, language
            )

        def checked(gen: Generation) -> tuple[CheckOutcome, CheckedPoints]:
            # Only a Clause the model was shown can be quoted: a made-up number, a real Clause
            # the Grader set aside, and any number when no Clause was shown all fail the check.
            # Provisions named when none was shown are discarded without failing it.
            result = check_points(
                gen.points,
                corpus=self._corpus,
                provisions=provisions,
                sources=sources,
            )
            shown = {c.number for c in clauses}
            points, unshown_clause = [], False
            for draft, point in zip(gen.points, result.points, strict=True):
                numbers = dict.fromkeys(clause_number(n) for n in draft.clause_numbers)
                kept = [n for n in numbers if n in shown]
                unshown_clause = unshown_clause or len(kept) < len(numbers)
                points.append(point.model_copy(update={"clauses": kept}))
            result = result.model_copy(update={"points": points})
            if unshown_clause or result.hallucinated:
                return "failed", result
            return "unshown" if result.unshown else "ok", result

        done = generate_checked(generate, checked, stage=stage, decisions=decisions)
        if done is None:
            return _as_contract(refusal(CANNOT_VERIFY_REFERENCE, language))
        _, result = done
        points = result.points
        if not clauses:
            points = [Point(text=CONTRACT_SILENT[language]), *points]
        quotable = {c.number: c for c in clauses}
        refs = [
            quotable[n] for n in dict.fromkeys(n for p in points for n in p.clauses)
        ]
        citations = with_superseding(result.citations, self._corpus)
        return ContractAnswer(
            answer="\n\n".join(p.text for p in points),
            answer_language=language,
            # A Clause counts only if it is quoted.
            trust_label=trust_label(
                citations=citations,
                sources=sources,
                own="contract" if refs else None,
            ),
            citations=citations,
            fallback_sources=sources,
            clause_references=refs,
            points=points,
        )

    @staticmethod
    def _refused(
        reason: str,
        suggestion: str,
        language: Language,
        *,
        redirect_to_ask: bool = False,
    ) -> ContractAnswer:
        return ContractAnswer(
            response_type="refusal",
            answer=reason,
            answer_language=language,
            trust_label="none",
            citations=[],
            fallback_sources=[],
            refusal_reason=reason,
            suggested_reformulation=suggestion or SUGGESTED[language],
            redirect_to_ask=redirect_to_ask,
        )
