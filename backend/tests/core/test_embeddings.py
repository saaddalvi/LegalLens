"""The Corpus's embedder talks HTTP to Voyage. A fake HTTP server stands in for the service."""

import json

import httpx
import pytest

from legallens.core.embeddings import (
    DIMENSIONS,
    VOYAGE_MODEL,
    EmbeddingError,
    VoyageEmbedder,
)

SECRET_TEXT = "The Tenant shall pay Rs. 20,000 each month."


class FakeService:
    """Records every request; answers from `replies` (a status code and optional headers or
    body) one at a time, then with a success."""

    def __init__(self, replies=()):
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self._replies = list(replies)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._answer))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self._replies:
            status, extra = self._replies.pop(0)
            return httpx.Response(status, **extra)
        body = json.loads(request.content)
        # Answered out of order, to show the index is what orders the vectors
        n = len(body["input"])
        data = [{"index": i, "embedding": [float(i), 1.0]} for i in reversed(range(n))]
        return httpx.Response(200, json={"data": data})

    def sent(self, i: int = 0) -> dict:
        return json.loads(self.requests[i].content)


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("VOYAGE_API_KEY", "voyage-test-key")


def voyage(service: FakeService) -> VoyageEmbedder:
    return VoyageEmbedder(client=service.client(), sleep=service.sleeps.append)


def test_voyage_asks_for_query_or_document_vectors_with_the_key():
    service = FakeService()
    embedder = voyage(service)
    embedder.embed(["what is theft"], is_query=True)
    embedder.embed(["Section 303 ..."], is_query=False)
    query, document = service.sent(0), service.sent(1)
    assert query["input_type"] == "query" and document["input_type"] == "document"
    assert query["model"] == VOYAGE_MODEL == "voyage-4-large"
    assert query["output_dimension"] == DIMENSIONS == 1024
    assert str(service.requests[0].url) == "https://api.voyageai.com/v1/embeddings"
    assert service.requests[0].headers["authorization"] == "Bearer voyage-test-key"


def test_voyage_vectors_come_back_in_the_order_of_the_texts():
    service = FakeService()
    vectors = voyage(service).embed(["a", "b", "c"], is_query=False)
    assert [v[0] for v in vectors] == [0.0, 1.0, 2.0]


def test_voyage_batches_stay_under_the_text_and_character_limits():
    service = FakeService()
    voyage(service).embed(["x"] * 300, is_query=False)
    assert [len(service.sent(i)["input"]) for i in range(3)] == [128, 128, 44]

    service = FakeService()
    voyage(service).embed(["y" * 5000] * 5, is_query=False)  # 12,000 characters at most
    assert [len(service.sent(i)["input"]) for i in range(3)] == [2, 2, 1]


def test_voyage_waits_as_long_as_it_is_told_then_tries_again():
    service = FakeService(replies=[(429, {"headers": {"retry-after": "21"}})])
    vectors = voyage(service).embed(["a"], is_query=True)
    assert len(vectors) == 1 and len(service.requests) == 2
    assert service.sleeps == [21.0]


def test_voyage_gives_up_without_quoting_the_text():
    service = FakeService(replies=[(429, {})] * 6)
    with pytest.raises(EmbeddingError) as err:
        voyage(service).embed([SECRET_TEXT], is_query=False)
    assert len(service.requests) == 6 and "429" in str(err.value)
    assert SECRET_TEXT not in str(err.value)


def test_voyage_does_not_retry_a_refusal_and_needs_a_key(monkeypatch):
    service = FakeService(replies=[(401, {"text": SECRET_TEXT})])
    with pytest.raises(EmbeddingError) as err:
        voyage(service).embed(["a"], is_query=True)
    assert len(service.requests) == 1 and SECRET_TEXT not in str(err.value)

    monkeypatch.delenv("VOYAGE_API_KEY")
    with pytest.raises(EmbeddingError, match="VOYAGE_API_KEY"):
        voyage(FakeService()).embed(["a"], is_query=True)
