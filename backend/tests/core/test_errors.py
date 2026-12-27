"""What the server log is told about an error."""

import httpx
from google.genai import errors
from langchain_core.runnables import RunnableLambda

from legallens.core.embeddings import EmbeddingError
from legallens.core.errors import error_summary
from legallens.core.gemini import Gemini
from legallens.core.llm import GeminiLLM, RelevanceScore

SECRET = "my husband beats me"


def caught(raise_it) -> BaseException:
    try:
        raise_it()
    except Exception as exc:  # noqa: BLE001
        return exc
    raise AssertionError("nothing was raised")


def test_a_chain_is_named_by_type_and_place_without_its_text():
    class UnreadableChat:
        def with_structured_output(self, schema):
            return RunnableLambda(
                lambda _: RelevanceScore.model_validate({"score": SECRET})
            )

    llm = GeminiLLM(Gemini("m", chat_factory=lambda name: UnreadableChat()))
    summary = error_summary(caught(lambda: llm.generate("q", [])))
    # Ours, not the library's file where it was raised.
    assert summary.startswith("AnsweringCallFailed <- ValidationError at gemini.py:")
    assert SECRET not in summary


def test_an_error_the_library_wrapped_is_still_placed_in_our_code():
    def reply(_prompt):
        try:
            raise ValueError(SECRET)
        except ValueError as exc:
            raise RuntimeError(SECRET) from exc

    class WrappingChat:
        def with_structured_output(self, schema):
            return RunnableLambda(reply)

    llm = GeminiLLM(Gemini("m", chat_factory=lambda name: WrappingChat()))
    summary = error_summary(caught(lambda: llm.generate("q", [])))
    assert summary.startswith(
        "AnsweringCallFailed <- RuntimeError <- ValueError at gemini.py:"
    )
    assert SECRET not in summary


def test_an_http_status_is_kept():
    request = httpx.Request("POST", "https://api.tavily.com/search")
    response = httpx.Response(429, request=request)
    # Neither error passed through our code, so neither has a place.
    assert error_summary(caught(response.raise_for_status)) == "HTTPStatusError 429"
    gemini = errors.ClientError(
        429, {"error": {"message": SECRET, "status": "RESOURCE_EXHAUSTED"}}
    )
    assert error_summary(gemini) == "ClientError 429"


def test_an_embedding_error_keeps_its_message():
    assert error_summary(EmbeddingError("VOYAGE_API_KEY is not set")) == (
        "EmbeddingError (VOYAGE_API_KEY is not set)"
    )


def test_a_chain_that_loops_ends():
    a, b = ValueError(), KeyError()
    a.__cause__, b.__cause__ = b, a
    assert error_summary(a) == "ValueError <- KeyError"
