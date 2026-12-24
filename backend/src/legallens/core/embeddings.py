"""The Corpus's embedding model, Voyage, called over HTTP (ADR 0007), so no model is loaded into
this process.

A vector is only comparable with vectors from the same model, so changing the model means
building the Corpus again (`build_corpus`).
"""

import os
import time
from collections.abc import Callable
from typing import Protocol

import httpx

VOYAGE_MODEL = "voyage-4-large"
DIMENSIONS = 1024

_VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"


class Embedder(Protocol):
    def embed(self, texts: list[str], *, is_query: bool) -> list[list[float]]: ...


class EmbeddingError(RuntimeError):
    """The embedding service refused or failed. The message never quotes the texts sent: one
    may be a user's Query."""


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
        return float(header) if header.replace(".", "", 1).isdigit() else None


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
