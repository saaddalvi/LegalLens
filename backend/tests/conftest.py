"""Fakes shared across test files: a deterministic embedder, LLMs that behave or misbehave
in one way each, and Fallbacks that return, record or fail."""

import asyncio
import hashlib
import json
import os
import re
from types import SimpleNamespace

import psycopg
import pytest
from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableLambda

from legallens.ask.answering import Answerer
from legallens.core.auth import InvalidToken
from legallens.core.llm import (
    DraftPoint,
    Generation,
    ProvisionRef,
    RelevanceScore,
    ScopeDecision,
)
from legallens.core.models import ConversationRef, FallbackSource, Provision
from legallens.law.corpus import Corpus
from legallens.migrate import upgrade

ART_21 = Provision(
    act="Constitution of India",
    chapter="Part III",
    number="21",
    status="in_force",
    text="No person shall be deprived of his life or personal liberty except according to procedure established by law.",
)
IPC_302 = Provision(
    act="Indian Penal Code",
    chapter="Chapter XVI",
    number="302",
    status="repealed",
    text="Whoever commits murder shall be punished with death, or imprisonment for life, and shall also be liable to fine.",
)

TOKEN_PREFIX = "test-token-"


def auth_for(user_id: str) -> dict[str, str]:
    """The Authorization header FakeVerifier accepts for `user_id`."""
    return {"Authorization": f"Bearer {TOKEN_PREFIX}{user_id}"}


AUTH = auth_for("user_test")


class FakeVerifier:
    """Accepts `test-token-<user id>` and nothing else, standing in for Clerk."""

    def verify(self, token: str) -> str:
        if not token.startswith(TOKEN_PREFIX):
            raise InvalidToken("not a test token")
        return token[len(TOKEN_PREFIX) :]


def signed_in(app, **kw):
    """A TestClient that sends AUTH on every request."""
    return TestClient(app, headers=AUTH, **kw)


QUERY = "Can I be deprived of personal liberty?"
HINDI_QUERY = "क्या मुझे जीवन और स्वतंत्रता का अधिकार है?"
WEB = FallbackSource(
    title="Explainer", url="https://example.org/x", snippet="Web snippet."
)


class FakeEmbedder:
    """Deterministic bag-of-words hashing embedder; no model download."""

    dim = 64

    def embed(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in re.findall(r"\w+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1.0
            out.append(v)
        return out


def generation(answer, citations=(), web_sources=()) -> Generation:
    """A model's answer of one Point, resting on the given sources."""
    point = DraftPoint(
        text=answer,
        citations=list(citations),
        web_sources=list(web_sources),
    )
    return Generation(points=[point])


class GradingStub:
    """Grader and rewriter defaults: retrieval is judged fully relevant."""

    score = 1.0

    def classify(self, query, history=()):
        return ScopeDecision(category="in_scope")

    def grade(self, query, provisions):
        return self.score

    def rewrite(self, query):
        return query


class FakeLLM(GradingStub):
    """Cites the top retrieved Provision, as a well-behaved Gemini would."""

    def __init__(self, score: float = 1.0):
        self.score = score
        self.seen: list[Provision] = []
        self.sources_seen = ()

    def generate(self, query, provisions, sources=(), language="en", history=()):
        self.seen = provisions
        self.sources_seen = sources
        if not provisions:
            return generation(answer="Web-based summary.", citations=[])
        top = provisions[0]
        return generation(
            answer=f"Plain-language summary of {top.act} {top.number}.",
            citations=[ProvisionRef(act=top.act, number=top.number)],
        )


class FakeChat:
    """A chat model stand-in: answers a grading prompt with `score`, or raises."""

    def __init__(self, name, score=None, error=None):
        self.name, self.score, self.error = name, score, error
        self.calls = 0

    def with_structured_output(self, schema):
        def run(_prompt):
            self.calls += 1
            if self.error:
                raise self.error
            return RelevanceScore(score=self.score)

        return RunnableLambda(run)


class FakeFallback:
    def search(self, query):
        return []


class RecordingFallback:
    def __init__(self, results=(WEB,), fail=False):
        self.results = list(results)
        self.fail = fail
        self.queries: list[str] = []

    def search(self, query):
        self.queries.append(query)
        if self.fail:
            raise RuntimeError("provider down")
        return self.results


class RewritingLLM(FakeLLM):
    def rewrite(self, query):
        return f"rewritten: {query}"


class HallucinatingThenValidLLM(GradingStub):
    """Cites a Provision absent from the Corpus once, then recovers on regeneration."""

    def __init__(self):
        self.calls = 0

    def generate(self, query, provisions, sources=(), language="en", history=()):
        self.calls += 1
        if self.calls == 1:
            return generation(
                answer="Ghost citation answer.",
                citations=[ProvisionRef(act="Indian Penal Code", number="420")],
            )
        top = provisions[0]
        return generation(
            answer=f"Plain-language summary of {top.act} {top.number}.",
            citations=[ProvisionRef(act=top.act, number=top.number)],
        )


class AlwaysHallucinatingLLM(GradingStub):
    """Cites a Provision absent from the Corpus on every call."""

    def __init__(self):
        self.calls = 0

    def generate(self, query, provisions, sources=(), language="en", history=()):
        self.calls += 1
        return generation(
            answer="Ghost citation answer.",
            citations=[ProvisionRef(act="Indian Penal Code", number="420")],
        )


class OutOfScopeLLM(FakeLLM):
    def classify(self, query, history=()):
        return ScopeDecision(category="personal_advice", reason="Not for me.")


class BrokenLLM(FakeLLM):
    """Fails in the Grader."""

    def grade(self, query, provisions):
        raise RuntimeError("gemini down")


class GenerationFailsLLM(FakeLLM):
    def generate(self, *args, **kwargs):
        raise RuntimeError("gemini 503")


class ScopeFailsLLM(FakeLLM):
    def classify(self, query, history=()):
        raise RuntimeError("gemini 503")


class MemoryDatabase:
    """Takes what `/ask/stream` saves, for tests of the route that need no Postgres. What is
    stored and read back is tested against a real one (test_law_conversations.py)."""

    async def ensure_user(self, user_id):
        pass

    async def ping(self):
        pass

    async def add_law_turn(self, user_id, conversation_id, query, response):
        return ConversationRef(id=conversation_id or "c1", title=query)

    async def dispose(self):
        pass


def parse_sse(text: str) -> list[tuple[str, dict]]:
    """The (event, data) pairs of a Server-Sent Events body; keepalive comments are skipped."""
    events = []
    for frame in text.strip().split("\n\n"):
        if not frame or frame.startswith(":"):
            continue
        lines = dict(line.split(": ", 1) for line in frame.split("\n"))
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def post_then_leave(
    app, path: str, body: bytes, content_type: str, *, after: bytes, on_left
) -> bytes:
    """Posts to the app as user_a over raw ASGI and disconnects once `after` has been
    streamed, which TestClient cannot do. Returns what was streamed. `on_left` runs after the
    app has seen the client leave, to let work that was held up carry on."""
    headers = {
        **auth_for("user_a"),
        "Content-Type": content_type,
        "Content-Length": str(len(body)),
    }
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
        "client": ("test", 1),
        "server": ("test", 80),
    }
    sent = bytearray()

    async def run():
        left = asyncio.Event()
        requests = [{"type": "http.request", "body": body, "more_body": False}]

        async def receive():
            if requests:
                return requests.pop()
            await left.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            sent.extend(message.get("body", b""))
            if after in sent:
                left.set()

        try:
            await asyncio.wait_for(app(scope, receive, send), timeout=10)
        finally:
            on_left()
        # Lets the cancelled work finish unwinding before the event loop closes.
        rest = asyncio.all_tasks() - {asyncio.current_task()}
        if rest:
            await asyncio.wait(rest, timeout=10)

    asyncio.run(run())
    return bytes(sent)


@pytest.fixture
def make_corpus(tmp_path):
    """A real Corpus on tmp_path, holding the given Provisions (default: Art. 21 and IPC 302)."""

    def make(provisions=(ART_21, IPC_302), embedder=None) -> Corpus:
        corpus = Corpus(tmp_path / "chroma", embedder or FakeEmbedder())
        corpus.add(list(provisions))
        return corpus

    return make


@pytest.fixture
def make_answerer(make_corpus):
    """An Answerer over a real Corpus; fakes stand in for the LLM and the Fallback."""

    def make(llm, fallback=None, *, provisions=(ART_21, IPC_302), embedder=None, **kw):
        return Answerer(
            corpus=make_corpus(provisions, embedder),
            llm=llm,
            fallback=fallback or RecordingFallback(),
            **kw,
        )

    return make


TEST_DB = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:54329/legallens_test"
)


def connect():
    return psycopg.connect(TEST_DB, autocommit=True, connect_timeout=3)


@pytest.fixture(scope="module")
def pg():
    """A migrated, empty test Postgres, or a skip when there is none. Drops `public`."""
    try:
        with connect() as conn:
            conn.execute("DROP SCHEMA public CASCADE")
            conn.execute("CREATE SCHEMA public")
    except psycopg.OperationalError as exc:
        pytest.skip(f"no test Postgres at TEST_DATABASE_URL ({exc})")
    upgrade(TEST_DB)


@pytest.fixture
def gemini_settings(monkeypatch):
    """Makes each `Gemini` that the evaluation builds a plain record of the settings it was
    given."""
    for module in ("runner", "answer"):
        monkeypatch.setattr(
            f"legallens.evaluation.{module}.Gemini", lambda **kw: SimpleNamespace(**kw)
        )


@pytest.fixture(autouse=True)
def _release_chroma_clients():
    yield
    from chromadb.api.shared_system_client import SharedSystemClient

    SharedSystemClient.clear_system_cache()
