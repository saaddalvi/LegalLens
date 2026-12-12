import asyncio
import logging
import threading
from contextlib import AbstractAsyncContextManager, suppress
from typing import Protocol

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..core.models import ConversationRef, ConversationSummary, LawTurn
from ..core.sse import NO_CONVERSATION, SSE_HEADERS, UNAVAILABLE, async_frames
from .answering import Answerer, Cancelled, Stage, StageFailed
from .models import AskRequest, AskResponse, ConversationAskRequest


class LawConversationStore(Protocol):
    """What the ask router needs from the database."""

    async def ensure_user(self, user_id: str) -> None: ...

    async def ping(self) -> None: ...

    async def list_law_conversations(
        self, user_id: str
    ) -> list[ConversationSummary]: ...

    async def get_law_conversation(
        self, user_id: str, conversation_id: str
    ) -> list[LawTurn] | None: ...

    async def add_law_turn(
        self,
        user_id: str,
        conversation_id: str | None,
        query: str,
        response: AskResponse,
    ) -> ConversationRef: ...

    async def delete_law_conversation(
        self, user_id: str, conversation_id: str
    ) -> bool: ...


class AskContext(Protocol):
    """What the ask router needs from the app's shared context."""

    current_user: object  # FastAPI dependency: the signed-in user id
    limit: object  # FastAPI dependency: the per-minute rate limit

    def get_answerer(self) -> Answerer: ...

    def require_database(self) -> LawConversationStore: ...

    def reaching_database(self) -> AbstractAsyncContextManager[None]: ...

    def require_uuids(self, missing: str, *ids: str) -> None: ...


def ask_router(ctx: AskContext) -> APIRouter:
    """Asking about the law: /ask, /ask/stream and Law conversations."""
    router = APIRouter()

    @router.post("/ask", response_model=AskResponse, dependencies=[Depends(ctx.limit)])
    def ask(req: AskRequest) -> AskResponse:
        try:
            return ctx.get_answerer().answer(req.query, endpoint="ask").response
        except StageFailed as exc:
            raise HTTPException(503, UNAVAILABLE) from exc

    @router.post("/ask/stream", dependencies=[Depends(ctx.limit)])
    async def ask_stream(
        req: ConversationAskRequest, user: str = Depends(ctx.current_user)
    ) -> StreamingResponse:
        """Answers a Query and saves it with its answer, streaming Stages and ending in
        `conversation` (the one it was saved to) and `answer`, or in `error`. Without
        `conversation_id` the Query starts a new Law conversation. A conversation that is not
        the caller's is a 404."""
        db = ctx.require_database()
        history: list[LawTurn] = []
        async with ctx.reaching_database():
            # Found out now, before any work, rather than when the answer cannot be saved.
            await db.ensure_user(user)
            if req.conversation_id is None:
                await db.ping()
            else:
                ctx.require_uuids(NO_CONVERSATION, req.conversation_id)
                found = await db.get_law_conversation(user, req.conversation_id)
                if found is None:
                    raise HTTPException(404, NO_CONVERSATION)
                history = found
        # 503 here, before any stream starts
        a = await asyncio.to_thread(ctx.get_answerer)

        loop = asyncio.get_running_loop()
        events: asyncio.Queue[tuple[str, dict] | None] = asyncio.Queue()
        cancelled = threading.Event()
        saved: list[ConversationRef] = []

        def send(event: tuple[str, dict] | None) -> None:
            # A closed loop means the server is stopping, and nobody is reading.
            with suppress(RuntimeError):
                loop.call_soon_threadsafe(events.put_nowait, event)

        def on_stage(stage: Stage) -> None:
            send(("stage", {"id": stage.id, "label": stage.label}))

        def save(response: AskResponse) -> None:
            adding = db.add_law_turn(user, req.conversation_id, req.query, response)
            saved.append(asyncio.run_coroutine_threadsafe(adding, loop).result())

        def work() -> None:
            try:
                answered = a.answer(
                    req.query,
                    endpoint="ask_stream",
                    history=history,
                    on_stage=on_stage,
                    cancel=cancelled,
                    save=save,
                )
                # Named first, so the client can move to the conversation's own address.
                send(("conversation", saved[0].model_dump(mode="json")))
                send(("answer", answered.response.model_dump(mode="json")))
            except Cancelled:
                pass  # the reader is gone
            except StageFailed as exc:
                send(("error", {"stage": exc.stage, "message": UNAVAILABLE}))
            except Exception as exc:  # noqa: BLE001
                logging.getLogger(__name__).error(
                    "answering failed outside a Stage: %s", type(exc).__name__
                )
                send(("error", {"stage": None, "message": UNAVAILABLE}))
            finally:
                send(None)

        # A thread of its own: answering takes many seconds and waits on this loop to save,
        # so on the shared pool it would hold up sign-in checks and could block the save.
        threading.Thread(target=work, daemon=True).start()
        # The client leaving stops the work at its next Stage; nothing is saved then.
        return StreamingResponse(
            async_frames(events, cancelled.set),
            media_type="text/event-stream",
            headers=SSE_HEADERS,
        )

    @router.get("/ask/conversations", response_model=list[ConversationSummary])
    async def list_law_conversations(user: str = Depends(ctx.current_user)):
        """The caller's Law conversations, the latest asked in first."""
        db = ctx.require_database()
        async with ctx.reaching_database():
            return await db.list_law_conversations(user)

    @router.get("/ask/conversations/{conversation_id}", response_model=list[LawTurn])
    async def get_law_conversation(
        conversation_id: str, user: str = Depends(ctx.current_user)
    ):
        """The Queries and answers of one Law conversation, oldest first. 404 for one that is
        not the caller's, so its existence is not revealed."""
        db = ctx.require_database()
        ctx.require_uuids(NO_CONVERSATION, conversation_id)
        async with ctx.reaching_database():
            turns = await db.get_law_conversation(user, conversation_id)
        if turns is None:
            raise HTTPException(404, NO_CONVERSATION)
        return turns

    @router.delete("/ask/conversations/{conversation_id}", status_code=204)
    async def delete_law_conversation(
        conversation_id: str, user: str = Depends(ctx.current_user)
    ):
        """Deletes one Law conversation. 404 for one that is not the caller's, so its
        existence is not revealed."""
        db = ctx.require_database()
        ctx.require_uuids(NO_CONVERSATION, conversation_id)
        async with ctx.reaching_database():
            deleted = await db.delete_law_conversation(user, conversation_id)
        if not deleted:
            raise HTTPException(404, NO_CONVERSATION)

    return router
