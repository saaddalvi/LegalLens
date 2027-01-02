"""Every call to Gemini goes through here: the model, its retries, the backup model, the timeout
and the pace. What is asked is the caller's: `GeminiLLM` for the app, `GeminiJudge` for the
evaluation."""

import os
import threading
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

DEFAULT_MODEL = "gemini-3.5-flash-lite"


class Gemini:
    """One way of calling Gemini. Reads GOOGLE_API_KEY from the environment.

    A request that fails for a passing reason (429, 503) is tried up to `max_retries` times in
    all, with backoff. When `fallback_model` (or GEMINI_FALLBACK_MODEL) names a second model, a
    call that still fails is made again on that one, with as many tries of its own. Free-tier
    quotas are per model, so the second model also covers an exhausted quota. With
    `single_model` there is never a second.

    `pace` is called before every HTTP request, retries and the second model's included, and may
    wait: the timeout does not start until it returns. `chat_factory` is for tests: it builds a
    chat model from the model's name alone.
    """

    def __init__(
        self,
        model: str | None = None,
        *,
        fallback_model: str | None = None,
        single_model: bool = False,
        max_retries: int = 3,
        pace: Callable[[], None] | None = None,
        chat_factory: Callable[[str], Any] | None = None,
    ):
        self._model_name = model or os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
        fallback = fallback_model or os.environ.get("GEMINI_FALLBACK_MODEL")
        if single_model or fallback == self._model_name:
            fallback = None
        self._fallback_name = fallback
        self._max_retries = max_retries
        self._pace = pace
        self._chat_factory = chat_factory
        self._chats: dict[tuple[str, int], Any] = {}
        self._building = threading.Lock()  # calls may be made at the same time

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def fallback_model_name(self) -> str | None:
        """None when a call is not retried on a second model."""
        return self._fallback_name

    def ask[T: BaseModel](
        self, schema: type[T], prompt: str, *, timeout: int = 30
    ) -> T:
        """The model's reply to `prompt`, as a `schema`. `timeout` is in seconds, for each
        request. Raises the first model's error when every try has failed."""
        model = self._chat(self._model_name, timeout).with_structured_output(schema)
        if self._fallback_name:
            second = self._chat(self._fallback_name, timeout)
            model = model.with_fallbacks([second.with_structured_output(schema)])
        return model.invoke(prompt)

    def warm_up(self, timeout: int = 30) -> None:
        """Builds the chat models that `ask` uses with this timeout, so that the first call does
        not wait for it. Sends nothing."""
        for name in filter(None, (self._model_name, self._fallback_name)):
            self._chat(name, timeout)

    def _chat(self, name: str, timeout: int):
        """The timeout belongs to the chat model, so each one has a model of its own."""
        key = (name, timeout)
        with self._building:
            if key not in self._chats:
                self._chats[key] = self._new_chat(name, timeout)
            return self._chats[key]

    def _new_chat(self, name: str, timeout: int):
        if self._chat_factory:
            return self._chat_factory(name)
        # Imported on first use, so that starting the app does not load it.
        from langchain_google_genai import ChatGoogleGenerativeAI

        paced = {}
        if pace := self._pace:
            # A hook on the HTTP client sees every request, where a wait around the call would
            # miss the retries made inside it.
            hooks = {"request": [lambda _request: pace()]}
            paced["client_args"] = {"event_hooks": hooks}
        return ChatGoogleGenerativeAI(
            model=name,
            temperature=0,
            timeout=timeout,
            max_retries=self._max_retries,
            **paced,
        )
