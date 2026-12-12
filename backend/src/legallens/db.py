"""The features' tables and queries, composed into the one `Database`.

Core owns the engine, the users and usage tables and the queries tied to no feature
(`core.database`). Contracts and Law conversations each add their tables and queries here as a
mixin; `Database` is the three together, with one constructor and one set of methods.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Text,
    Uuid,
    delete,
    func,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from sqlalchemy.orm import Mapped, mapped_column

from .ask.database import (
    LawConversationQueries,
    conversation_title,
    messages,
    turns,
)
from .clauses import ClausePiece, count_clauses
from .core.database import Base, CoreDatabase
from .core.models import (
    ContractAnswer,
    ConversationRef,
    ConversationSummary,
    ConversationTurn,
)
from .models import ClauseOut, ContractBrief, ContractDetail, ContractSummary

EMBEDDING_DIMENSIONS = 1024  # gemini-embedding-2 asked for 1024 dimensions (ADR 0007)


class Contract(Base):
    __tablename__ = "contracts"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(
        Text
    )  # the extracted text; the file is never kept
    page_count: Mapped[int] = mapped_column(Integer)
    # The Contract brief; null for a Contract uploaded before briefs existed.
    brief: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Clause(Base):
    """One piece of one Clause: a long Clause is several rows with the same number."""

    __tablename__ = "clauses"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    contract_id: Mapped[str] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    number: Mapped[str] = mapped_column(Text)
    heading: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    piece: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))


class Conversation(Base):
    """One Contract conversation. It exists only once it has a Query and its answer."""

    __tablename__ = "contract_conversations"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True)
    contract_id: Mapped[str] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ContractMessage(Base):
    """One message of a Contract conversation: a Query or its answer."""

    __tablename__ = "contract_messages"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    contract_id: Mapped[str] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("contract_conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


@dataclass(frozen=True)
class ClauseHit:
    """A stored piece of a Clause found by similarity search."""

    number: str
    heading: str
    text: str
    piece: int


def _owned_conversation(user_id: str, contract_id: str, conversation_id: str) -> tuple:
    """The conditions under which a Contract conversation is this one, on this Contract, and
    the user's. Every read and write of one conversation goes through them."""
    return (
        Conversation.id == conversation_id,
        Conversation.contract_id == contract_id,
        Contract.id == Conversation.contract_id,
        Contract.user_id == user_id,
    )


class ContractQueries:
    """The Contract, Clause and Contract conversation queries."""

    engine: AsyncEngine

    async def add_contract(
        self,
        user_id: str,
        *,
        title: str,
        text: str,
        page_count: int,
        pieces: list[ClausePiece],
        vectors: list[list[float]],
        brief: ContractBrief,
    ) -> str:
        """Stores a Contract with its brief and all its Clause pieces in one transaction;
        returns its id."""
        contract_id = str(uuid.uuid4())
        async with self.engine.begin() as conn:
            await conn.execute(
                insert(Contract).values(
                    id=contract_id,
                    user_id=user_id,
                    title=title,
                    text=text,
                    page_count=page_count,
                    brief=brief.model_dump(mode="json"),
                )
            )
            await conn.execute(
                insert(Clause),
                [
                    {
                        "contract_id": contract_id,
                        "number": p.number,
                        "heading": p.heading,
                        "text": p.text,
                        "piece": p.piece,
                        "embedding": v,
                    }
                    for p, v in zip(pieces, vectors, strict=True)
                ],
            )
        return contract_id

    async def list_contracts(self, user_id: str) -> list[ContractSummary]:
        """The user's own Contracts, newest first."""
        numbers = (
            select(func.array_agg(Clause.number))
            .where(Clause.contract_id == Contract.id)
            .scalar_subquery()
        )
        async with self.engine.connect() as conn:
            rows = await conn.execute(
                select(
                    Contract.id,
                    Contract.title,
                    Contract.created_at,
                    Contract.page_count,
                    numbers.label("numbers"),
                )
                .where(Contract.user_id == user_id)
                .order_by(Contract.created_at.desc())
            )
            return [
                ContractSummary(
                    id=r.id,
                    title=r.title,
                    created_at=r.created_at,
                    page_count=r.page_count,
                    clause_count=count_clauses(r.numbers or []),
                )
                for r in rows
            ]

    async def get_contract(
        self, user_id: str, contract_id: str
    ) -> ContractDetail | None:
        """A Contract with its brief, its Clauses and its list of Contract conversations, or
        None when it does not exist or is not the user's."""
        async with self.engine.connect() as conn:
            head = (
                await conn.execute(
                    select(Contract).where(
                        Contract.id == contract_id, Contract.user_id == user_id
                    )
                )
            ).one_or_none()
            if head is None:
                return None
            pieces = await conn.execute(
                select(Clause.number, Clause.heading, Clause.text)
                .where(Clause.contract_id == contract_id)
                .order_by(Clause.id)
            )
            listed = await conn.execute(
                select(
                    Conversation.id,
                    Conversation.title,
                    Conversation.created_at,
                    Conversation.updated_at,
                )
                .where(Conversation.contract_id == contract_id)
                .order_by(
                    Conversation.updated_at.desc(), Conversation.created_at.desc()
                )
            )
            conversations = [ConversationSummary(**r._mapping) for r in listed]
        clauses: dict[str, ClauseOut] = {}
        for number, heading, text in pieces:
            if number in clauses:  # a later piece of the same Clause
                clauses[number].text += text
            else:
                clauses[number] = ClauseOut(number=number, heading=heading, text=text)
        return ContractDetail(
            id=head.id,
            title=head.title,
            created_at=head.created_at,
            page_count=head.page_count,
            clause_count=count_clauses(clauses),
            clauses=list(clauses.values()),
            brief=ContractBrief.model_validate(head.brief) if head.brief else None,
            conversations=conversations,
        )

    async def search_clauses(
        self, user_id: str, contract_id: str, vector: list[float], k: int = 5
    ) -> list[ClauseHit]:
        """The k Clause pieces of one Contract closest to `vector`. Only that Contract's
        pieces, and only if it is the user's, are ever searched."""
        async with self.engine.connect() as conn:
            rows = await conn.execute(
                select(Clause.number, Clause.heading, Clause.text, Clause.piece)
                .join(Contract, Contract.id == Clause.contract_id)
                .where(Contract.id == contract_id, Contract.user_id == user_id)
                .order_by(Clause.embedding.cosine_distance(vector))
                .limit(k)
            )
            return [ClauseHit(*r) for r in rows]

    async def owns_contract(self, user_id: str, contract_id: str) -> bool:
        async with self.engine.connect() as conn:
            found = await conn.execute(
                select(Contract.id).where(
                    Contract.id == contract_id, Contract.user_id == user_id
                )
            )
            return found.first() is not None

    async def get_clauses(self, user_id: str, contract_id: str) -> dict[str, str]:
        """Every Clause of the user's Contract with its whole verbatim text, in order. Empty
        when the Contract does not exist or is not the user's."""
        async with self.engine.connect() as conn:
            rows = await conn.execute(
                select(Clause.number, Clause.text)
                .join(Contract, Contract.id == Clause.contract_id)
                .where(Contract.id == contract_id, Contract.user_id == user_id)
                .order_by(Clause.id)
            )
            clauses: dict[str, str] = {}
            for number, text in rows:
                clauses[number] = clauses.get(number, "") + text
            return clauses

    async def get_conversation(
        self, user_id: str, contract_id: str, conversation_id: str
    ) -> list[ConversationTurn] | None:
        """A Contract conversation's Queries with their answers, oldest first, or None when it
        does not exist, belongs to another Contract or is not the user's."""
        async with self.engine.connect() as conn:
            if not await self._has_conversation(
                conn, user_id, contract_id, conversation_id
            ):
                return None
            rows = await conn.execute(
                select(ContractMessage.role, ContractMessage.payload)
                .where(ContractMessage.conversation_id == conversation_id)
                .order_by(ContractMessage.id)
            )
            return turns(rows, ConversationTurn)

    async def owns_conversation(
        self, user_id: str, contract_id: str, conversation_id: str
    ) -> bool:
        async with self.engine.connect() as conn:
            return await self._has_conversation(
                conn, user_id, contract_id, conversation_id
            )

    @staticmethod
    async def _has_conversation(
        conn: AsyncConnection, user_id: str, contract_id: str, conversation_id: str
    ) -> bool:
        found = await conn.execute(
            select(Conversation.id).where(
                *_owned_conversation(user_id, contract_id, conversation_id)
            )
        )
        return found.first() is not None

    async def delete_conversation(
        self, user_id: str, contract_id: str, conversation_id: str
    ) -> bool:
        """Deletes one Contract conversation; foreign keys cascade to its messages. False when
        it does not exist, belongs to another Contract or is not the user's."""
        async with self.engine.begin() as conn:
            deleted = await conn.execute(
                delete(Conversation)
                .where(*_owned_conversation(user_id, contract_id, conversation_id))
                .returning(Conversation.id)
            )
            return deleted.first() is not None

    async def recent_turns(
        self, user_id: str, contract_id: str, conversation_id: str, count: int
    ) -> list[ConversationTurn]:
        """The last `count` Queries of one Contract conversation with their answers, oldest
        first. Never another conversation's, and never someone else's."""
        turns = await self.get_conversation(user_id, contract_id, conversation_id)
        return turns[-count:] if turns and count > 0 else []

    async def add_turn(
        self,
        user_id: str,
        contract_id: str,
        conversation_id: str | None,
        query: str,
        response: ContractAnswer,
    ) -> ConversationRef:
        """Appends a Query and its answer to a Contract conversation, or starts one with them
        when `conversation_id` is None, all together or not at all. Returns the conversation.
        Raises LookupError when the Contract or the conversation is not the user's (or was just
        deleted)."""
        async with self.engine.begin() as conn:
            if conversation_id is None:
                owned = await conn.execute(
                    select(Contract.id).where(
                        Contract.id == contract_id, Contract.user_id == user_id
                    )
                )
                if owned.first() is None:
                    raise LookupError("no such Contract")
                conversation_id = str(uuid.uuid4())
                title = conversation_title(query)
                await conn.execute(
                    insert(Conversation).values(
                        id=conversation_id, contract_id=contract_id, title=title
                    )
                )
            else:
                # Moves it to the head of the list, and locks it against a delete until commit.
                touched = await conn.execute(
                    update(Conversation)
                    .where(*_owned_conversation(user_id, contract_id, conversation_id))
                    .values(updated_at=func.now())
                    .returning(Conversation.title)
                )
                title = touched.scalar_one_or_none()
                if title is None:
                    raise LookupError("no such Contract conversation")
            await conn.execute(
                insert(ContractMessage),
                [
                    {
                        "contract_id": contract_id,
                        "conversation_id": conversation_id,
                        **message,
                    }
                    for message in messages(query, response)
                ],
            )
        return ConversationRef(id=conversation_id, title=title)

    async def delete_contract(self, user_id: str, contract_id: str) -> bool:
        """Deletes the user's Contract; foreign keys cascade to its Clauses, vectors and
        Contract conversations. False when it does not exist or is not the user's."""
        async with self.engine.begin() as conn:
            deleted = await conn.execute(
                delete(Contract)
                .where(Contract.id == contract_id, Contract.user_id == user_id)
                .returning(Contract.id)
            )
            return deleted.first() is not None


class Database(ContractQueries, LawConversationQueries, CoreDatabase):
    """One object for every query, built the same way as before the split: `Database(url)` or
    `Database.from_env()`."""
