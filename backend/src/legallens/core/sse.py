"""Server-Sent Events plumbing shared by the streaming routes, and the messages every router
answers with."""

import asyncio
import json
from collections.abc import Callable

from fastapi.responses import StreamingResponse

KEEPALIVE_SECONDS = 10

NO_CONVERSATION = "No such conversation."
UNAVAILABLE = "The service is unavailable. Please retry shortly."

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def frame(name: str, data: dict) -> str:
    """One Server-Sent Events frame."""
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def async_frames(
    events: asyncio.Queue[tuple[str, dict] | None], on_close: Callable[[], None]
):
    """The frames of an event queue that ends with None, with keepalives while it is quiet.
    `on_close` runs when the stream ends or the client leaves."""
    try:
        while True:
            try:
                event = await asyncio.wait_for(events.get(), timeout=KEEPALIVE_SECONDS)
            except TimeoutError:
                yield ": keepalive\n\n"  # keeps proxies from idling out
                continue
            if event is None:
                return
            yield frame(*event)
    finally:
        on_close()


def single_event_response(name: str, data: dict) -> StreamingResponse:
    return StreamingResponse(
        iter([frame(name, data)]), media_type="text/event-stream", headers=SSE_HEADERS
    )
