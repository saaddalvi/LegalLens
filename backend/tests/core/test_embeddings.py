"""The two embedders talk HTTP to Voyage (Corpus) and Gemini (Contract Clauses), and the code
around them sends as few requests as it can. A fake HTTP server stands in for both services."""

import json
import math

import httpx
import pytest
from conftest import ART_21, IPC_302, FakeEmbedder

from legallens.contracts.brief import MAX_CLAUSES_SEARCHED, candidate_provisions
from legallens.contracts.database import EMBEDDING_DIMENSIONS
from legallens.core.embeddings import (
    DIMENSIONS,
    GEMINI_EMBEDDING_MODEL,
    VOYAGE_MODEL,
    EmbeddingError,
    GeminiEmbedder,
    VoyageEmbedder,
)
from legallens.law.corpus import Corpus

SECRET_TEXT = "The Tenant shall pay Rs. 20,000 each month."


class FakeService:
    """Records every request; answers from `replies` (a status code and optional headers or
    body) one at a time, then with a success."""

    def __init__(self, vector=(3.0, 4.0), replies=()):
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self._vector, self._replies = list(vector), list(replies)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._answer))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self._replies:
            status, extra = self._replies.pop(0)
            return httpx.Response(status, **extra)
        body = json.loads(request.content)
        if "requests" in body:  # Gemini
            return httpx.Response(
                200,
                json={
                    "embeddings": [{"values": self._vector} for _ in body["requests"]]
                },
            )
        # Voyage: answered out of order, to show the index is what orders the vectors
        n = len(body["input"])
        data = [{"index": i, "embedding": [float(i), 1.0]} for i in reversed(range(n))]
        return httpx.Response(200, json={"data": data})

    def sent(self, i: int = 0) -> dict:
        return json.loads(self.requests[i].content)


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("VOYAGE_API_KEY", "voyage-test-key")
    monkeypatch.setenv("GOOGLE_API_KEY", "google-test-key")


def voyage(service: FakeService) -> VoyageEmbedder:
    return VoyageEmbedder(client=service.client(), sleep=service.sleeps.append)


def gemini(service: FakeService) -> GeminiEmbedder:
    return GeminiEmbedder(client=service.client(), sleep=service.sleeps.append)


# --- Voyage


def test_voyage_asks_for_query_or_document_vectors_with_the_key():
    service = FakeService()
    embedder = voyage(service)
    embedder.embed(["what is theft"], is_query=True)
    embedder.embed(["Section 303 ..."], is_query=False)
    query, document = service.sent(0), service.sent(1)
    assert query["input_type"] == "query" and document["input_type"] == "document"
    assert query["model"] == VOYAGE_MODEL == "voyage-4-large"
    assert query["output_dimension"] == DIMENSIONS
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


# --- Gemini


def test_gemini_puts_the_task_in_a_prefix_and_asks_for_1024_dimensions():
    service = FakeService()
    embedder = gemini(service)
    embedder.embed(["rent"], is_query=True)
    embedder.embed(["Rent is Rs. 5"], is_query=False)
    query = service.sent(0)["requests"][0]
    document = service.sent(1)["requests"][0]
    assert query["content"]["parts"][0]["text"] == "task: search result | query: rent"
    assert (
        document["content"]["parts"][0]["text"] == "title: none | text: Rent is Rs. 5"
    )
    assert query["outputDimensionality"] == 1024
    assert (
        query["model"]
        == f"models/{GEMINI_EMBEDDING_MODEL}"
        == "models/gemini-embedding-2"
    )
    assert "taskType" not in query  # gemini-embedding-2 refuses a task type
    request = service.requests[0]
    assert request.url.path.endswith("gemini-embedding-2:batchEmbedContents")
    assert request.headers["x-goog-api-key"] == "google-test-key"


def test_gemini_vectors_are_unit_length():
    (vector,) = gemini(FakeService(vector=(3.0, 4.0))).embed(["a"], is_query=False)
    assert vector == [0.6, 0.8] and math.isclose(sum(x * x for x in vector), 1.0)


def test_gemini_sends_fifty_texts_a_request():
    service = FakeService()
    gemini(service).embed(["x"] * 120, is_query=False)
    assert [len(service.sent(i)["requests"]) for i in range(3)] == [50, 50, 20]


def test_gemini_waits_out_the_per_minute_limit():
    limit = "Quota exceeded. Please retry in 58.7s."
    service = FakeService(replies=[(429, {"json": {"error": {"message": limit}}})])
    gemini(service).embed(["a"], is_query=False)
    assert len(service.requests) == 2
    assert service.sleeps == [pytest.approx(59.7)]


def test_gemini_needs_a_key_and_never_quotes_the_text(monkeypatch):
    service = FakeService(replies=[(400, {"text": SECRET_TEXT})])
    with pytest.raises(EmbeddingError) as err:
        gemini(service).embed([SECRET_TEXT], is_query=False)
    assert SECRET_TEXT not in str(err.value)

    monkeypatch.delenv("GOOGLE_API_KEY")
    with pytest.raises(EmbeddingError, match="GOOGLE_API_KEY"):
        gemini(FakeService()).embed(["a"], is_query=False)


def test_the_requested_size_is_the_size_of_the_clause_column():
    assert DIMENSIONS == EMBEDDING_DIMENSIONS == 1024


# --- Queries are embedded together


class CountingEmbedder(FakeEmbedder):
    def __init__(self):
        self.calls: list[list[str]] = []

    def embed(self, texts, *, is_query):
        self.calls.append(list(texts))
        return super().embed(texts, is_query=is_query)


def test_search_each_embeds_every_query_in_one_request(tmp_path):
    embedder = CountingEmbedder()
    corpus = Corpus(tmp_path / "chroma", embedder)
    corpus.add([ART_21, IPC_302])
    embedder.calls.clear()
    hits = list(corpus.search_each(["personal liberty", "murder punishment"], 1))
    assert len(embedder.calls) == 1 and len(embedder.calls[0]) == 2
    assert [h[0].number for h in hits] == [ART_21.number, IPC_302.number]


def test_a_brief_searches_the_corpus_with_one_embedding_request(tmp_path):
    embedder = CountingEmbedder()
    corpus = Corpus(tmp_path / "chroma", embedder)
    corpus.add([ART_21, IPC_302])
    embedder.calls.clear()
    clauses = {
        "0": "The parties",
        **{str(n): f"personal liberty {n}" for n in range(1, 60)},
    }
    found = candidate_provisions(clauses, corpus)
    assert len(embedder.calls) == 1
    assert (
        len(embedder.calls[0]) == MAX_CLAUSES_SEARCHED
    )  # not Clause 0, and no more than 40
    assert {p.number for p in found} <= {ART_21.number, IPC_302.number} and found
