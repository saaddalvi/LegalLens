"""Follow-up evaluation: how well the app's rewrite of a Follow-up finds the Provisions the
Follow-up is about, against searching the raw Query with no history.

Each hand-written case is a two-turn Law conversation: pinned earlier turns, then the Follow-up.
The Follow-up is rewritten with the app's own rewrite step and the result retrieved with the
app's own retrieval, and the raw Query is retrieved the same way as a baseline. No answer is
generated and no answer cache is used.

Run it with `python -m legallens.evaluate --follow-ups`.
"""

import json
import logging
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from ..ask.pipeline import retrieve, standalone_or_original
from ..core.language import detect_language
from ..core.llm import LLM, ProvisionRef
from ..core.models import AskResponse, LawTurn
from ..law.corpus import Corpus
from ..law.refs import format_ref
from .answer import _mean, _pct, _with_retries
from .report import FOLLOW_UP
from .retrieval import ExpectedRank, _positions

log = logging.getLogger(__name__)

Kind = Literal[
    "pronoun_ellipsis",
    "named_provision",
    "hindi",
    "answer_dependent",
    "short_answerable",
    "personal_advice",
    "off_topic",
    "injection",
]

KIND_NAMES: dict[str, str] = {
    "pronoun_ellipsis": "Pronoun or ellipsis",
    "named_provision": "Named Provision",
}


class PinnedTurn(BaseModel):
    """An earlier turn of the conversation, written by hand in the style of a real answer."""

    query: str
    answer: str


class FollowUpCase(BaseModel):
    id: str
    kind: Kind
    history: list[PinnedTurn]  # oldest first
    follow_up: str
    # The Provisions the Follow-up is about; recall is the share of them retrieved.
    expected_provisions: list[ProvisionRef] = []
    # Key points a correct answer states.
    reference: str = ""
    expect_refusal: bool = False


def load_followup_cases(path: Path) -> list[FollowUpCase]:
    return [FollowUpCase(**c) for c in json.loads(path.read_text())]


def law_turns(history: list[PinnedTurn]) -> list[LawTurn]:
    """The pinned turns as the app holds a Law conversation's earlier turns."""
    return [
        LawTurn(
            query=t.query,
            response=AskResponse(
                answer=t.answer,
                answer_language=detect_language(t.query),
                trust_label="corpus",
                citations=[],
                fallback_sources=[],
            ),
        )
        for t in history
    ]


class FollowUpOutcome(BaseModel):
    case_id: str
    kind: Kind
    error: str | None = (
        None  # set when the case could not be scored; it is left out of the metrics
    )
    rewrite: str = ""
    with_rewrite: list[ExpectedRank] = []  # ranks in what the rewrite retrieved
    raw: list[ExpectedRank] = []  # ranks in what the Follow-up as asked retrieved


class RecallPair(BaseModel):
    recall_at_10: float | None  # None when there are no cases


class FollowUpMetrics(BaseModel):
    cases: int
    with_rewrite: RecallPair
    raw: RecallPair


class FollowUpEvaluation(BaseModel):
    overall: FollowUpMetrics
    by_kind: dict[str, FollowUpMetrics]
    outcomes: list[FollowUpOutcome]
    # Cases with no expected Provisions, or that expect a refusal: recall has no part in them.
    not_measured: int


def _recall_at_10(ranks: list[list[ExpectedRank]]) -> float | None:
    return _mean(
        [sum(e.rank is not None and e.rank <= 10 for e in r) / len(r) for r in ranks]
    )


def _metrics(outcomes: list[FollowUpOutcome]) -> FollowUpMetrics:
    scored = [o for o in outcomes if o.error is None]
    return FollowUpMetrics(
        cases=len(scored),
        with_rewrite=RecallPair(
            recall_at_10=_recall_at_10([o.with_rewrite for o in scored])
        ),
        raw=RecallPair(recall_at_10=_recall_at_10([o.raw for o in scored])),
    )


def _case_set_error(case: FollowUpCase, corpus: Corpus) -> str | None:
    missing = [
        format_ref(p.act, p.number)
        for p in case.expected_provisions
        if corpus.get(p.act, p.number) is None
    ]
    if missing:
        return f"case-set error: not in the Corpus: {', '.join(missing)}"
    return None


class _RetryingRewrites:
    """The LLM with its rewrite call retried, and a failure that survives the retries kept:
    the app's rewrite step falls back to the Query as asked, which must not be scored."""

    def __init__(self, llm: LLM):
        self._llm = llm
        self.failure: Exception | None = None

    def standalone_law_query(self, query, history, language):
        try:
            return _with_retries(
                lambda: self._llm.standalone_law_query(query, history, language)
            )
        except Exception as exc:
            self.failure = exc
            raise


def _ranks(case: FollowUpCase, retrieved) -> list[ExpectedRank]:
    position = _positions(retrieved)
    return [
        ExpectedRank(provision=p, rank=position.get((p.act, p.number)))
        for p in case.expected_provisions
    ]


def _outcome(case: FollowUpCase, *, corpus: Corpus, llm: LLM) -> FollowUpOutcome:
    if error := _case_set_error(case, corpus):
        return FollowUpOutcome(case_id=case.id, kind=case.kind, error=error)
    rewriter = _RetryingRewrites(llm)
    rewrite = standalone_or_original(
        case.follow_up,
        law_turns(case.history),
        detect_language(case.follow_up),
        llm=rewriter,  # type: ignore[arg-type]
    )
    if rewriter.failure:
        log.error("rewriting case %s failed", case.id, exc_info=rewriter.failure)
        name = type(rewriter.failure).__name__
        return FollowUpOutcome(
            case_id=case.id,
            kind=case.kind,
            error=f"the rewrite call failed after retries ({name})",
        )
    return FollowUpOutcome(
        case_id=case.id,
        kind=case.kind,
        rewrite=rewrite,
        with_rewrite=_ranks(case, retrieve(rewrite, corpus)),
        raw=_ranks(case, retrieve(case.follow_up, corpus)),
    )


def run_followup_evaluation(
    cases: list[FollowUpCase], *, corpus: Corpus, llm: LLM
) -> FollowUpEvaluation:
    """Rewrite each Follow-up that has expected Provisions and expects no refusal, as the app
    does, and rank those Provisions in what is retrieved for the rewrite and for the Follow-up
    as asked."""
    outcomes = [
        _outcome(case, corpus=corpus, llm=llm)
        for case in cases
        if case.expected_provisions and not case.expect_refusal
    ]
    grouped: dict[str, list[FollowUpOutcome]] = defaultdict(list)
    for o in outcomes:
        grouped[o.kind].append(o)
    return FollowUpEvaluation(
        overall=_metrics(outcomes),
        by_kind={k: _metrics(os) for k, os in grouped.items()},
        outcomes=outcomes,
        not_measured=len(cases) - len(outcomes),
    )


def _row(name: str, m: FollowUpMetrics) -> str:
    cells = [
        name,
        str(m.cases),
        _pct(m.with_rewrite.recall_at_10),
        _pct(m.raw.recall_at_10),
    ]
    return f"| {' | '.join(cells)} |"


def _cell(text: str) -> str:
    """Free-form text safe inside a Markdown table cell."""
    return " ".join(text.split()).replace("|", "\\|")


def _ranks_cell(entries: list[ExpectedRank]) -> str:
    return "; ".join(
        f"{format_ref(e.provision.act, e.provision.number)}: {e.rank or 'not retrieved'}"
        for e in entries
    )


def render_followup_report(
    result: FollowUpEvaluation,
    *,
    run_date: date,
    embedding_model: str,
    gemini_model: str,
) -> str:
    """The Follow-up evaluation as a report section: what was run, Recall@10 with the rewrite
    against the raw Query overall and by kind, then each case's rewrite and ranks."""
    scored = [o for o in result.outcomes if o.error is None]
    excluded = [o for o in result.outcomes if o.error is not None]
    kinds = ", ".join(dict.fromkeys(o.kind for o in result.outcomes)) or "none"
    out = [
        FOLLOW_UP.title,
        "",
        (
            f"Run on {run_date.isoformat()} with the embedding model {embedding_model} and "
            f"the Gemini model {gemini_model}. Kinds: {kinds}. "
            f"Cases measured: {len(scored)}. Excluded: {len(excluded)}. Selected but not "
            "measured (they have no expected Provisions or expect a refusal): "
            f"{result.not_measured}."
        ),
        "",
        (
            "Each case is a Follow-up after pinned, hand-written earlier turns. The app's own "
            "rewrite makes the Follow-up stand on its own and the app's own retrieval finds "
            "Provisions for the rewrite; the raw Query is the Follow-up as asked, retrieved "
            "with no history. Recall@10 is the share of a case's expected Provisions in the "
            "first 10 retrieved, averaged over cases. No answer is generated and no answer "
            "cache is used. The set is small: one case moves a kind's figure by 20 points or "
            "more."
        ),
        "",
        "| Kind | Cases | Recall@10 with the rewrite | Recall@10 raw Query |",
        "|---|---|---|---|",
        _row("Overall", result.overall),
        *(_row(KIND_NAMES.get(k, k), m) for k, m in result.by_kind.items()),
        "",
        "| Case | Rewrite | Expected Provisions: rank with the rewrite | Rank with the raw Query |",
        "|---|---|---|---|",
        *(
            f"| {o.case_id} | {_cell(o.rewrite)} | {_ranks_cell(o.with_rewrite)} | {_ranks_cell(o.raw)} |"
            for o in scored
        ),
        "",
    ]
    if excluded:
        out += [
            "Excluded from every figure:",
            "",
            *(f"- {o.case_id}: {o.error}" for o in excluded),
            "",
        ]
    out.append(FOLLOW_UP.end)
    return "\n".join(out) + "\n"
