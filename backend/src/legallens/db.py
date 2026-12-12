"""Postgres on Neon: users, their Law conversations, their Contracts and the daily counts.

`/ask` and reading the law work with DATABASE_URL unset (ADR 0005); `/ask/stream`, which saves
what it answers, and the Contract explainer do not. `Database.from_env()` is None when no
database is configured.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Date,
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
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import NullPool

from .clauses import ClausePiece, count_clauses
from .core.models import (
    AskResponse,
    ContractAnswer,
    ConversationRef,
    ConversationSummary,
    ConversationTurn,
    LawTurn,
)
from .models import ClauseOut, ContractBrief, ContractDetail, ContractSummary

EMBEDDING_DIMENSIONS = 1024  # gemini-embedding-2 asked for 1024 dimensions (ADR 0007)
TITLE_CHARS = 60  # the longest title of a Conversation, the ellipsis included


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    # The Clerk user id. Later tables reference it with ON DELETE CASCADE.
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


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


class Usage(Base):
    """What one user has used on one UTC day, for the daily caps."""

    __tablename__ = "usage"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    contracts: Mapped[int] = mapped_column(Integer, server_default="0")
    queries: Mapped[int] = mapped_column(Integer, server_default="0")


def _turns[Turn: (ConversationTurn, LawTurn)](
    rows, turn_type: type[Turn]
) -> list[Turn]:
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


def _messages(query: str, response: AskResponse) -> list[dict]:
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


@dataclass(frozen=True)
class ClauseHit:
    """A stored piece of a Clause found by similarity search."""

    number: str
    heading: str
    text: str
    piece: int


def conversation_title(query: str) -> str:
    """A Conversation's title: its first Query on one line, shortened at a word
    boundary with an ellipsis when it is long."""
    text = " ".join(query.split())
    if len(text) <= TITLE_CHARS:
        return text
    end = text.rfind(" ", 0, TITLE_CHARS)
    return text[: end if end > 0 else TITLE_CHARS - 1] + "…"


def _owned_conversation(user_id: str, contract_id: str, conversation_id: str) -> tuple:
    """The conditions under which a Contract conversation is this one, on this Contract, and
    the user's. Every read and write of one conversation goes through them."""
    return (
        Conversation.id == conversation_id,
        Conversation.contract_id == contract_id,
        Contract.id == Conversation.contract_id,
        Contract.user_id == user_id,
    )


def _owned_law_conversation(user_id: str, conversation_id: str) -> tuple:
    """The conditions under which a Law conversation is this one and the user's. Every read and
    write of one goes through them."""
    return (
        LawConversation.id == conversation_id,
        LawConversation.user_id == user_id,
    )


def driver_url(url: str) -> str:
    """Neon hands out `postgresql://` (or `postgres://`) URLs; SQLAlchemy needs the psycopg driver named."""
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class Database:
    def __init__(self, url: str, *, pooled: bool = True):
        # pooled=False opens a connection per use, for tests that drive the app from
        # a fresh event loop on each request.
        self.engine: AsyncEngine = create_async_engine(
            driver_url(url),
            pool_pre_ping=True,  # Neon suspends idle computes and drops their connections
            **({} if pooled else {"poolclass": NullPool}),
        )
        self._known: set[str] = set()

    @classmethod
    def from_env(cls) -> Database | None:
        url = os.environ.get("DATABASE_URL", "").strip()
        return cls(url) if url else None

    async def ensure_user(self, user_id: str) -> None:
        """Creates the users row the first time a user is seen; a no-op after that."""
        if user_id in self._known:
            return
        async with self.engine.begin() as conn:
            await conn.execute(insert(User).values(id=user_id).on_conflict_do_nothing())
        self._known.add(user_id)

    async def delete_user(self, user_id: str) -> None:
        """Deletes the user; foreign keys cascade to everything of theirs."""
        self._known.discard(user_id)
        async with self.engine.begin() as conn:
            await conn.execute(delete(User).where(User.id == user_id))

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
            return _turns(rows, ConversationTurn)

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
                    for message in _messages(query, response)
                ],
            )
        return ConversationRef(id=conversation_id, title=title)

    async def ping(self) -> None:
        """Raises when the database cannot be reached."""
        async with self.engine.connect() as conn:
            await conn.execute(select(1))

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
        return _turns(rows, LawTurn) if rows else None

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
                    for message in _messages(query, response)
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

    async def reserve(self, user_id: str, kind: str, day: date, cap: int) -> bool:
        """Counts one more `kind` ("contracts" or "queries") for the user on `day` unless they
        are at `cap`. One atomic statement, so concurrent requests cannot pass the cap."""
        column = Usage.contracts if kind == "contracts" else Usage.queries
        async with self.engine.begin() as conn:
            row = await conn.execute(
                insert(Usage)
                .values(user_id=user_id, day=day, **{kind: 1})
                .on_conflict_do_update(
                    index_elements=[Usage.user_id, Usage.day],
                    set_={kind: column + 1},
                    where=column < cap,
                )
                .returning(column)
            )
            return row.first() is not None

    async def release(self, user_id: str, kind: str, day: date) -> None:
        """Gives back one `reserve`, for an upload that was refused or failed."""
        column = Usage.contracts if kind == "contracts" else Usage.queries
        async with self.engine.begin() as conn:
            await conn.execute(
                update(Usage)
                .where(Usage.user_id == user_id, Usage.day == day)
                .values({kind: func.greatest(column - 1, 0)})
            )

    async def dispose(self) -> None:
        await self.engine.dispose()
