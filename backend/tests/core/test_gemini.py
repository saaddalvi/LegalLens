"""How Gemini is called: which model, how often, how long, and how fast."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import FakeChat

from legallens.core.gemini import Gemini
from legallens.core.llm import RelevanceScore


@pytest.fixture(autouse=True)
def no_models_from_the_environment(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_FALLBACK_MODEL", raising=False)


def gemini_with(chats, **kwargs):
    return Gemini("primary", chat_factory=lambda name: chats[name], **kwargs)


def score(gemini):
    return gemini.ask(RelevanceScore, "p").score


def test_a_failing_primary_model_falls_back_to_the_secondary_model():
    primary = FakeChat("primary", error=RuntimeError("503 unavailable"))
    secondary = FakeChat("secondary", score=0.8)
    gemini = gemini_with(
        {"primary": primary, "secondary": secondary}, fallback_model="secondary"
    )
    assert score(gemini) == 0.8
    assert (primary.calls, secondary.calls) == (1, 1)


def test_the_secondary_model_is_not_used_while_the_primary_works():
    primary = FakeChat("primary", score=0.6)
    secondary = FakeChat("secondary", score=0.1)
    gemini = gemini_with(
        {"primary": primary, "secondary": secondary}, fallback_model="secondary"
    )
    assert score(gemini) == 0.6
    assert secondary.calls == 0


def test_without_a_secondary_model_a_primary_failure_is_raised():
    gemini = gemini_with({"primary": FakeChat("primary", error=RuntimeError("503"))})
    with pytest.raises(RuntimeError, match="503"):
        score(gemini)


def test_the_secondary_model_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "secondary")
    primary = FakeChat("primary", error=RuntimeError("503"))
    secondary = FakeChat("secondary", score=0.9)
    assert score(gemini_with({"primary": primary, "secondary": secondary})) == 0.9


def test_a_secondary_model_equal_to_the_primary_is_ignored(monkeypatch):
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "primary")
    primary = FakeChat("primary", error=RuntimeError("503"))
    with pytest.raises(RuntimeError):
        score(gemini_with({"primary": primary}))
    assert primary.calls == 1  # not retried against itself


def test_a_single_model_ignores_the_secondary_from_the_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "secondary")
    primary = FakeChat("primary", error=RuntimeError("503"))
    secondary = FakeChat("secondary", score=0.9)
    gemini = gemini_with(
        {"primary": primary, "secondary": secondary}, single_model=True
    )
    assert gemini.fallback_model_name is None
    with pytest.raises(RuntimeError, match="503"):
        score(gemini)
    assert secondary.calls == 0


@pytest.fixture
def made(monkeypatch):
    """What each of LangChain's Gemini models is made with, in order."""
    import langchain_google_genai

    made = []

    def record(**kwargs):
        made.append(kwargs)
        return FakeChat(kwargs["model"], score=0.5)

    monkeypatch.setattr(langchain_google_genai, "ChatGoogleGenerativeAI", record)
    return made


def test_gemini_requests_are_retried_with_backoff_before_giving_up(made):
    # A 503 once cost three of 72 evaluation runs with a single retry.
    assert score(Gemini("primary")) == 0.5
    assert made == [
        {"model": "primary", "temperature": 0, "timeout": 30, "max_retries": 3}
    ]


def test_each_timeout_has_a_model_of_its_own(made):
    gemini = Gemini("primary")
    for timeout in (30, 60, 30):
        gemini.ask(RelevanceScore, "p", timeout=timeout)
    assert [m["timeout"] for m in made] == [30, 60]


# ── Against a server on this machine that answers as Gemini does ───────────

REPLY = {
    "candidates": [
        {
            "content": {"role": "model", "parts": [{"text": '{"score": 0.5}'}]},
            "finishReason": "STOP",
        }
    ]
}


@pytest.fixture
def gemini_server(monkeypatch):
    """Starts a server that answers 503 to its first `failures` requests and counts them all."""
    started = []

    def start(failures):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.server.requests += 1
                failed = self.server.requests <= failures
                body = json.dumps({} if failed else REPLY).encode()
                self.send_response(503 if failed else 200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        server.requests = 0
        threading.Thread(target=server.serve_forever, daemon=True).start()
        started.append(server)
        address = f"http://127.0.0.1:{server.server_port}"
        monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", address)
        monkeypatch.setenv("GOOGLE_API_KEY", "test")
        return server

    yield start
    for server in started:
        server.shutdown()
        server.server_close()


def test_every_try_waits_its_turn(gemini_server):
    server, turns = gemini_server(failures=1), []
    gemini = Gemini("m", max_retries=2, pace=lambda: turns.append(1))
    assert score(gemini) == 0.5
    assert (server.requests, len(turns)) == (2, 2)


def test_a_call_to_the_secondary_model_waits_its_turn_too(gemini_server):
    server, turns = gemini_server(failures=1), []
    gemini = Gemini(
        "m", fallback_model="n", max_retries=1, pace=lambda: turns.append(1)
    )
    assert score(gemini) == 0.5
    assert (server.requests, len(turns)) == (2, 2)


def test_waiting_for_a_turn_does_not_use_up_the_timeout(gemini_server):
    gemini_server(failures=0)
    gemini = Gemini("m", max_retries=1, pace=lambda: time.sleep(1.5))
    assert gemini.ask(RelevanceScore, "p", timeout=1).score == 0.5
