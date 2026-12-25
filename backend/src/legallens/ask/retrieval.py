"""Retrieval, and the Verdict on what it found. The Law pipeline and the evaluation both use it."""

from typing import Literal

from ..core.models import Provision
from ..law.corpus import Corpus
from ..law.refs import find_references, split_refs

TOP_K = 10  # the evaluation found expected Provisions ranked 6th-10th by the embeddings

# Verdict thresholds on the Grader's relevance score (recorded in ADR 0004).
CORRECT_THRESHOLD = 0.7
INCORRECT_THRESHOLD = 0.3

Verdict = Literal["correct", "ambiguous", "incorrect"]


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
