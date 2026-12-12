from pydantic import BaseModel, Field, field_validator

from ..core.models import AskResponse

__all__ = ["AskRequest", "AskResponse", "ConversationAskRequest"]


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
