from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from .core.models import (
    Citation,
    ClauseReference,
    ConversationSummary,
    Status,
)


class ActSummary(BaseModel):
    act: str
    provisions: int


class ProvisionSummary(BaseModel):
    """A Provision as listed in its Act's index: no full text, just its first line."""

    number: str
    chapter: str
    status: Status
    snippet: str


class ActIndex(BaseModel):
    act: str
    provisions: list[ProvisionSummary]


class AskRequest(BaseModel):
    query: str = Field(max_length=2000)

    @field_validator("query")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("query must not be blank")
        return v


class ConversationAskRequest(AskRequest):
    """A Query to be saved to a Conversation: without `conversation_id` it starts one; with
    it, it continues that one."""

    conversation_id: str | None = None


class ClauseOut(BaseModel):
    """A Clause of a Contract. Its text is verbatim; pieces of a long Clause are rejoined."""

    number: str
    heading: str
    text: str


class BriefTerm(BaseModel):
    label: str
    value: str
    clause: str  # a Clause number that exists in the Contract


class Obligation(BaseModel):
    text: str
    clauses: list[str]  # Clause numbers that exist in the Contract


class PartyObligations(BaseModel):
    party: str
    obligations: list[Obligation]


class FlaggedClause(BaseModel):
    """A Clause that differs from what Indian law provides. Always has a Clause reference and
    at least one Citation verified against the Corpus."""

    clause_reference: ClauseReference
    how_it_differs: str
    citations: list[Citation]


class ContractBrief(BaseModel):
    """The structured explanation of a Contract. Every Clause number in it is one of the
    Contract's own, and every Citation was checked against the Corpus."""

    parties: list[str]
    purpose: str
    key_terms: list[BriefTerm]
    obligations: list[PartyObligations]
    flagged_clauses: list[FlaggedClause]


class ContractSummary(BaseModel):
    id: str
    title: str
    created_at: datetime
    page_count: int
    clause_count: int


class ContractDetail(ContractSummary):
    clauses: list[ClauseOut]
    brief: ContractBrief | None = (
        None  # None for a Contract uploaded before briefs existed
    )
    conversations: list[ConversationSummary] = []  # the latest asked in first
