"""Describing an error for the server log without quoting it: the message of a parsing or
provider error can hold a user's Query or the model's reply."""

import traceback
from collections.abc import Iterator
from pathlib import Path

from .embeddings import EmbeddingError

_OURS = Path(__file__).resolve().parents[1]


def error_summary(exc: BaseException) -> str:
    """The types of the error and of what caused it, any HTTP status, and the file and line in
    our code, as in "AnsweringCallFailed <- ClientError 429 at gemini.py:80". Only an
    EmbeddingError keeps its message, which never quotes the texts sent."""
    chain = list(_chain(exc))
    summary = " <- ".join(_name(e) for e in chain)
    # The original error is the most telling, but one a library caught and wrapped never
    # passed through our code.
    place = next(filter(None, map(_place, reversed(chain))), None)
    return f"{summary} at {place}" if place else summary


def _chain(exc: BaseException) -> Iterator[BaseException]:
    """The error, then what caused it, and so on, as a traceback would show them."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        yield current
        if current.__cause__ is not None:
            current = current.__cause__
        else:
            current = None if current.__suppress_context__ else current.__context__


def _name(exc: BaseException) -> str:
    name = type(exc).__name__
    status = _status(exc)
    if status is not None:
        name += f" {status}"
    if isinstance(exc, EmbeddingError):
        name += f" ({exc})"
    return name


def _status(exc: BaseException) -> int | None:
    code = getattr(exc, "code", None)  # google.genai's errors
    if isinstance(code, int):
        return code
    status = getattr(getattr(exc, "response", None), "status_code", None)  # httpx's
    return status if isinstance(status, int) else None


def _place(exc: BaseException) -> str | None:
    """The file and line of the last frame of ours the error passed through. A library's own
    frames are left out: its `main.py` or `errors.py` would read as ours."""
    place = None
    for frame, line in traceback.walk_tb(exc.__traceback__):
        path = Path(frame.f_code.co_filename)
        if path.is_relative_to(_OURS):
            place = f"{path.name}:{line}"
    return place
