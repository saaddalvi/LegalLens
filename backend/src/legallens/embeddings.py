"""Embedding models, both called over HTTP (ADR 0007): Voyage for the Corpus and Gemini for
Contract Clauses. Neither loads a model into this process.

A vector is only comparable with vectors from the same model, so changing either model means
re-embedding what it embedded: the Corpus (`build_corpus`) or every stored Contract
(`reembed_contracts`).
"""

import math
import os
import re
import time
from collections.abc import Callable
from typing import Protocol

import httpx

VOYAGE_MODEL = "voyage-4-large"
GEMINI_EMBEDDING_MODEL = "gemini-embedding-2"
DIMENSIONS = 1024  # both models are asked for this size; the Clause column has it too

_VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"
_GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
)


class Embedder(Protocol):
    def embed(self, texts: list[str], *, is_query: bool) -> list[list[float]]: ...


class EmbeddingError(RuntimeError):
    """The embedding service refused or failed. The message never quotes the texts sent: they
    may be a user's Contract."""


class _HttpEmbedder:
    """Splits texts into batches, sends them, and retries what the service says to retry
    (429 and 5xx), waiting as long as it asks."""

    service = "embedding"
    max_texts = 100
    max_chars = 60_000
    attempts = 6
    longest_wait = 90.0

    def __init__(
        self,
        *,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._client, self._sleep = client, sleep

    def embed(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        out: list[list[float]] = []
        for batch in self._batches(texts):
            out += self._embed_batch(batch, is_query)
        return out

    def _batches(self, texts: list[str]) -> list[list[str]]:
        batches: list[list[str]] = []
        chars = 0
        for t in texts:
            if (
                not batches
                or len(batches[-1]) >= self.max_texts
                or chars + len(t) > self.max_chars
            ):
                batches.append([])
                chars = 0
            batches[-1].append(t)
            chars += len(t)
        return batches

    def _embed_batch(self, texts: list[str], is_query: bool) -> list[list[float]]:
        raise NotImplementedError

    def _post(self, url: str, headers: dict, body: dict) -> dict:
        if self._client is None:
            self._client = httpx.Client(timeout=120)
        for attempt in range(1, self.attempts + 1):
            try:
                response = self._client.post(url, headers=headers, json=body)
            except httpx.TransportError as exc:
                failure, wait = type(exc).__name__, None
            else:
                if response.status_code == 200:
                    return response.json()
                if response.status_code != 429 and response.status_code < 500:
                    raise EmbeddingError(
                        f"{self.service} refused the request ({response.status_code})"
                    )
                failure, wait = str(response.status_code), self._wait(response)
            if attempt == self.attempts:
                raise EmbeddingError(
                    f"{self.service} still failing after {attempt} tries ({failure})"
                )
            self._sleep(min(wait or 10.0 * attempt, self.longest_wait))
        raise AssertionError("unreachable")

    @staticmethod
    def _wait(response: httpx.Response) -> float | None:
        """How long the service asked us to wait, if it said."""
        header = response.headers.get("retry-after", "")
        if header.replace(".", "", 1).isdigit():
            return float(header)
        found = re.search(r"retry in ([\d.]+)s", response.text)
        return float(found.group(1)) + 1 if found else None


class VoyageEmbedder(_HttpEmbedder):
    """Voyage embeddings for the Corpus. Reads VOYAGE_API_KEY when first used.

    Batches stay small (about 3,000 tokens) so they pass Voyage's free-tier limit of 10,000
    tokens a minute; VOYAGE_BATCH_CHARS raises that once the account has a payment method."""

    service = "Voyage"
    max_texts = 128

    def __init__(self, model: str = VOYAGE_MODEL, **kwargs):
        super().__init__(**kwargs)
        self._model = model
        self.max_chars = int(os.environ.get("VOYAGE_BATCH_CHARS", "12000"))

    def _embed_batch(self, texts: list[str], is_query: bool) -> list[list[float]]:
        key = os.environ.get("VOYAGE_API_KEY", "").strip()
        if not key:
            raise EmbeddingError("VOYAGE_API_KEY is not set")
        data = self._post(
            _VOYAGE_URL,
            {"Authorization": f"Bearer {key}"},
            {
                "model": self._model,
                "input": texts,
                "input_type": "query" if is_query else "document",
                "output_dimension": DIMENSIONS,
            },
        )["data"]
        vectors = [d["embedding"] for d in sorted(data, key=lambda d: d["index"])]
        if len(vectors) != len(texts):
            raise EmbeddingError("Voyage returned the wrong number of vectors")
        return vectors  # Voyage vectors are already unit length


class GeminiEmbedder(_HttpEmbedder):
    """Gemini embeddings for Contract Clauses. Reads GOOGLE_API_KEY when first used.

    gemini-embedding-2 takes no task type: the task goes in a prefix on the text. The free
    tier allows 100 texts a minute, so a long Contract waits for the limit to reset."""

    service = "Gemini"
    max_texts = 50

    def __init__(
        self,
        model: str = GEMINI_EMBEDDING_MODEL,
        dimensions: int = DIMENSIONS,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._model, self._dimensions = model, dimensions

    @staticmethod
    def _prefixed(text: str, is_query: bool) -> str:
        if is_query:
            return f"task: search result | query: {text}"
        return f"title: none | text: {text}"

    def _embed_batch(self, texts: list[str], is_query: bool) -> list[list[float]]:
        key = os.environ.get("GOOGLE_API_KEY", "").strip()
        if not key:
            raise EmbeddingError("GOOGLE_API_KEY is not set")
        data = self._post(
            _GEMINI_URL.format(model=self._model),
            {"x-goog-api-key": key},
            {
                "requests": [
                    {
                        "model": f"models/{self._model}",
                        "content": {"parts": [{"text": self._prefixed(t, is_query)}]},
                        "outputDimensionality": self._dimensions,
                    }
                    for t in texts
                ]
            },
        )
        vectors = [e["values"] for e in data["embeddings"]]
        if len(vectors) != len(texts):
            raise EmbeddingError("Gemini returned the wrong number of vectors")
        return [_unit(v) for v in vectors]


def _unit(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]
