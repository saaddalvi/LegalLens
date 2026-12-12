from pydantic import BaseModel

from ..core.models import Status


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
