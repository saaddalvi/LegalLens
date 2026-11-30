"""Retrieval evaluation: where the app's own retrieval ranks each golden case's expected
Provisions. It calls no LLM and no Fallback, so it needs only a built Corpus.

Run it with `python -m legallens.evaluate --retrieval`.
"""

from collections import defaultdict
from datetime import date

from pydantic import BaseModel

from .corpus import Corpus
from .evaluation import Category, GoldenCase, _mean, _pct
from .evaluation_report import RETRIEVAL
from .llm import ProvisionRef
from .pipeline import retrieve
from .refs import format_ref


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


class RetrievalEvaluation(BaseModel):
    overall: RetrievalMetrics
    by_category: dict[str, RetrievalMetrics]
    outcomes: list[RetrievalOutcome]
    # Cases with no expected Provisions, or that expect a refusal: retrieval has no part in them.
    not_measured: int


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


def _evaluate_case(case: GoldenCase, corpus: Corpus) -> RetrievalOutcome:
    missing = [
        format_ref(p.act, p.number)
        for p in case.expected_provisions
        if corpus.get(p.act, p.number) is None
    ]
    if missing:
        return RetrievalOutcome(
            case_id=case.id,
            category=case.category,
            error=f"golden-set error: not in the Corpus: {', '.join(missing)}",
        )
    retrieved = retrieve(case.query, corpus)
    position = {(p.act, p.number): i for i, p in enumerate(retrieved, start=1)}
    return RetrievalOutcome(
        case_id=case.id,
        category=case.category,
        retrieved=len(retrieved),
        expected=[
            ExpectedRank(provision=p, rank=position.get((p.act, p.number)))
            for p in case.expected_provisions
        ],
    )


def run_retrieval_evaluation(
    cases: list[GoldenCase], *, corpus: Corpus
) -> RetrievalEvaluation:
    """Retrieve, as the app does, for every case that has expected Provisions and expects no
    refusal, and rank those Provisions."""
    selected = [c for c in cases if c.expected_provisions and not c.expect_refusal]
    outcomes = [_evaluate_case(case, corpus) for case in selected]
    grouped: dict[str, list[RetrievalOutcome]] = defaultdict(list)
    for o in outcomes:
        grouped[o.category].append(o)
    return RetrievalEvaluation(
        overall=_metrics(outcomes),
        by_category={c: _metrics(os) for c, os in grouped.items()},
        outcomes=outcomes,
        not_measured=len(cases) - len(selected),
    )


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
    scored = [o for o in result.outcomes if o.error is None]
    excluded = [o for o in result.outcomes if o.error is not None]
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
    if excluded:
        out += ["Excluded from every figure:", ""]
        out += [f"- {o.case_id}: {o.error}" for o in excluded]
        out.append("")
    out.append(RETRIEVAL.end)
    return "\n".join(out) + "\n"
