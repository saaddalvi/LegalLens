"""The Law conversation tables and queries, and the helpers every Conversation shares: its
title, and how a Query and its answer are saved and read back as messages."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Text,
    Uuid,
    delete,
    func,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from ..core.models import (
    AskResponse,
    ConversationRef,
    ConversationSummary,
    ConversationTurn,
    LawTurn,
)

TITLE_CHARS = 60  # the longest title of a Conversation, the ellipsis included


class LawConversation(Base):
    """One Law conversation. It exists only once it has a Query and its answer."""

    __tablename__ = "law_conversations"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LawMessage(Base):
    """One message of a Law conversation: a Query or its answer."""

    __tablename__ = "law_messages"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("law_conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


def turns[Turn: (ConversationTurn, LawTurn)](rows, turn_type: type[Turn]) -> list[Turn]:
    """The Queries and answers among a Conversation's messages, oldest answer first.
    A Query and its answer share a `turn` id, so two Queries saved at once are never mixed up."""
    queries: dict[str, str] = {}
    answered: list[tuple[str, dict]] = []
    for role, payload in rows:
        if role == "user":
            queries[payload["turn"]] = payload["text"]
        else:
            answered.append((payload["turn"], payload["response"]))
    return [
        turn_type.model_validate({"query": queries[turn], "response": response})
        for turn, response in answered
        if turn in queries
    ]


def messages(query: str, response: AskResponse) -> list[dict]:
    """The two messages a Query and its answer are saved as."""
    turn = str(uuid.uuid4())
    return [
        {"role": "user", "payload": {"type": "query", "turn": turn, "text": query}},
        {
            "role": "assistant",
            "payload": {
                "type": "answer",
                "turn": turn,
                "response": response.model_dump(mode="json"),
            },
        },
    ]


def conversation_title(query: str) -> str:
    """A Conversation's title: its first Query on one line, shortened at a word
    boundary with an ellipsis when it is long."""
    text = " ".join(query.split())
    if len(text) <= TITLE_CHARS:
        return text
    end = text.rfind(" ", 0, TITLE_CHARS)
    return text[: end if end > 0 else TITLE_CHARS - 1] + "…"


def _owned_law_conversation(user_id: str, conversation_id: str) -> tuple:
    """The conditions under which a Law conversation is this one and the user's. Every read and
    write of one goes through them."""
    return (
        LawConversation.id == conversation_id,
        LawConversation.user_id == user_id,
    )


class LawConversationQueries:
    """The Law conversation queries."""

    engine: AsyncEngine

    async def list_law_conversations(self, user_id: str) -> list[ConversationSummary]:
        """The user's Law conversations, the latest asked in first."""
        async with self.engine.connect() as conn:
            rows = await conn.execute(
                select(
                    LawConversation.id,
                    LawConversation.title,
                    LawConversation.created_at,
                    LawConversation.updated_at,
                )
                .where(LawConversation.user_id == user_id)
                .order_by(
                    LawConversation.updated_at.desc(),
                    LawConversation.created_at.desc(),
                )
            )
            return [ConversationSummary(**r._mapping) for r in rows]

    async def delete_law_conversation(self, user_id: str, conversation_id: str) -> bool:
        """Deletes one Law conversation; foreign keys cascade to its messages. False when it
        does not exist or is not the user's."""
        async with self.engine.begin() as conn:
            deleted = await conn.execute(
                delete(LawConversation)
                .where(*_owned_law_conversation(user_id, conversation_id))
                .returning(LawConversation.id)
            )
            return deleted.first() is not None

    async def get_law_conversation(
        self, user_id: str, conversation_id: str
    ) -> list[LawTurn] | None:
        """A Law conversation's Queries with their answers, oldest first, or None when it does
        not exist or is not the user's."""
        async with self.engine.connect() as conn:
            rows = (
                await conn.execute(
                    select(LawMessage.role, LawMessage.payload)
                    .join(
                        LawConversation,
                        LawConversation.id == LawMessage.conversation_id,
                    )
                    .where(*_owned_law_conversation(user_id, conversation_id))
                    .order_by(LawMessage.id)
                )
            ).all()
        # A conversation is saved with its first Query, so one without messages is not there.
        return turns(rows, LawTurn) if rows else None

    async def add_law_turn(
        self,
        user_id: str,
        conversation_id: str | None,
        query: str,
        response: AskResponse,
    ) -> ConversationRef:
        """Appends a Query and its answer to a Law conversation, or starts one with them when
        `conversation_id` is None, all together or not at all. Returns the conversation. Raises
        LookupError when the conversation is not the user's (or was just deleted)."""
        async with self.engine.begin() as conn:
            if conversation_id is None:
                conversation_id = str(uuid.uuid4())
                title = conversation_title(query)
                await conn.execute(
                    insert(LawConversation).values(
                        id=conversation_id, user_id=user_id, title=title
                    )
                )
            else:
                # Marks it as the latest, and locks it against a delete until commit.
                touched = await conn.execute(
                    update(LawConversation)
                    .where(*_owned_law_conversation(user_id, conversation_id))
                    .values(updated_at=func.now())
                    .returning(LawConversation.title)
                )
                title = touched.scalar_one_or_none()
                if title is None:
                    raise LookupError("no such Law conversation")
            await conn.execute(
                insert(LawMessage),
                [
                    {"conversation_id": conversation_id, **message}
                    for message in messages(query, response)
                ],
            )
        return ConversationRef(id=conversation_id, title=title)
