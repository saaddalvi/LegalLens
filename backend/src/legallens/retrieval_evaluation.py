"""Retrieval evaluation: where the app's own retrieval ranks each golden case's expected
Provisions. Without a Grader it calls no LLM and no Fallback, so it needs only a built Corpus.

Optionally it also grades what was retrieved, to compare each Verdict with the one the case
calls for; that is one Grader call per graded case.

Run it with `python -m legallens.evaluate --retrieval`, adding `--grader` for the Grader.
"""

import logging
from collections import Counter, defaultdict
from datetime import date
from functools import partial
from typing import Literal, Protocol, get_args

from pydantic import BaseModel

from .ask.pipeline import (
    CORRECT_THRESHOLD,
    INCORRECT_THRESHOLD,
    Verdict,
    retrieve,
    verdict_for,
)
from .core.llm import ProvisionRef
from .core.models import Provision
from .evaluation import Category, GoldenCase, _mean, _pct, _with_retries
from .evaluation_report import GRADER, RETRIEVAL
from .law.corpus import Corpus
from .law.refs import format_ref

log = logging.getLogger(__name__)


class Grader(Protocol):
    def grade(self, query: str, provisions: list[Provision]) -> float:
        """The LLM interface's grading method: relevance of the Chunks, in [0, 1]."""
        ...


# What a case calls for. answerable: at least one expected Provision was retrieved, so the
# right Verdict is correct. uncovered: the Corpus does not cover the topic, so the right
# Verdict is one that triggers the Fallback. retrieval_miss: not scored.
Label = Literal["answerable", "uncovered", "retrieval_miss"]


class ExpectedRank(BaseModel):
    provision: ProvisionRef
    rank: int | None  # position in the retrieved list, from 1; None: not retrieved


class RetrievalOutcome(BaseModel):
    case_id: str
    category: Category
    error: str | None = (
        None  # set when the case could not be scored; it is left out of the metrics
    )
    retrieved: int = 0
    expected: list[ExpectedRank] = []


class RetrievalMetrics(BaseModel):
    """Each figure is averaged over cases; None when there are none."""

    cases: int
    recall_at_5: float | None
    recall_at_10: float | None
    recall_all: float | None
    hit_at_5: float | None
    hit_at_10: float | None
    mrr: float | None


class GraderOutcome(BaseModel):
    case_id: str
    category: Category
    error: str | None = (
        None  # set when the case could not be graded; it is left out of the metrics
    )
    label: Label | None = None  # None: a golden-set error, so nothing was retrieved
    score: float | None = None  # unrounded, as the Verdict is taken from it
    verdict: Verdict | None = None


class Rate(BaseModel):
    count: int
    of: int  # how many cases the rate rests on

    @property
    def share(self) -> float | None:
        """None when no case is behind the rate."""
        return self.count / self.of if self.of else None


class GraderEvaluation(BaseModel):
    """The Verdicts compared with what each case calls for. A case with an error, or a
    retrieval miss, is in no rate; a miss is still counted in the table."""

    accuracy: Rate  # answerable and uncovered cases with a right Verdict
    false_fallback: Rate  # answerable cases whose Verdict is not correct
    false_fallback_ambiguous: Rate
    false_fallback_incorrect: Rate
    false_pass: Rate  # uncovered cases whose Verdict is correct
    table: dict[Label, dict[Verdict, int]]
    outcomes: list[GraderOutcome]
    # Cases that were selected but are not for the Grader, such as the out-of-scope ones.
    not_graded: int


class RetrievalEvaluation(BaseModel):
    overall: RetrievalMetrics
    by_category: dict[str, RetrievalMetrics]
    outcomes: list[RetrievalOutcome]
    # Cases with no expected Provisions, or that expect a refusal: retrieval has no part in them.
    not_measured: int
    grader_evaluation: GraderEvaluation | None = None  # None: run without a Grader


def _metrics(outcomes: list[RetrievalOutcome]) -> RetrievalMetrics:
    outcomes = [o for o in outcomes if o.error is None]
    ranks = [[e.rank for e in o.expected] for o in outcomes]

    def within(k: int | None) -> list[list[bool]]:
        return [
            [r is not None and (k is None or r <= k) for r in case] for case in ranks
        ]

    def recall(k: int | None) -> float | None:
        return _mean([sum(case) / len(case) for case in within(k)])

    return RetrievalMetrics(
        cases=len(outcomes),
        recall_at_5=recall(5),
        recall_at_10=recall(10),
        recall_all=recall(None),
        hit_at_5=_mean([any(case) for case in within(5)]),
        hit_at_10=_mean([any(case) for case in within(10)]),
        mrr=_mean(
            [1 / min(found) if (found := [r for r in c if r]) else 0 for c in ranks]
        ),
    )


def _golden_set_error(case: GoldenCase, corpus: Corpus) -> str | None:
    missing = [
        format_ref(p.act, p.number)
        for p in case.expected_provisions
        if corpus.get(p.act, p.number) is None
    ]
    if missing:
        return f"golden-set error: not in the Corpus: {', '.join(missing)}"
    return None


def _positions(retrieved: list[Provision]) -> dict[tuple[str, str], int]:
    """Each retrieved Provision's rank, from 1."""
    return {(p.act, p.number): i for i, p in enumerate(retrieved, start=1)}


def _rank(
    case: GoldenCase, retrieved: list[Provision], error: str | None
) -> RetrievalOutcome:
    if error:
        return RetrievalOutcome(case_id=case.id, category=case.category, error=error)
    position = _positions(retrieved)
    return RetrievalOutcome(
        case_id=case.id,
        category=case.category,
        retrieved=len(retrieved),
        expected=[
            ExpectedRank(provision=p, rank=position.get((p.act, p.number)))
            for p in case.expected_provisions
        ],
    )


def _is_uncovered(case: GoldenCase) -> bool:
    return case.category == "poor_retrieval" and not case.expect_refusal


def _label(case: GoldenCase, retrieved: list[Provision]) -> Label:
    if _is_uncovered(case):
        return "uncovered"
    found = _positions(retrieved)
    if any((p.act, p.number) in found for p in case.expected_provisions):
        return "answerable"
    return "retrieval_miss"


def _grade(
    case: GoldenCase, retrieved: list[Provision], error: str | None, grader: Grader
) -> GraderOutcome:
    if error:
        return GraderOutcome(case_id=case.id, category=case.category, error=error)
    outcome = GraderOutcome(
        case_id=case.id, category=case.category, label=_label(case, retrieved)
    )
    try:
        score = _with_retries(partial(grader.grade, case.query, retrieved))
    except Exception as exc:
        log.exception("grading case %s failed", case.id)
        outcome.error = f"the Grader call failed after retries ({type(exc).__name__})"
        return outcome
    outcome.score, outcome.verdict = score, verdict_for(score)
    return outcome


def _grader_evaluation(
    outcomes: list[GraderOutcome], *, not_graded: int
) -> GraderEvaluation:
    counts = Counter((o.label, o.verdict) for o in outcomes if o.error is None)
    table = {
        label: {verdict: counts[label, verdict] for verdict in get_args(Verdict)}
        for label in get_args(Label)
    }
    answerable, uncovered = table["answerable"], table["uncovered"]
    answerable_cases = sum(answerable.values())
    uncovered_cases = sum(uncovered.values())
    false_fallbacks = answerable["ambiguous"] + answerable["incorrect"]
    right = answerable["correct"] + uncovered["ambiguous"] + uncovered["incorrect"]
    return GraderEvaluation(
        accuracy=Rate(count=right, of=answerable_cases + uncovered_cases),
        false_fallback=Rate(count=false_fallbacks, of=answerable_cases),
        false_fallback_ambiguous=Rate(
            count=answerable["ambiguous"], of=answerable_cases
        ),
        false_fallback_incorrect=Rate(
            count=answerable["incorrect"], of=answerable_cases
        ),
        false_pass=Rate(count=uncovered["correct"], of=uncovered_cases),
        table=table,
        outcomes=outcomes,
        not_graded=not_graded,
    )


def run_retrieval_evaluation(
    cases: list[GoldenCase], *, corpus: Corpus, grader: Grader | None = None
) -> RetrievalEvaluation:
    """Retrieve, as the app does, for every case that has expected Provisions and expects no
    refusal, and rank those Provisions.

    With a `grader`, those cases and the poor-retrieval ones are also graded on what was
    retrieved, and the score is turned into a Verdict as the app does it. Nothing else of the
    corrective loop runs.
    """
    outcomes: list[RetrievalOutcome] = []
    grader_outcomes: list[GraderOutcome] = []
    for case in cases:
        measured = bool(case.expected_provisions) and not case.expect_refusal
        to_grade = grader is not None and (measured or _is_uncovered(case))
        if not (measured or to_grade):
            continue
        error = _golden_set_error(case, corpus)
        retrieved = [] if error else retrieve(case.query, corpus)
        if measured:
            outcomes.append(_rank(case, retrieved, error))
        if to_grade:
            grader_outcomes.append(_grade(case, retrieved, error, grader))
    grouped: dict[str, list[RetrievalOutcome]] = defaultdict(list)
    for o in outcomes:
        grouped[o.category].append(o)
    return RetrievalEvaluation(
        overall=_metrics(outcomes),
        by_category={c: _metrics(os) for c, os in grouped.items()},
        outcomes=outcomes,
        not_measured=len(cases) - len(outcomes),
        grader_evaluation=None
        if grader is None
        else _grader_evaluation(
            grader_outcomes, not_graded=len(cases) - len(grader_outcomes)
        ),
    )


def _split_errors[T: (RetrievalOutcome, GraderOutcome)](
    outcomes: list[T],
) -> tuple[list[T], list[T]]:
    """The outcomes that count, then those left out because of an error."""
    return (
        [o for o in outcomes if o.error is None],
        [o for o in outcomes if o.error is not None],
    )


def _excluded_lines(
    heading: str, excluded: list[RetrievalOutcome] | list[GraderOutcome]
) -> list[str]:
    if not excluded:
        return []
    return [heading, "", *(f"- {o.case_id}: {o.error}" for o in excluded), ""]


def _row(name: str, m: RetrievalMetrics) -> str:
    shares = (m.recall_at_5, m.recall_at_10, m.recall_all, m.hit_at_5, m.hit_at_10)
    mrr = "n/a" if m.mrr is None else f"{m.mrr:.2f}"
    cells = [name, str(m.cases), *map(_pct, shares), mrr]
    return f"| {' | '.join(cells)} |"


def _ranks_cell(o: RetrievalOutcome) -> str:
    return "; ".join(
        f"{format_ref(e.provision.act, e.provision.number)}: {e.rank or 'not retrieved'}"
        for e in o.expected
    )


def render_retrieval_report(
    result: RetrievalEvaluation, *, run_date: date, embedding_model: str
) -> str:
    """The retrieval evaluation as a report section: what was run, the figures overall and by
    category, then the rank of every expected Provision in every case."""
    scored, excluded = _split_errors(result.outcomes)
    categories = dict.fromkeys(o.category for o in result.outcomes)
    out = [
        RETRIEVAL.title,
        "",
        (
            f"Run on {run_date.isoformat()} with the embedding model {embedding_model}. "
            f"Categories: {', '.join(categories) or 'none'}. "
            f"Cases measured: {len(scored)}. Excluded: {len(excluded)}. Selected but not "
            "measured (they have no expected Provisions or expect a refusal): "
            f"{result.not_measured}."
        ),
        "",
        (
            "The app's own retrieval is run on each Query, with no LLM call. A rank is "
            "a position in the list it returns: Provisions named in the Query, then the "
            "semantic matches with superseded ones behind, then any Superseding provisions "
            "pulled in. Recall@k is the share of a case's expected Provisions in the first k, "
            "hit@k whether at least one is there, and MRR 1 divided by the rank of the first "
            "one (0 if none is retrieved). Each is averaged over cases. Every listed expected "
            "Provision counts as wanted, so where a case lists alternatives, recall reads "
            "lower than hit@k."
        ),
        "",
        "| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) | Hit@5 | Hit@10 | MRR |",
        "|---|---|---|---|---|---|---|---|",
        _row("Overall", result.overall),
        *(_row(c, m) for c, m in result.by_category.items()),
        "",
        "| Case | Retrieved | Expected Provisions: rank |",
        "|---|---|---|",
        *(f"| {o.case_id} | {o.retrieved} | {_ranks_cell(o)} |" for o in scored),
        "",
    ]
    out += _excluded_lines("Excluded from every figure:", excluded)
    out.append(RETRIEVAL.end)
    return "\n".join(out) + "\n"


def _label_name(label: Label) -> str:
    return label.replace("_", " ")


def _rate_cell(rate: Rate) -> str:
    if rate.share is None:
        return "n/a (no cases)"
    return f"{_pct(rate.share)} ({rate.count} of {rate.of})"


def render_grader_report(
    result: GraderEvaluation,
    *,
    run_date: date,
    embedding_model: str,
    gemini_model: str,
    fallback_model: str | None,
) -> str:
    """The Grader evaluation as a report section: what was run, the rates, the table of label
    against Verdict, then the score and Verdict of every graded case."""
    graded, excluded = _split_errors(result.outcomes)
    categories = dict.fromkeys(o.category for o in result.outcomes)
    per_label = ", ".join(
        f"{sum(result.table[label].values())} {_label_name(label)}"
        for label in get_args(Label)
    )
    fallback = (
        f"{fallback_model} as its fallback (a call the first cannot serve goes to it, so "
        "one run can mix the two)"
        if fallback_model
        else "no fallback model"
    )
    rates = (
        ("Grader accuracy", result.accuracy),
        ("False Fallback rate", result.false_fallback),
        ("False Fallback rate: ambiguous", result.false_fallback_ambiguous),
        ("False Fallback rate: incorrect", result.false_fallback_incorrect),
        ("False pass rate", result.false_pass),
    )
    out = [
        GRADER.title,
        "",
        (
            f"Run on {run_date.isoformat()} with the embedding model {embedding_model} and "
            f"the Gemini model {gemini_model}, with {fallback}. "
            f"Categories: {', '.join(categories) or 'none'}. "
            f"Cases graded: {len(graded)} ({per_label}). Excluded: {len(excluded)}. "
            "Selected but not graded (they are out of scope, expect a refusal, or have no "
            f"expected Provisions): {result.not_graded}."
        ),
        "",
        (
            "The Grader scores the Provisions the app retrieves for each Query, and the "
            "app's thresholds turn the score into a Verdict: correct at "
            f"{CORRECT_THRESHOLD} or more, incorrect at {INCORRECT_THRESHOLD} or less, "
            "otherwise ambiguous. The scope check, query rewriter, Fallback, generation and "
            "Citation check do not run. A case is answerable when at least one expected "
            "Provision was retrieved (the right Verdict is correct), uncovered when it is a "
            "poor-retrieval case (the right Verdict is ambiguous or incorrect, either of "
            "which triggers the Fallback), and a retrieval miss when no expected Provision "
            "was retrieved (listed, but in no rate). Grader accuracy is the share of "
            "answerable and uncovered cases with a right Verdict, the false Fallback rate "
            "the share of answerable cases whose Verdict is not correct, and the false pass "
            "rate the share of uncovered cases whose Verdict is correct. Answerable is a "
            "proxy: a retrieved expected Provision may not be enough to answer."
        ),
        "",
        "| Metric | Result |",
        "|---|---|",
        *(f"| {name} | {_rate_cell(rate)} |" for name, rate in rates),
        "",
        f"| Label | {' | '.join(v.capitalize() for v in get_args(Verdict))} |",
        "|---|---|---|---|",
        *(
            f"| {_label_name(label)} | {' | '.join(str(n) for n in row.values())} |"
            for label, row in result.table.items()
        ),
        "",
        "Scores are shown to two decimals; each Verdict comes from the unrounded score.",
        "",
        "| Case | Label | Score | Verdict |",
        "|---|---|---|---|",
        *(
            f"| {o.case_id} | {_label_name(o.label)} | {o.score:.2f} | {o.verdict} |"
            for o in graded
        ),
        "",
    ]
    out += _excluded_lines("Excluded from every Grader figure:", excluded)
    out.append(GRADER.end)
    return "\n".join(out) + "\n"
