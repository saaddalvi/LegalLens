from typing import Protocol

from fastapi import APIRouter, HTTPException

from ..core.models import Provision
from .corpus import Corpus
from .models import ActIndex, ActSummary, ProvisionSummary

SNIPPET_CHARS = 160


def _first_line(text: str) -> str:
    """The first non-empty line of a Provision, cut to fit an index listing."""
    line = next((ln.strip() for ln in text.split("\n") if ln.strip()), "")
    return line if len(line) <= SNIPPET_CHARS else line[: SNIPPET_CHARS - 1] + "…"


class BrowseContext(Protocol):
    """What the browse router needs from the app's shared context."""

    def browse_corpus(self) -> Corpus: ...


def browse_router(ctx: BrowseContext) -> APIRouter:
    """Reading the law: Acts and Provisions."""
    router = APIRouter()

    # Reading the law makes no Gemini calls, so these routes are not rate limited.

    @router.get("/acts", response_model=list[ActSummary])
    def acts() -> list[ActSummary]:
        counts = ctx.browse_corpus().act_counts()
        return [ActSummary(act=a, provisions=counts[a]) for a in sorted(counts)]

    @router.get("/acts/{act}", response_model=ActIndex)
    def act_index(act: str) -> ActIndex:
        provisions = ctx.browse_corpus().list_act(act)
        if not provisions:
            raise HTTPException(404, "No such Act in the Corpus.")
        return ActIndex(
            act=act,
            provisions=[
                ProvisionSummary(
                    number=p.number,
                    chapter=p.chapter,
                    status=p.status,
                    snippet=_first_line(p.text),
                )
                for p in provisions
            ],
        )

    @router.get("/provision/{act}/{number}", response_model=Provision)
    def provision(act: str, number: str) -> Provision:
        c = ctx.browse_corpus()
        # The letter in a number such as "21A" may be typed in either case.
        found = c.get(act, number) or c.get(act, number.upper())
        if found is None:
            raise HTTPException(404, "No such Provision in the Corpus.")
        return found

    return router
