"""The Law pipeline: how one Query of a Law conversation is answered, from the scope check to
the checked answer. `Pipeline.answer` reads in the order the Stages run.

Only the Answerer (answering.py) makes a Pipeline. It surrounds one with what is not part of the
answer: the cache, the Stage labels, cancellation, the request log line and saving. Everything
here blocks.

Most of the time goes on waiting for the model's service, whatever a call asks of it. So a
Pipeline can overlap its calls: each starts as soon as what it needs is known, before it is
certain to be wanted. What is asked, and what is made of the replies, is the same either way.
"""

import logging
from collections.abc import Callable, Sequence
from concurrent.futures import Future
from dataclasses import dataclass
from functools import cache
from threading import Event, Thread

from ..core.errors import error_summary
from ..core.language import Language, detect_language
from ..core.llm import LLM, AnsweringCallFailed, Generation, ScopeDecision
from ..core.models import (
    AskResponse,
    Citation,
    FallbackSource,
    LawTurn,
    Provision,
    TrustLabel,
)
from ..law.corpus import Corpus
from ..law.refs import split_refs
from .citation_check import CheckedPoints, check_points
from .fallback import WebFallback
from .retrieval import Verdict, retrieve, verdict_for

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

log = logging.getLogger(__name__)


@dataclass
class Decisions:
    """What the corrective loop decided on the way to an answer. None means the decision
    was never reached (no Grader in plain RAG, no Fallback after a Correct verdict)."""

    grader_score: float | None = None
    verdict: Verdict | None = None
    fallback_sources: int | None = None  # how many sources the Fallback returned
    # Whether the first generation failed the check (a Citation missing from the Corpus) and so
    # needed a rewrite; None when no generation was checked, or it had no Provision to check.
    citation_recheck: bool | None = None
    # Whether the first generation passed but for a source the model was not shown, and so was
    # rewritten. Counted apart: such a source is not a Hallucinated citation.
    unshown_recheck: bool | None = None
    # The rewrite was still unverified, so the answer was blocked.
    citation_blocked: bool = False


@dataclass
class SearchReport:
    """What answering searched for and found, filled in as it goes, for callers that measure
    it. None means that point was never reached. It holds Query text, so it is never logged."""

    search_query: str | None = None  # what was searched for and graded
    # Everything retrieval returned, before the Verdict drops any.
    provisions: list[Provision] | None = None
    rewrite_failed: bool = False  # the Follow-up rewrite call errored


class Cancelled(Exception):
    """The reader left: stop at the next Stage boundary. Error handling must let it through."""


class Pipeline:
    """Answers one Query by Corrective RAG (ADR 0001), or by plain RAG with crag=False.

    `history` is the earlier turns of the Query's Conversation, oldest first. With any, the
    Query is a Follow-up.
    `stage` is called with each Stage's id as it starts, and may raise `Cancelled`. So no Stage
    is named inside a `try` that carries on after an error.
    `decisions` and `report` are filled in as the work goes, so that they hold what was known
    when it is cut short.

    With `overlap`, the scope check, a Follow-up's rewrite and retrieval, and then the Grader
    and an answer from the Provisions alone, run at the same time. It costs calls whose result
    is not used: a refusal may have been searched for, graded and answered, and an answer is
    thrown away when web sources are added to it. Nothing is sent to the web ahead of the Verdict.
    Only the thread that calls `answer` names a Stage or fills in `decisions` and `report`, in
    the same order as without `overlap`.
    """

    def __init__(
        self,
        query: str,
        *,
        history: Sequence[LawTurn],
        corpus: Corpus,
        llm: LLM,
        fallback: WebFallback,
        crag: bool,
        overlap: bool,
        stage: StageCallback,
        decisions: Decisions,
        report: SearchReport,
    ):
        self._query, self._history = query, history
        self._corpus, self._llm, self._fallback = corpus, llm, fallback
        self._crag = crag
        self._overlap = overlap
        self._over = Event()  # set once no more calls are wanted
        self._stage = stage
        self._decisions, self._report = decisions, report
        self._language = detect_language(query)

    def answer(self) -> AskResponse:
        """The answer, a refusal of an Out-of-scope query, or a "cannot answer" message.

        A Follow-up's standalone rewrite drives retrieval, the Grader and the Fallback.
        Generation gets the Query as asked, alongside the history.
        """
        try:
            return self._answer()
        finally:
            self._over.set()

    def _answer(self) -> AskResponse:
        self._stage("scope_check")
        scope_check = self._begin(
            lambda: self._llm.classify(self._query, self._history)
        )
        rewrite = self._begin(self._standalone_query)
        search = self._begin(
            lambda rewritten: retrieve(rewritten or self._query, self._corpus), rewrite
        )
        grading = self._begin(
            lambda rewritten, found: (
                self._llm.grade(rewritten or self._query, found) if self._crag else None
            ),
            rewrite,
            search,
        )
        from_corpus = self._begin(lambda found: self._generate(found, []), search)

        scope = scope_check()
        if scope.category != "in_scope":
            return self._refuse(scope)

        search_query = self._query  # what is searched for and graded
        if self._history:
            self._stage("follow_up")
            rewritten = rewrite()
            self._report.rewrite_failed = rewritten is None
            search_query = rewritten or self._query
        self._report.search_query = search_query

        provisions, sources = self._consult_corpus(search_query, search, grading)
        if self._decisions.verdict == "incorrect" and not sources:
            return refusal(CANNOT_ANSWER_NO_SOURCES, self._language)
        return self._answer_from(provisions, sources, from_corpus)

    def _begin[T](self, call: Callable[..., T], *needs: Callable[[], object]):
        """A function giving the result of `call`, or raising its error. `call` is made once,
        with the results of `needs`: on a thread of its own as soon as it has them when calls
        overlap, and otherwise when its result is first asked for."""
        if not self._overlap:
            return cache(lambda: call(*(need() for need in needs)))
        result: Future[T] = Future()

        def run() -> None:
            try:
                given = [need() for need in needs]
                if self._over.is_set():
                    raise Cancelled()  # nobody is left to ask for the result
                result.set_result(call(*given))
            except BaseException as exc:  # noqa: BLE001 (raised where the result is asked for)
                result.set_exception(exc)

        # Daemon threads, not a pool: a call nobody is waiting for must not hold up the answer,
        # or the server when it stops.
        Thread(target=run, daemon=True).start()
        return result.result

    def _refuse(self, scope: ScopeDecision) -> AskResponse:
        reason = scope.reason or DEFAULT_REFUSAL_REASON[self._language]
        return AskResponse(
            response_type="refusal",
            answer=reason,
            answer_language=self._language,
            trust_label="none",
            citations=[],
            fallback_sources=[],
            refusal_reason=reason,
            # Asked as it stands, so there is no stock one to stand in for it.
            suggested_reformulation=scope.suggested_reformulation.strip() or None,
        )

    def _standalone_query(self) -> str | None:
        """The Follow-up rewritten to stand on its own, or the Query when it is not a Follow-up.
        None when the rewrite fails, and the Query is then searched for as asked: a vaguer
        search is better than no answer."""
        if not self._history:
            return self._query
        try:
            rewritten = self._llm.standalone_law_query(self._query, self._history)
        except Exception as exc:  # noqa: BLE001
            log.error("follow-up rewrite failed: %s", error_summary(exc))
            return None
        return rewritten.strip() or self._query

    def _consult_corpus(
        self,
        search_query: str,
        search: Callable[[], list[Provision]],
        grading: Callable[[], float],
    ) -> tuple[list[Provision], list[FallbackSource]]:
        """The Provisions and web sources to answer from, by the Grader's Verdict (ADR 0001).

        Correct: the Chunks. Ambiguous: the Chunks plus Fallback results. Incorrect: Fallback
        results only. Plain RAG: the Chunks, ungraded. `search_query` is what `search` retrieves
        for and `grading` scores, and what the Fallback is given: nothing else reaches the web.
        """
        self._stage("retrieval")
        provisions = search()
        self._report.provisions = provisions
        if not self._crag:
            return provisions, []
        self._stage("grading")
        score = grading()
        verdict = verdict_for(score)
        self._decisions.grader_score = round(score, 2)
        self._decisions.verdict = verdict
        if verdict == "correct":
            return provisions, []
        self._stage("fallback")
        sources = self._search_web(search_query)
        self._decisions.fallback_sources = len(sources)
        return ([] if verdict == "incorrect" else provisions), sources

    def _search_web(self, search_query: str) -> list[FallbackSource]:
        """Rewrite the Query and run the Fallback; any provider failure yields no sources."""
        try:
            return self._fallback.search(self._llm.rewrite(search_query))
        except Exception as exc:  # noqa: BLE001 (any provider failure)
            log.error("web Fallback failed: %s", error_summary(exc))
            return []

    def _answer_from(
        self,
        provisions: list[Provision],
        sources: list[FallbackSource],
        from_corpus: Callable[[], Generation],
    ) -> AskResponse:
        done = self._generate_checked(provisions, sources, from_corpus)
        if done is None:
            return refusal(CANNOT_ANSWER_RELIABLY, self._language)
        gen, checked = done
        citations = with_superseding(checked.citations, self._corpus)
        return AskResponse(
            answer=gen.answer,
            answer_language=self._language,
            trust_label=trust_label(citations=citations, sources=sources),
            citations=citations,
            fallback_sources=sources,
            points=checked.points,
        )

    def _generate(
        self, provisions: list[Provision], sources: list[FallbackSource]
    ) -> Generation:
        return self._llm.generate(
            self._query,
            provisions,
            sources,
            language=self._language,
            history=self._history,
        )

    def _generate_checked(
        self,
        provisions: list[Provision],
        sources: list[FallbackSource],
        from_corpus: Callable[[], Generation],
    ) -> tuple[Generation, CheckedPoints] | None:
        """Generate, check that each Point's sources were shown to the model, and regenerate
        once if any was not. Returns the generation to use with its checked Points, or None
        when the answer is blocked. `from_corpus` gives the first generation when there are no
        web sources: it is written from everything retrieval found, which is then what
        `provisions` holds.

        A generation whose only fault is a source that was not shown can be used, since the
        check has dropped that source: it stands when the model call for its rewrite fails, or
        when the rewrite has a Hallucinated citation or is worse supported
        (`_worse_supported`). One with a Hallucinated citation cannot, so when its rewrite has
        one too the answer is blocked.

        With no Provision shown, only web sources are checked: the `citation_check` Stage is
        then not named and `citation_recheck` stays None, as no Citation was checked.
        """

        def check(gen: Generation) -> CheckedPoints:
            return check_points(
                gen.points, corpus=self._corpus, provisions=provisions, sources=sources
            )

        self._stage("generation")
        gen = self._generate(provisions, sources) if sources else from_corpus()
        if provisions:
            self._stage("citation_check")
        checked = check(gen)
        failed = bool(checked.hallucinated)
        unshown = checked.unshown and not failed
        if provisions:
            self._decisions.citation_recheck = failed
        self._decisions.unshown_recheck = unshown
        if not failed and not unshown:
            return gen, checked
        self._stage("citation_recheck")
        try:
            rewrite = self._generate(provisions, sources)
        except AnsweringCallFailed as exc:
            if failed:
                raise
            log.warning("rewrite failed, first answer kept: %s", error_summary(exc))
            return gen, checked
        rewrite_checked = check(rewrite)
        if unshown and (
            rewrite_checked.hallucinated or _worse_supported(rewrite_checked, checked)
        ):
            return gen, checked
        if not rewrite_checked.hallucinated:
            return rewrite, rewrite_checked
        self._decisions.citation_blocked = True
        log.warning("answer blocked: a reference could not be verified after a rewrite")
        return None


def _worse_supported(rewrite: CheckedPoints, first: CheckedPoints) -> bool:
    """Whether the rewrite has no Points, or no source on any Point where the first has one."""
    if not rewrite.points:
        return True
    return any(p.has_source for p in first.points) and not any(
        p.has_source for p in rewrite.points
    )


def trust_label(
    *,
    citations: Sequence[Citation],
    sources: Sequence[FallbackSource],
) -> TrustLabel:
    """What the answer rests on. The Corpus counts only when cited; the web counts whenever
    its sources were given to the model, since their use cannot be checked."""
    if citations:
        return "corpus_and_fallback" if sources else "corpus"
    return "fallback" if sources else "none"


def refusal(message: dict[Language, str], language: Language) -> AskResponse:
    """A "cannot answer" message: no source supports it, so its Trust label is "none"."""
    return AskResponse(
        answer=message[language],
        answer_language=language,
        trust_label="none",
        citations=[],
        fallback_sources=[],
    )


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
