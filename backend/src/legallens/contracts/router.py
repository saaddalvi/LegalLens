import asyncio
import logging
import threading
from collections.abc import Coroutine
from contextlib import suppress
from datetime import date
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from starlette.formparsers import MultiPartParser

from ..ask.answering import Cancelled, Stage, StageFailed
from ..ask.models import ConversationAskRequest
from ..ask.request_log import RequestLog
from ..core.models import ContractAnswer, ConversationRef, ConversationTurn
from ..core.sse import (
    NO_CONVERSATION,
    SSE_HEADERS,
    UNAVAILABLE,
    async_frames,
    single_event_response,
)
from .answering import ContractAnswerer, ContractStore
from .database import ClauseHit, ContractQueries
from .intake import MAX_UPLOAD_BYTES, ContractIntake, Refused, Source
from .models import ContractDetail, ContractSummary

# Starlette spools an uploaded file to a temp file on disk once it passes 1MB. A Contract is
# private and its file is never kept (spec: "Upload endpoint"), so keep uploads up to the size
# limit in memory instead.
MultiPartParser.spool_max_size = MAX_UPLOAD_BYTES + 1

NO_CONTRACT = "No such Contract."


def _refusal(r: Refused) -> dict:
    return {"reason": r.code, "message": r.message}


class _LoopClauses:
    """The async database's Clause reads, for the thread that answers: each call is handed to
    the event loop, which the database's connections belong to."""

    def __init__(self, db: ContractQueries, loop: asyncio.AbstractEventLoop):
        self._db, self._loop = db, loop

    def _wait[T](self, call: Coroutine[object, object, T]) -> T:
        return asyncio.run_coroutine_threadsafe(call, self._loop).result()

    def search_clauses(
        self, user_id: str, contract_id: str, vector: list[float], k: int = 5
    ) -> list[ClauseHit]:
        return self._wait(self._db.search_clauses(user_id, contract_id, vector, k))

    def get_clauses(self, user_id: str, contract_id: str) -> dict[str, str]:
        return self._wait(self._db.get_clauses(user_id, contract_id))


class ContractsContext(Protocol):
    """What the contracts router needs from the app's shared context."""

    current_user: object  # FastAPI dependency: the signed-in user id
    limit: object  # FastAPI dependency: the per-minute rate limit

    def require_database(self) -> ContractQueries: ...

    def require_uuids(self, missing: str, *ids: str) -> None: ...

    def intake(self) -> ContractIntake: ...

    def contract_answerer(self, clauses: ContractStore) -> ContractAnswerer: ...

    async def reserve(self, user: str, kind: str) -> date | None: ...

    async def give_back(self, user: str, kind: str, day: date | None) -> None: ...


def contracts_router(ctx: ContractsContext) -> APIRouter:
    """Contracts: upload, list, delete, and asking about one."""
    router = APIRouter()

    @router.post("/contracts/stream")
    async def upload_contract(
        file: Annotated[UploadFile | None, File()] = None,
        text: Annotated[str | None, Form()] = None,
        user: str = Depends(ctx.current_user),
    ) -> StreamingResponse:
        """Takes a PDF or DOCX file, or pasted text, and streams the Stages of reading it,
        ending in `answer` (the new Contract), `refusal` (why it cannot be explained) or
        `error`. Nothing is stored unless it ends in `answer`."""
        ctx.require_database()
        if (file is None) == (not (text or "").strip()):
            raise HTTPException(
                422, "Send either a file or the pasted text of the Contract."
            )
        if file is not None:
            data = await file.read(MAX_UPLOAD_BYTES + 1)
            if len(data) > MAX_UPLOAD_BYTES:
                raise HTTPException(413, "That file is too large.")
        counted_on = await ctx.reserve(user, "contracts")
        try:
            source = (
                Source.from_bytes(data)
                if file is not None
                else Source("text", text=text)
            )
            work = ctx.intake()
        except Refused as r:
            await ctx.give_back(user, "contracts", counted_on)
            return single_event_response("refusal", _refusal(r))
        except Exception as exc:
            await ctx.give_back(user, "contracts", counted_on)
            logging.getLogger(__name__).error(
                "contract intake unavailable: %s", type(exc).__name__
            )
            raise HTTPException(503, UNAVAILABLE) from exc

        rlog = RequestLog("contracts_stream", "")
        events: asyncio.Queue[tuple[str, dict] | None] = asyncio.Queue()
        running: list[str] = []

        def on_stage(stage_id: str, label: str) -> None:
            running[:] = [stage_id]
            rlog.stage(stage_id)
            events.put_nowait(("stage", {"id": stage_id, "label": label}))

        async def run() -> None:
            try:
                stored = await work.process(user, source, on_stage=on_stage)
                rlog.finish("answer")
                events.put_nowait(
                    (
                        "answer",
                        {
                            "id": stored.id,
                            "title": stored.title,
                            "clause_count": stored.clause_count,
                            "brief": stored.brief.model_dump(mode="json"),
                        },
                    )
                )
            except Refused as r:
                logging.getLogger(__name__).info("contract upload refused: %s", r.code)
                await ctx.give_back(user, "contracts", counted_on)
                rlog.finish("refused")
                events.put_nowait(("refusal", _refusal(r)))
            except asyncio.CancelledError:
                rlog.finish("client_gone")
                raise
            except Exception as exc:  # noqa: BLE001
                # Never the exception's text or traceback: it can quote the Contract.
                logging.getLogger(__name__).error(
                    "contract upload failed in stage %s: %s",
                    running[0] if running else None,
                    type(exc).__name__,
                )
                # The failure is the service's, so the upload is not counted. A client that
                # leaves (above) is still counted: otherwise leaving would reset the cap.
                await ctx.give_back(user, "contracts", counted_on)
                rlog.finish("error")
                events.put_nowait(
                    (
                        "error",
                        {
                            "stage": running[0] if running else None,
                            "message": UNAVAILABLE,
                        },
                    )
                )
            finally:
                events.put_nowait(None)

        task = asyncio.create_task(run())

        return StreamingResponse(
            async_frames(
                events, task.cancel
            ),  # the client left: stop at the next await
            media_type="text/event-stream",
            headers=SSE_HEADERS,
        )

    @router.post(
        "/contracts/{contract_id}/ask/stream",
        dependencies=[Depends(ctx.limit)],
    )
    async def ask_contract(
        contract_id: str,
        req: ConversationAskRequest,
        user: str = Depends(ctx.current_user),
    ) -> StreamingResponse:
        """Answers a Query about one of the caller's Contracts, streaming Stages and ending in
        `conversation` (the one it was saved to) and `answer`, or in `error`. Without
        `conversation_id` the Query starts a new Contract conversation. A Contract, or a
        conversation, that is not theirs is a 404."""
        db = ctx.require_database()
        ctx.require_uuids(NO_CONTRACT, contract_id)
        if not await db.owns_contract(user, contract_id):
            raise HTTPException(404, NO_CONTRACT)
        # Loaded before the Query is counted, so a failure here costs the user nothing.
        history: list[ConversationTurn] = []
        if req.conversation_id is not None:
            ctx.require_uuids(NO_CONVERSATION, req.conversation_id)
            try:
                found = await db.get_conversation(
                    user, contract_id, req.conversation_id
                )
            except Exception as exc:  # noqa: BLE001
                # Type only: the text of an error can quote the Contract.
                logging.getLogger(__name__).error(
                    "could not load the earlier turns: %s", type(exc).__name__
                )
                raise HTTPException(503, UNAVAILABLE) from None
            if found is None:
                raise HTTPException(404, NO_CONVERSATION)
            history = found
        loop = asyncio.get_running_loop()
        try:
            # 503 here, before any stream starts
            a = ctx.contract_answerer(_LoopClauses(db, loop))
        except Exception as exc:
            logging.getLogger(__name__).exception("dependencies unavailable")
            raise HTTPException(503, UNAVAILABLE) from exc
        await ctx.reserve(user, "queries")

        events: asyncio.Queue[tuple[str, dict] | None] = asyncio.Queue()
        cancelled = threading.Event()
        saved: list[ConversationRef] = []

        def send(event: tuple[str, dict] | None) -> None:
            # A closed loop means the server is stopping, and nobody is reading.
            with suppress(RuntimeError):
                loop.call_soon_threadsafe(events.put_nowait, event)

        def on_stage(stage: Stage) -> None:
            send(("stage", {"id": stage.id, "label": stage.label}))

        def save(response: ContractAnswer) -> None:
            adding = db.add_turn(
                user, contract_id, req.conversation_id, req.query, response
            )
            saved.append(asyncio.run_coroutine_threadsafe(adding, loop).result())

        def work() -> None:
            try:
                answered = a.answer(
                    user,
                    contract_id,
                    req.query,
                    endpoint="contract_ask_stream",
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
                # Type only: the text of an error can quote the Contract.
                logging.getLogger(__name__).error(
                    "contract answering failed outside a Stage: %s", type(exc).__name__
                )
                send(("error", {"stage": None, "message": UNAVAILABLE}))
            finally:
                send(None)

        # A thread of its own: answering takes many seconds and waits on this loop for the
        # Clauses and the save, so on the shared pool it could block them.
        threading.Thread(target=work, daemon=True).start()
        # The client leaving stops the work at its next Stage; nothing is saved then.
        return StreamingResponse(
            async_frames(events, cancelled.set),
            media_type="text/event-stream",
            headers=SSE_HEADERS,
        )

    @router.get("/contracts", response_model=list[ContractSummary])
    async def list_contracts(user: str = Depends(ctx.current_user)):
        return await ctx.require_database().list_contracts(user)

    @router.get("/contracts/{contract_id}", response_model=ContractDetail)
    async def get_contract(contract_id: str, user: str = Depends(ctx.current_user)):
        # 404 for a Contract that is not yours, so its existence is not revealed.
        ctx.require_uuids(NO_CONTRACT, contract_id)
        found = await ctx.require_database().get_contract(user, contract_id)
        if found is None:
            raise HTTPException(404, NO_CONTRACT)
        return found

    @router.get(
        "/contracts/{contract_id}/conversations/{conversation_id}",
        response_model=list[ConversationTurn],
    )
    async def get_conversation(
        contract_id: str, conversation_id: str, user: str = Depends(ctx.current_user)
    ):
        """The Queries and answers of one Contract conversation, oldest first."""
        db = ctx.require_database()
        ctx.require_uuids(NO_CONVERSATION, contract_id, conversation_id)
        turns = await db.get_conversation(user, contract_id, conversation_id)
        if turns is None:
            raise HTTPException(404, NO_CONVERSATION)
        return turns

    @router.delete(
        "/contracts/{contract_id}/conversations/{conversation_id}", status_code=204
    )
    async def delete_conversation(
        contract_id: str, conversation_id: str, user: str = Depends(ctx.current_user)
    ):
        """Deletes one Contract conversation, leaving the Contract and its other ones."""
        db = ctx.require_database()
        ctx.require_uuids(NO_CONVERSATION, contract_id, conversation_id)
        if not await db.delete_conversation(user, contract_id, conversation_id):
            raise HTTPException(404, NO_CONVERSATION)

    @router.delete("/contracts/{contract_id}", status_code=204)
    async def delete_contract(contract_id: str, user: str = Depends(ctx.current_user)):
        """Deletes one of the caller's Contracts with its Clauses, vectors and conversations.
        404 for one that is not theirs, so its existence is not revealed."""
        db = ctx.require_database()
        ctx.require_uuids(NO_CONTRACT, contract_id)
        if not await db.delete_contract(user, contract_id):
            raise HTTPException(404, NO_CONTRACT)

    return router
