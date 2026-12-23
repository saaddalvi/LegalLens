from collections.abc import Sequence

from pydantic import BaseModel

from ..core.llm import DraftPoint, ProvisionRef
from ..core.models import Citation, FallbackSource, Point, Provision, ProvisionKey
from ..law.corpus import Corpus


class CitationCheckResult(BaseModel):
    """Verdict on a generation's Citations against the Corpus."""

    valid: list[Citation]
    hallucinated: list[ProvisionRef]

    @property
    def all_valid(self) -> bool:
        return not self.hallucinated


def check_citations(
    citations: list[ProvisionRef], *, corpus: Corpus
) -> CitationCheckResult:
    """Verify every cited Provision is present in the Corpus.

    Reused by the evaluation harness (ticket 11) to report citation validity.
    """
    valid: list[Citation] = []
    hallucinated: list[ProvisionRef] = []
    seen: set[tuple[str, str]] = set()
    for ref in citations:
        if (ref.act, ref.number) in seen:
            continue
        seen.add((ref.act, ref.number))
        provision = corpus.get(ref.act, ref.number)
        if provision is None:
            hallucinated.append(ref)
        else:
            valid.append(Citation(**provision.model_dump()))
    return CitationCheckResult(valid=valid, hallucinated=hallucinated)


class CheckedPoints(BaseModel):
    """Points with only the sources the model was shown, and what was wrong with the rest."""

    # One per DraftPoint, in the same order; `clauses` is left empty.
    points: list[Point]
    citations: list[Citation]  # shown and named, in order of first appearance
    hallucinated: list[ProvisionRef]  # not in the Corpus
    unshown: bool  # a Provision or web source that was not shown was dropped


def check_points(
    points: Sequence[DraftPoint],
    *,
    corpus: Corpus,
    provisions: Sequence[Provision],
    sources: Sequence[FallbackSource],
) -> CheckedPoints:
    """Keep each Point's sources that are among the `provisions` and `sources` the model was
    shown, and drop the rest.

    When no Provision was shown, one named anyway is dropped without being reported.
    """
    shown = {(p.act, p.number): p for p in provisions}
    checked: list[Point] = []
    citations: dict[tuple[str, str], Citation] = {}
    hallucinated: dict[tuple[str, str], ProvisionRef] = {}
    unshown = False
    for point in points:
        # Dicts, not sets: a source named twice counts once, and the order is kept.
        keys: dict[tuple[str, str], ProvisionKey] = {}
        urls: dict[str, None] = {}
        for ref in point.citations:
            key = (ref.act, ref.number)
            if provision := shown.get(key):
                keys[key] = ProvisionKey(act=ref.act, number=ref.number)
                citations.setdefault(key, Citation(**provision.model_dump()))
            elif not shown:
                continue
            elif corpus.get(*key):
                unshown = True
            else:
                hallucinated.setdefault(key, ref)
        for source_id in point.web_sources:
            if 1 <= source_id <= len(sources):  # ids are listed from 1
                urls[sources[source_id - 1].url] = None
            else:
                unshown = True
        checked.append(
            Point(text=point.text, citations=list(keys.values()), web=list(urls))
        )
    return CheckedPoints(
        points=checked,
        citations=list(citations.values()),
        hallucinated=list(hallucinated.values()),
        unshown=unshown,
    )
