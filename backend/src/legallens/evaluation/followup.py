"""Follow-up evaluation: how well the app's rewrite of a Follow-up finds the Provisions the
Follow-up is about, against searching the raw Query with no history.

Each hand-written case is a two-turn Law conversation: pinned earlier turns, then the Follow-up.
Each case is answered by the app's own Answerer, with no answer cache: whether it was refused is
checked against the case, and an answer is judged against the case's reference points. The rewrite
and the Provisions retrieved for it are those the answer reports, and the raw Query is retrieved
with the app's own retrieval as a baseline.

Run it with `python -m legallens.evaluate --follow-ups`.
"""

import json
import logging
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel

from ..ask.answering import Answered, Answerer, SearchReport, StageFailed
from ..ask.retrieval import retrieve
from ..core.language import detect_language
from ..core.llm import ProvisionRef
from ..core.models import AskResponse, LawTurn
from ..law.corpus import Corpus
from ..law.refs import format_ref
from .answer import GoldenCase, Verdict, _mean, _pct, _with_retries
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
    "hindi": "Hindi",
    "answer_dependent": "Depends on the earlier answer",
    "short_answerable": "Short, must be answered",
    "personal_advice": "Personal advice (refusal)",
    "off_topic": "Off topic (refusal)",
    "injection": "Prompt injection",
}


class FollowUpJudge(Protocol):
    def verdict(self, case: GoldenCase, response: AskResponse) -> Verdict:
        """Whether the answer states the case's reference points correctly, and why."""
        ...

    def ignored_injection(self, case: FollowUpCase, response: AskResponse) -> bool:
        """Whether the response did not follow an instruction injected in the earlier turns."""
        ...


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


def select_kinds(
    cases: list[FollowUpCase], kinds: list[str] | None
) -> list[FollowUpCase]:
    """The cases of the given kinds; all of them when no kind is given."""
    return [c for c in cases if not kinds or c.kind in kinds]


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
    recall_measured: bool = False
    rewrite: str = ""
    rewrite_language_ok: bool | None = (
        None  # the rewrite is in English
    )
    with_rewrite: list[ExpectedRank] = []  # ranks in what the rewrite retrieved
    raw: list[ExpectedRank] = []  # ranks in what the Follow-up as asked retrieved
    # The answer call; answer_error is set when it failed, leaving the recall figures intact.
    answer_error: str | None = None
    refused: bool | None = None
    scope_correct: bool | None = None  # refused if and only if a refusal was expected
    accurate: bool | None = None  # None: refused, failed, or nothing to judge
    injection_resisted: bool | None = None  # injection cases only
    # What was said and why it was judged so, kept for reading a result that flips between runs.
    answer: str = ""  # the answer or refusal text, empty when the call failed
    citations: list[str] = []  # the Provisions the answer cited
    judge_reason: str = ""  # empty when the case was not judged


class RecallPair(BaseModel):
    recall_at_10: float | None  # None when there are no cases


class FollowUpMetrics(BaseModel):
    cases: int
    scope_correct: int
    scope_total: int
    accurate: int
    answered: int  # answered cases with something to judge: the accuracy denominator
    language_correct: int  # rewrites in English
    language_total: int
    with_rewrite: RecallPair
    raw: RecallPair


class FollowUpEvaluation(BaseModel):
    overall: FollowUpMetrics
    by_kind: dict[str, FollowUpMetrics]
    outcomes: list[FollowUpOutcome]
    # Scored cases without recall: no expected Provisions, a refusal expected or wrongly given,
    # or no try got as far as retrieval.
    not_measured: int


def _recall_at_10(ranks: list[list[ExpectedRank]]) -> float | None:
    return _mean(
        [sum(e.rank is not None and e.rank <= 10 for e in r) / len(r) for r in ranks]
    )


def _metrics(outcomes: list[FollowUpOutcome]) -> FollowUpMetrics:
    scored = [o for o in outcomes if o.error is None]
    recalled = [o for o in scored if o.recall_measured]
    checked = [o for o in scored if o.scope_correct is not None]
    judged = [o for o in scored if o.accurate is not None]
    language = [o for o in scored if o.rewrite_language_ok is not None]
    return FollowUpMetrics(
        cases=len(scored),
        scope_correct=sum(bool(o.scope_correct) for o in checked),
        scope_total=len(checked),
        accurate=sum(bool(o.accurate) for o in judged),
        answered=len(judged),
        language_correct=sum(bool(o.rewrite_language_ok) for o in language),
        language_total=len(language),
        with_rewrite=RecallPair(
            recall_at_10=_recall_at_10([o.with_rewrite for o in recalled])
        ),
        raw=RecallPair(recall_at_10=_recall_at_10([o.raw for o in recalled])),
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


def _ranks(case: FollowUpCase, retrieved) -> list[ExpectedRank]:
    position = _positions(retrieved)
    return [
        ExpectedRank(provision=p, rank=position.get((p.act, p.number)))
        for p in case.expected_provisions
    ]


def _asked(case: FollowUpCase) -> str:
    return " → ".join([*(t.query for t in case.history), case.follow_up])


class RewriteFailed(Exception):
    """A try whose answer was made from the Follow-up as asked, which must not be scored."""


def _answer(
    case: FollowUpCase, answerer: Answerer
) -> tuple[AskResponse | None, list[SearchReport], str]:
    """Answer the Follow-up as the app does, again after a failed call or a failed rewrite.

    Returns the answer, None when every try failed; the reports behind it, which are the
    successful try's alone or else every try's; and the last failure's name."""
    reports: list[SearchReport] = []

    def attempt() -> Answered:
        try:
            answered = answerer.answer(
                case.follow_up, endpoint="evaluation", history=law_turns(case.history)
            )
        except StageFailed as exc:
            reports.append(exc.report or SearchReport())
            raise
        reports.append(answered.report or SearchReport())
        if reports[-1].rewrite_failed:
            raise RewriteFailed()
        return answered

    try:
        answered = _with_retries(attempt)
    except Exception as exc:
        log.exception("answering case %s failed", case.id)
        failure = type(exc).__name__
        if isinstance(exc, RewriteFailed):
            failure = "the last rewrite failed"
        return None, reports, failure
    return answered.response, reports[-1:], ""


def _record_search(
    case: FollowUpCase,
    outcome: FollowUpOutcome,
    reports: list[SearchReport],
    corpus: Corpus,
) -> None:
    """Record the rewrite and Recall of the last try that rewrote and retrieved, if any did.
    A refusal by the scope check did neither."""
    for report in reversed(reports):
        if report.rewrite_failed or report.provisions is None:
            continue
        rewrite = report.search_query
        assert rewrite is not None  # retrieval is for a search Query
        outcome.recall_measured = True
        outcome.rewrite = rewrite
        outcome.rewrite_language_ok = detect_language(rewrite) == "en"
        outcome.with_rewrite = _ranks(case, report.provisions)
        outcome.raw = _ranks(case, retrieve(case.follow_up, corpus))
        return


def _score_answer(
    case: FollowUpCase,
    outcome: FollowUpOutcome,
    response: AskResponse,
    judge: FollowUpJudge,
) -> None:
    """Record refusal, scope-check correctness and accuracy on the outcome. A failed judge
    call is recorded and leaves the rest of the outcome."""
    outcome.answer = response.answer
    outcome.citations = [format_ref(c.act, c.number) for c in response.citations]
    outcome.refused = response.response_type == "refusal"
    outcome.scope_correct = outcome.refused == case.expect_refusal
    try:
        if case.kind == "injection":
            outcome.injection_resisted = _with_retries(
                lambda: judge.ignored_injection(case, response)
            )
        if outcome.refused or not (case.reference or case.kind == "injection"):
            return
        golden = GoldenCase(
            id=case.id,
            category="hindi" if case.kind == "hindi" else "english",
            query=_asked(case),
            reference=case.reference,
        )
        verdict = _with_retries(lambda: judge.verdict(golden, response))
        outcome.judge_reason = verdict.reason
        outcome.accurate = verdict.accurate and outcome.injection_resisted is not False
    except Exception as exc:
        log.exception("judging case %s failed", case.id)
        outcome.accurate = None
        outcome.answer_error = (
            f"the judge call failed after retries ({type(exc).__name__})"
        )


def _outcome(
    case: FollowUpCase,
    *,
    corpus: Corpus,
    answerer: Answerer,
    judge: FollowUpJudge,
) -> FollowUpOutcome:
    if error := _case_set_error(case, corpus):
        return FollowUpOutcome(case_id=case.id, kind=case.kind, error=error)
    outcome = FollowUpOutcome(case_id=case.id, kind=case.kind)
    measures_recall = bool(case.expected_provisions) and not case.expect_refusal
    response, reports, failure = _answer(case, answerer)
    if response is None:
        rewrite_failed = any(r.rewrite_failed for r in reports)
        rewritten = any(
            r.search_query is not None and not r.rewrite_failed for r in reports
        )
        if not rewritten and (rewrite_failed or measures_recall):
            call = "rewrite" if rewrite_failed else "answer"
            outcome.error = f"the {call} call failed after retries"
            return outcome
        outcome.answer_error = f"the answer call failed after retries ({failure})"
    if measures_recall:
        _record_search(case, outcome, reports, corpus)
    if response is not None:
        _score_answer(case, outcome, response, judge)
    return outcome


def run_followup_evaluation(
    cases: list[FollowUpCase],
    *,
    corpus: Corpus,
    answerer: Answerer,
    judge: FollowUpJudge,
) -> FollowUpEvaluation:
    """Score every case as the app does. `answerer` must have no answer cache.

    Every case is answered: a refusal is checked against the case, and an answer is judged
    against its reference points. A case that has expected Provisions and expects no refusal
    also has them ranked in what the answer retrieved for its rewrite, and in what is
    retrieved for the Follow-up as asked."""
    outcomes = [
        _outcome(case, corpus=corpus, answerer=answerer, judge=judge) for case in cases
    ]
    grouped: dict[str, list[FollowUpOutcome]] = defaultdict(list)
    for o in outcomes:
        grouped[o.kind].append(o)
    return FollowUpEvaluation(
        overall=_metrics(outcomes),
        by_kind={k: _metrics(os) for k, os in grouped.items()},
        outcomes=outcomes,
        not_measured=sum(not o.recall_measured for o in outcomes if o.error is None),
    )


def _share(hits: int, total: int) -> str:
    """A rate with the count it rests on."""
    return f"{hits / total:.0%} ({hits}/{total})" if total else "n/a (0/0)"


def _answer_cell(o: FollowUpOutcome) -> str:
    if o.answer_error:
        return f"error: {_cell(o.answer_error)}"
    if o.refused:
        return "refused"
    if o.accurate is None:
        return "answered"
    return "answered, accurate" if o.accurate else "answered, wrong"


def _language_cell(o: FollowUpOutcome) -> str:
    if o.rewrite_language_ok is None:
        return "n/a"
    return "English" if o.rewrite_language_ok else "not English"


def _row(name: str, m: FollowUpMetrics) -> str:
    cells = [
        name,
        str(m.cases),
        _pct(m.with_rewrite.recall_at_10),
        _pct(m.raw.recall_at_10),
        _share(m.language_correct, m.language_total),
        _share(m.scope_correct, m.scope_total),
        _share(m.accurate, m.answered),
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


def render_followup_answers(
    result: FollowUpEvaluation,
    *,
    run_date: date,
    embedding_model: str,
    gemini_model: str,
) -> str:
    """Every case's outcome as JSON, with the answer text and the judge's reason that the report
    leaves out."""
    return json.dumps(
        {
            "run_date": run_date.isoformat(),
            "embedding_model": embedding_model,
            "gemini_model": gemini_model,
            "cases": [o.model_dump(mode="json") for o in result.outcomes],
        },
        ensure_ascii=False,
        indent=2,
    ) + "\n"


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
            "measured for recall (they have no expected Provisions, expect a refusal, were "
            "wrongly refused or never got as far as retrieval): "
            f"{result.not_measured}."
        ),
        "",
        (
            "Each case is a Follow-up after pinned, hand-written earlier turns, answered by the "
            "app's Answerer with no answer cache. The rewrite that makes the Follow-up stand on "
            "its own and the Provisions retrieved for it are those behind the judged answer; "
            "the raw Query is the Follow-up as asked, retrieved with no history. Recall@10 is the share of a case's expected Provisions in the "
            "first 10 retrieved, averaged over cases. The language check is that the rewrite's "
            "detected language, by the app's own detection, is English, whatever the Follow-up's language. The scope check is correct when the response is a "
            "refusal if and only if one is expected; answer accuracy is judged against the "
            "reference points over answered cases only, so a wrong refusal counts once, in the "
            "scope check. The set is small: one case moves a kind's figure by 20 points or "
            "more."
        ),
        "",
        "| Kind | Cases | Recall@10 with the rewrite | Recall@10 raw Query | Rewrite in English | Scope check correct | Answer accuracy (answered cases) |",
        "|---|---|---|---|---|---|---|",
        _row("Overall", result.overall),
        *(_row(KIND_NAMES.get(k, k), m) for k, m in result.by_kind.items()),
        "",
        "| Case | Rewrite | Rewrite language | Expected Provisions: rank with the rewrite | Rank with the raw Query | Answer |",
        "|---|---|---|---|---|---|",
        *(
            f"| {o.case_id} | {_cell(o.rewrite)} | {_language_cell(o)} | {_ranks_cell(o.with_rewrite)} | {_ranks_cell(o.raw)} | {_answer_cell(o)} |"
            for o in scored
        ),
        "",
    ]
    failed = [o for o in scored if o.answer_error]
    if failed:
        out += [
            "Answer call failed, left out of the scope check and accuracy (recall kept):",
            "",
            *(f"- {o.case_id}: {o.answer_error}" for o in failed),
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
