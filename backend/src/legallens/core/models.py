from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Status = Literal["in_force", "repealed", "model"]
ResponseType = Literal["answer", "refusal"]
# Where an answer's support came from; "none" when no source supports it, as for a "cannot answer"
# message or a refusal. The Corpus counts only when the answer has a Citation, and the Contract only
# when it has a Clause reference (the "contract" values); the Fallback counts whenever its sources
# were given to the model.
TrustLabel = Literal[
    "corpus",
    "fallback",
    "corpus_and_fallback",
    "contract",
    "contract_and_corpus",
    "contract_and_fallback",
    "contract_corpus_and_fallback",
    "none",
]


# When the old criminal codes gave way to the BNS, the BNSS and the BSA. Other repealed
# Provisions have other dates, so none is given for them.
REPEAL_DATE = "1 July 2024"
_REPEALED_CODES = {
    "Indian Penal Code",
    "Code of Criminal Procedure",
    "Indian Evidence Act",
}


def repeal_date(act: str) -> str | None:
    """The day `act` was repealed, for the three old criminal codes only."""
    return REPEAL_DATE if act in _REPEALED_CODES else None


class ProvisionKey(BaseModel):
    """Which Provision: enough to find it, without its text."""

    act: str
    number: str


class Provision(BaseModel):
    """One Chunk: a Provision as stored for retrieval (ADR 0002)."""

    act: str
    chapter: str
    number: str
    status: Status
    text: str
    # References are "<Act> <number>", "; "-separated when several (see refs.py).
    superseded_by: str | None = None  # set on a repealed Provision
    supersedes: str | None = None  # set on an in-force Provision: its old equivalent


class Citation(BaseModel):
    act: str
    chapter: str
    number: str
    status: Status
    text: str  # verbatim English Provision text, always taken from the Corpus
    superseded_by: str | None = None
    supersedes: str | None = None


class FallbackSource(BaseModel):
    title: str
    url: str
    snippet: str


class Point(BaseModel):
    """One paragraph of an answer, with the sources the model says it rests on. Each was shown
    to the model for this Query; that it states what the Point says is not checked."""

    text: str
    citations: list[ProvisionKey] = []
    clauses: list[str] = []  # numbers of the user's Contract's Clauses
    web: list[str] = []  # urls, each one of the answer's fallback_sources

    @property
    def has_source(self) -> bool:
        return bool(self.citations or self.clauses or self.web)


class AskResponse(BaseModel):
    response_type: ResponseType = "answer"
    refusal_reason: str | None = None
    suggested_reformulation: str | None = None
    answer: str
    answer_language: str
    trust_label: TrustLabel
    citations: list[Citation]
    fallback_sources: list[FallbackSource]
    # Empty for a refusal, a "cannot answer" message and an answer saved before Points were
    # recorded.
    points: list[Point] = []


class ClauseReference(BaseModel):
    """A Clause of the user's Contract, quoted: the number and its verbatim stored text."""

    number: str
    text: str


class ContractAnswer(AskResponse):
    """An answer in a Contract conversation: an AskResponse that also quotes the Clauses of the
    user's Contract it rests on, each with its verbatim stored text."""

    clause_references: list[ClauseReference] = []
    # A Query about neither the Contract nor its law: the user is pointed to /ask.
    redirect_to_ask: bool = False


class ConversationTurn(BaseModel):
    """One Query in a Contract conversation and the answer it got."""

    query: str
    response: ContractAnswer


class LawTurn(BaseModel):
    """One Query in a Law conversation and the answer it got."""

    query: str
    response: AskResponse


class ConversationRef(BaseModel):
    """A Conversation, named by its first Query."""

    id: str
    title: str


class ConversationSummary(ConversationRef):
    """A Conversation as listed: a Law conversation on Ask, a Contract conversation on its
    Contract."""

    created_at: datetime
    updated_at: datetime  # when its latest Query was answered
