"""Answering a Query: the one module `/ask`, `/ask/stream` and the evaluation answer through.

An Answerer owns what surrounds the Law pipeline (pipeline.py, which is its implementation, not
a second interface): the answer cache, the Stage labels, cancellation, the request log line and
saving. Callers get an `Answered`, or one of two typed errors. `Answered` (except on a cache
hit) and `StageFailed` carry a `SearchReport` of what was searched for and retrieved. A caller
that keeps what is answered passes `save`, so that an answer it could not keep counts as a
failure. Everything here blocks.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from threading import Event

from ..core.errors import error_summary
from ..core.language import Language, detect_language
from ..core.llm import LLM
from ..core.models import AskResponse, LawTurn
from ..law.corpus import Corpus
from .answer_cache import AnswerCache
from .fallback import WebFallback
from .pipeline import Cancelled, Decisions, Pipeline, SearchReport
from .request_log import RequestLog

__all__ = [
    "HISTORY_TURNS",
    "Answered",
    "Answerer",
    "Cancelled",
    "Decisions",
    "SearchReport",
    "Stage",
    "StageFailed",
]

HISTORY_TURNS = 10  # earlier Queries and answers of a Conversation the model is shown

log = logging.getLogger(__name__)

# The Stages of answering a Query, with plain-language labels.
STAGE_LABELS: dict[str, dict[Language, str]] = {
    "scope_check": {
        "en": "Checking your question",
        "hi": "आपके प्रश्न की जाँच हो रही है",
    },
    "follow_up": {
        "en": "Understanding your follow-up",
        "hi": "आपका अगला प्रश्न समझा जा रहा है",
    },
    "retrieval": {
        "en": "Searching the statutes",
        "hi": "कानूनों में खोज हो रही है",
    },
    "grading": {
        "en": "Checking whether the statutes answer your question",
        "hi": "जाँच हो रही है कि कानून आपके प्रश्न का उत्तर देते हैं या नहीं",
    },
    "fallback": {
        "en": "Searching the web for more information",
        "hi": "अधिक जानकारी के लिए वेब पर खोज हो रही है",
    },
    "generation": {
        "en": "Writing the answer",
        "hi": "उत्तर लिखा जा रहा है",
    },
    "citation_check": {
        "en": "Verifying citations against the statutes",
        "hi": "उद्धरणों की कानूनों से पुष्टि हो रही है",
    },
    "citation_recheck": {
        "en": "A citation could not be verified; rewriting and rechecking",
        "hi": "एक उद्धरण की पुष्टि नहीं हो सकी; उत्तर दोबारा लिखकर जाँचा जा रहा है",
    },
}


@dataclass(frozen=True)
class Stage:
    id: str
    label: str  # plain language, in the Query's language


@dataclass
class Answered:
    response: AskResponse
    decisions: Decisions  # what the corrective loop decided; all unset on a cache hit
    # None on a cache hit.
    report: SearchReport | None = None


class StageFailed(Exception):
    """Answering, or saving the answer, failed. `stage` is the Stage that was running (None
    before the first). `report` holds what was known by then, as on `Answered`."""

    def __init__(self, stage: str | None, report: SearchReport | None = None):
        super().__init__(f"answering failed in stage {stage}")
        self.stage = stage
        self.report = report


class Answerer:
    """Answers Queries in one mode: Corrective RAG (crag=True) or the plain-RAG baseline.

    cache remembers answers to repeated Queries; None means every Query is answered afresh.
    Its key is the Query alone, so a cache belongs to one Answerer: do not share it across modes.
    overlap answers sooner at the cost of some model calls whose result is not used (see
    `Pipeline`). It is off unless asked for, as the evaluation needs nearly all of a day's quota.
    """

    def __init__(
        self,
        *,
        corpus: Corpus,
        llm: LLM,
        fallback: WebFallback,
        crag: bool = True,
        cache: AnswerCache | None = None,
        overlap: bool = False,
    ):
        self._corpus, self._llm, self._fallback = corpus, llm, fallback
        self._crag = crag
        self._cache = cache
        self._overlap = overlap

    def answer(
        self,
        query: str,
        *,
        endpoint: str,
        history: Sequence[LawTurn] = (),
        on_stage: Callable[[Stage], None] | None = None,
        cancel: Event | None = None,
        save: Callable[[AskResponse], None] | None = None,
    ) -> Answered:
        """Answer a Query, writing its request log line whatever the outcome.

        `history` is the earlier turns of the Query's Law conversation, oldest first; only the
        last HISTORY_TURNS are used. A Query with any is a Follow-up, whose answer depends on
        them, so it neither reads nor writes the cache.
        `endpoint` labels the log line. `on_stage` hears each Stage as it starts. `cancel`,
        once set, stops the work at the next Stage boundary with `Cancelled`. `save` is given
        the answer, cached or fresh, unless the work was cancelled. Any other failure, one of
        `save` included, is raised as `StageFailed`.
        """
        cache = None if history else self._cache
        # A cached answer has no Stages to show: the verified answer is already known.
        hit = cache.get(query) if cache else None
        rlog = RequestLog(endpoint, query)
        language = detect_language(query)
        decisions = Decisions()
        report: SearchReport | None = None  # stays None on a cache hit
        current: str | None = None  # the Stage that is running
        saving = False

        def stop_if_cancelled() -> None:
            if cancel is not None and cancel.is_set():
                raise Cancelled()

        def stage(stage_id: str) -> None:
            nonlocal current
            stop_if_cancelled()
            current = stage_id
            rlog.stage(stage_id)
            if on_stage:
                on_stage(Stage(stage_id, STAGE_LABELS[stage_id][language]))

        try:
            if hit:
                response = hit
            else:
                report = SearchReport()
                response = Pipeline(
                    query,
                    history=history[-HISTORY_TURNS:],
                    corpus=self._corpus,
                    llm=self._llm,
                    fallback=self._fallback,
                    crag=self._crag,
                    overlap=self._overlap,
                    stage=stage,
                    decisions=decisions,
                    report=report,
                ).answer()
                if cache:
                    # Before saving, so that trying again after a failed save costs no model call.
                    cache.put(query, response)
            if save:
                stop_if_cancelled()  # the reader left during the last Stage: save nothing
                saving = True
                save(response)
        except Cancelled:
            rlog.finish("client_gone", decisions=decisions)
            raise
        except Exception as exc:
            if saving:
                # Type only: a database error quotes what was being written.
                log.error("could not save the answer: %s", type(exc).__name__)
            else:
                # No traceback: an error may quote the Query or the model's reply.
                log.error(
                    "answering failed in stage %s: %s", current, error_summary(exc)
                )
            rlog.finish("error", decisions=decisions)
            raise StageFailed(current, report) from exc
        rlog.finish("answer", response, cache_hit=bool(hit), decisions=decisions)
        return Answered(response, decisions, report)
