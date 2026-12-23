"""What answering a Query has in common, whoever is answering. Only the answerers use it.

It owns the run (Stages, cancellation, the request log line, the save step and turning a
failure into `StageFailed`), the Corpus part (retrieval, the Grader, the Verdict and the
Fallback), the check loop (generate, check, regenerate once, then keep or block) and the Trust
label rule. What differs between answerers is passed in. Everything here blocks.

`private` means an error may quote what must not be logged, so it is logged by type only.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from threading import Event
from typing import Literal, cast

from ..core.language import Language, detect_language
from ..core.llm import LLM, AnsweringCallFailed
from ..core.models import (
    AskResponse,
    Citation,
    FallbackSource,
    Provision,
    TrustLabel,
)
from ..law.corpus import Corpus
from ..law.refs import find_references, split_refs
from .citation_check import CheckedPoints
from .fallback import WebFallback
from .request_log import RequestLog

HISTORY_TURNS = 10  # earlier Queries and answers of a Conversation the model is shown

TOP_K = 10  # the evaluation found expected Provisions ranked 6th-10th by the embeddings

# Verdict thresholds on the Grader's relevance score (recorded in ADR 0004).
CORRECT_THRESHOLD = 0.7
INCORRECT_THRESHOLD = 0.3

Verdict = Literal["correct", "ambiguous", "incorrect"]

# What checking a generation's sources found: "unshown" when the only fault is a source that was
# not shown to the model and can be dropped, "failed" when the answer cannot be used.
CheckOutcome = Literal["ok", "unshown", "failed"]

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

StageCallback = Callable[[str], None]

log = logging.getLogger(__name__)


@dataclass
class Decisions:
    """What the corrective loop decided on the way to an answer. None means the decision
    was never reached (no Grader in plain RAG, no Fallback after a Correct verdict)."""

    grader_score: float | None = None
    # In a Contract conversation: the Grader's score for the Contract's Clauses.
    clause_score: float | None = None
    verdict: Verdict | None = None
    fallback_sources: int | None = None  # how many sources the Fallback returned
    # Whether the first generation failed the check (a Citation missing from the Corpus, or in a
    # Contract conversation a Clause that was not shown) and so needed a rewrite; None when no
    # generation was checked, or a Law answer had no Provision to check.
    citation_recheck: bool | None = None
    # Whether the first generation passed but for a source the model was not shown, and so was
    # rewritten. Counted apart: such a source is not a Hallucinated citation.
    unshown_recheck: bool | None = None
    # The rewrite was still unverified, so the answer was blocked.
    citation_blocked: bool = False


# --- the run ---------------------------------------------------------------------------------


class Cancelled(Exception):
    """The reader left: stop at the next Stage boundary. Error handling must let it through."""


@dataclass(frozen=True)
class Stage:
    id: str
    label: str  # plain language, in the Query's language


@dataclass
class SearchReport:
    """What answering searched for and found, filled in as it goes, for callers that measure
    it. None means that point was never reached. It holds Query text, so it is never logged."""

    search_query: str | None = None  # what was searched for and graded
    # Everything retrieval returned, before the Verdict drops any.
    provisions: list[Provision] | None = None
    rewrite_failed: bool = False  # the Follow-up rewrite call errored


@dataclass
class Answered:
    response: AskResponse
    decisions: Decisions  # what the corrective loop decided; all unset on a cache hit
    # None on a cache hit, and from an answerer that reports none.
    report: SearchReport | None = None


class StageFailed(Exception):
    """Answering, or saving the answer, failed. `stage` is the Stage that was running (None
    before the first). `report` holds what was known by then, as on `Answered`."""

    def __init__(self, stage: str | None, report: SearchReport | None = None):
        super().__init__(f"answering failed in stage {stage}")
        self.stage = stage
        self.report = report


def run[Turn, Response: AskResponse](
    query: str,
    work: Callable[[Sequence[Turn], StageCallback, Decisions], Response],
    *,
    endpoint: str,
    labels: Mapping[str, Mapping[Language, str]],
    history: Sequence[Turn],
    private: bool,
    cache_hit: bool = False,
    report: SearchReport | None = None,
    on_stage: Callable[[Stage], None] | None,
    cancel: Event | None,
    save: Callable[[Response], None] | None,
) -> Answered:
    """Run `work` as one answered Query, writing its request log line whatever the outcome.

    `work` is given the last HISTORY_TURNS of `history`, a callback to name each Stage as it
    starts (its labels are in `labels`) and the Decisions to fill in. `report` is one `work`
    fills in itself, carried on the outcome either way. The rest is as the answerers' `answer`
    describes it.
    """
    rlog = RequestLog(endpoint, query)
    decisions = Decisions()
    language = detect_language(query)
    current: list[str] = []

    def stop_if_cancelled() -> None:
        if cancel is not None and cancel.is_set():
            raise Cancelled()

    def stage(stage_id: str) -> None:
        stop_if_cancelled()
        current[:] = [stage_id]
        rlog.stage(stage_id)
        if on_stage:
            on_stage(Stage(stage_id, labels[stage_id][language]))

    saving = False
    try:
        response = work(history[-HISTORY_TURNS:], stage, decisions)
        if save:
            stop_if_cancelled()  # the reader left during the last Stage: save nothing
            saving = True
            save(response)
    except Cancelled:
        rlog.finish("client_gone", decisions=decisions)
        raise
    except Exception as exc:
        failed_in = current[0] if current else None
        if saving:
            # Type only: a database error quotes what was being written.
            log.error("could not save the answer: %s", type(exc).__name__)
        else:
            _log_failure(f"answering failed in stage {failed_in}", exc, private=private)
        rlog.finish("error", decisions=decisions)
        raise StageFailed(failed_in, report) from exc
    rlog.finish("answer", response, cache_hit=cache_hit, decisions=decisions)
    return Answered(response, decisions, report)


def _log_failure(what: str, exc: Exception, *, private: bool) -> None:
    """Call from the `except` block that caught `exc`."""
    if private:
        log.error("%s: %s", what, _error_name(exc))
    else:
        log.exception("%s", what)


def _error_name(exc: Exception) -> str:
    """The error's type, or for a failed answering call the type of what made it fail."""
    if isinstance(exc, AnsweringCallFailed) and exc.__cause__:
        exc = exc.__cause__
    return type(exc).__name__


def rewrite_follow_up(query: str, rewrite: Callable[[], str], *, private: bool) -> str:
    """The Follow-up rewritten to stand on its own, or the Query as asked when the
    rewrite fails: a vaguer search is better than no answer."""
    try:
        rewritten = rewrite()
    except Cancelled:
        raise
    except Exception as exc:
        if private:  # a warning: the Query is still answered
            log.warning("follow-up rewrite failed: %s", type(exc).__name__)
        else:
            log.exception("follow-up rewrite failed")
        return query
    return rewritten.strip() or query


# --- the Corpus part -------------------------------------------------------------------------


def verdict_for(score: float) -> Verdict:
    if score >= CORRECT_THRESHOLD:
        return "correct"
    if score <= INCORRECT_THRESHOLD:
        return "incorrect"
    return "ambiguous"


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


def search_fallback(
    query: str, *, llm: LLM, fallback: WebFallback, private: bool
) -> list[FallbackSource]:
    """Rewrite the Query and run the Fallback; any provider failure yields no sources."""
    try:
        return fallback.search(llm.rewrite(query))
    except Cancelled:
        raise
    except Exception as exc:  # noqa: BLE001  any provider failure
        _log_failure("web Fallback failed", exc, private=private)
        return []


def consult_corpus(
    search_query: str,
    *,
    web_query: str,
    corpus: Corpus,
    llm: LLM,
    fallback: WebFallback,
    stage: StageCallback,
    decisions: Decisions,
    private: bool,
    report: SearchReport | None = None,
) -> tuple[list[Provision], list[FallbackSource]]:
    """The Provisions and web sources to answer from, by the Grader's Verdict (ADR 0001).

    Correct: the Chunks. Ambiguous: the Chunks plus Fallback results. Incorrect: Fallback
    results only. `search_query` is retrieved and graded; `web_query` is what the Fallback is
    given, and nothing else reaches the web. `report`, if given, is told what retrieval
    returned.
    """
    stage("retrieval")
    provisions = retrieve(search_query, corpus)
    if report:
        report.provisions = provisions
    stage("grading")
    score = llm.grade(search_query, provisions)
    verdict = verdict_for(score)
    decisions.grader_score = round(score, 2)
    decisions.verdict = verdict
    if verdict == "correct":
        return provisions, []
    stage("fallback")
    sources = search_fallback(web_query, llm=llm, fallback=fallback, private=private)
    decisions.fallback_sources = len(sources)
    return ([] if verdict == "incorrect" else provisions), sources


# --- the check loop and the Trust label ------------------------------------------------------


def generate_checked[Generated, Checked: CheckedPoints](
    generate: Callable[[], Generated],
    check: Callable[[Generated], tuple[CheckOutcome, Checked]],
    *,
    stage: StageCallback,
    decisions: Decisions,
    against_statutes: bool = True,
) -> tuple[Generated, Checked] | None:
    """Generate and check, regenerating once unless the check is "ok". Returns the generation
    to use with what `check` made of it, or None when the answer is blocked.

    An "unshown" generation can be used, since `check` has dropped the source that was not
    shown: it stands when its rewrite fails, when the model call for the rewrite does, or when
    the rewrite is worse supported (`_worse_supported`). A "failed" one cannot, so when its
    rewrite fails too the answer is blocked.

    `against_statutes` is False when no Provision was shown: the `citation_check` Stage is then
    not named and `citation_recheck` stays None, as no Citation was checked.
    """
    stage("generation")
    gen = generate()
    if against_statutes:
        stage("citation_check")
    outcome, checked = check(gen)
    if against_statutes:
        decisions.citation_recheck = outcome == "failed"
    decisions.unshown_recheck = outcome == "unshown"
    if outcome == "ok":
        return gen, checked
    stage("citation_recheck")
    try:
        rewrite = generate()
    except AnsweringCallFailed as exc:
        if outcome == "failed":
            raise
        # Type only: the error may quote the model's reply, which can hold Contract text.
        log.warning("rewrite failed, first answer kept: %s", _error_name(exc))
        return gen, checked
    rewrite_outcome, rewrite_checked = check(rewrite)
    if outcome == "unshown" and (
        rewrite_outcome == "failed" or _worse_supported(rewrite_checked, checked)
    ):
        return gen, checked
    if rewrite_outcome != "failed":
        return rewrite, rewrite_checked
    decisions.citation_blocked = True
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
    own: str | None = None,
) -> TrustLabel:
    """What the answer rests on. The Corpus counts only when cited; the web counts whenever
    its sources were given to the model, since their use cannot be checked. `own` names a
    source of the caller's own that the answer references, ahead of the Corpus and the web."""
    corpus, fallback = bool(citations), bool(sources)
    public = "_and_".join(
        name for name, used in (("corpus", corpus), ("fallback", fallback)) if used
    )
    if own is None:
        label = public or "none"
    elif corpus and fallback:
        label = f"{own}_{public}"
    else:
        label = f"{own}_and_{public}" if public else own
    return cast(TrustLabel, label)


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
