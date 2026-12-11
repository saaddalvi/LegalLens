"""Law conversations, through `POST /ask/stream` and `GET /ask/conversations/{id}`.

These need a Postgres with pgvector (see the README) and skip without one. The model, the
Corpus and the web Fallback are fakes; what is asserted is the HTTP status, the SSE events and
what a reopened conversation shows."""

import base64
import json
import logging
import threading
import time
from datetime import UTC, datetime

import pytest
from conftest import (
    QUERY,
    TEST_DB,
    FakeFallback,
    FakeLLM,
    FakeVerifier,
    GenerationFailsLLM,
    OutOfScopeLLM,
    auth_for,
    connect,
    parse_sse,
    post_then_leave,
)
from fastapi.testclient import TestClient
from svix.webhooks import Webhook

from legallens.answer_cache import AnswerCache
from legallens.db import Database
from legallens.main import create_app
from legallens.rate_limit import DailyCaps, RateLimiter
from legallens.request_log import LOGGER_NAME

SECOND = "What is the punishment for murder?"
ID_NEVER = "00000000-0000-0000-0000-000000000000"
SECRET = "whsec_" + base64.b64encode(b"test-signing-secret-bytes").decode()
UNREACHABLE = "postgresql://x:y@127.0.0.1:1/none?connect_timeout=1"


@pytest.fixture
def make_client(make_corpus, pg):
    with connect() as conn:
        conn.execute("TRUNCATE users CASCADE")

    def make(user="user_a", llm=None, **kw):
        kw.setdefault("database", Database(TEST_DB, pooled=False))
        app = create_app(
            verifier=FakeVerifier(),
            corpus=make_corpus(),
            llm=llm or FakeLLM(),
            fallback=FakeFallback(),
            **kw,
        )
        return TestClient(app, headers=auth_for(user))

    return make


def ask(client, query=QUERY, conversation_id=None):
    body = {"query": query}
    if conversation_id is not None:
        body["conversation_id"] = conversation_id
    return client.post("/ask/stream", json=body)


def asked(client, query=QUERY, conversation_id=None) -> tuple[dict, dict]:
    """Asks, and returns the `conversation` and `answer` events."""
    r = ask(client, query, conversation_id)
    assert r.status_code == 200, r.text
    events = parse_sse(r.text)
    assert [name for name, _ in events[-2:]] == ["conversation", "answer"], events
    return events[-2][1], events[-1][1]


def turns(client, conversation_id):
    r = client.get(f"/ask/conversations/{conversation_id}")
    assert r.status_code == 200, r.text
    return r.json()


def test_a_first_query_starts_a_conversation_titled_with_it(make_client):
    client = make_client()
    conversation, answer = asked(client)
    assert conversation["title"] == QUERY
    assert turns(client, conversation["id"]) == [{"query": QUERY, "response": answer}]


def test_a_later_query_is_added_to_the_same_conversation(make_client):
    client = make_client()
    conversation, first = asked(client)
    again, second = asked(client, SECOND, conversation["id"])
    assert again == conversation  # still titled with the first Query
    assert turns(client, conversation["id"]) == [
        {"query": QUERY, "response": first},
        {"query": SECOND, "response": second},
    ]


def test_a_query_without_an_id_starts_another_conversation(make_client):
    client = make_client()
    one, _ = asked(client)
    two, _ = asked(client, SECOND)
    assert one["id"] != two["id"]
    assert [t["query"] for t in turns(client, two["id"])] == [SECOND]


def saved_rows() -> tuple[int, int]:
    """How many Law conversations and messages are stored, whoever's they are."""
    with connect() as conn:
        return tuple(
            conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in ("law_conversations", "law_messages")
        )


def test_another_users_conversation_cannot_be_read_or_continued(make_client):
    mine = make_client("user_a")
    conversation, _ = asked(mine)
    theirs = make_client("user_b")
    assert theirs.get(f"/ask/conversations/{conversation['id']}").status_code == 404
    r = ask(theirs, SECOND, conversation["id"])
    assert r.status_code == 404  # before any stream starts
    assert not r.headers["content-type"].startswith("text/event-stream")
    assert [t["query"] for t in turns(mine, conversation["id"])] == [QUERY]
    assert saved_rows() == (1, 2)


@pytest.mark.parametrize("conversation_id", [ID_NEVER, "not-a-uuid"])
def test_a_conversation_that_does_not_exist_is_a_404(make_client, conversation_id):
    client = make_client()
    assert client.get(f"/ask/conversations/{conversation_id}").status_code == 404
    assert ask(client, QUERY, conversation_id).status_code == 404
    assert saved_rows() == (0, 0)


def test_a_refused_query_is_saved_as_a_turn(make_client):
    client = make_client(llm=OutOfScopeLLM())
    conversation, answer = asked(client)
    assert answer["response_type"] == "refusal"
    assert turns(client, conversation["id"]) == [{"query": QUERY, "response": answer}]


def test_a_cached_answer_is_saved_too(make_client):
    client = make_client(cache=AnswerCache())
    first, answer = asked(client)
    events = parse_sse(ask(client).text)
    assert [name for name, _ in events] == ["conversation", "answer"]
    assert events[0][1]["id"] != first["id"]
    assert turns(client, events[0][1]["id"]) == [{"query": QUERY, "response": answer}]


def test_a_failed_first_query_leaves_no_conversation(make_client):
    events = parse_sse(ask(make_client(llm=GenerationFailsLLM(score=0.9))).text)
    assert events[-1][0] == "error"
    assert "conversation" not in [name for name, _ in events]
    assert saved_rows() == (0, 0)


class CannotSave(Database):
    async def add_law_turn(self, *args):
        raise RuntimeError(f"could not write {args}")


def test_an_answer_that_cannot_be_saved_is_a_failed_answer(make_client, caplog):
    caplog.set_level(logging.INFO)
    client = make_client(database=CannotSave(TEST_DB, pooled=False))
    events = parse_sse(ask(client).text)
    assert [name for name, _ in events if name != "stage"] == ["error"]
    assert "unavailable" in events[-1][1]["message"]
    assert saved_rows() == (0, 0)
    assert QUERY not in caplog.text  # a database error quotes what was being written


def test_a_reader_who_leaves_saves_nothing(make_client, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER_NAME)
    gate = threading.Event()

    class GatedLLM(FakeLLM):
        def generate(self, *args, **kwargs):
            gate.wait(timeout=5)  # the reader leaves during the last model call
            return super().generate(*args, **kwargs)

    client = make_client(llm=GatedLLM())
    post_then_leave(
        client.app,
        "/ask/stream",
        json.dumps({"query": QUERY}).encode(),
        "application/json",
        after=b"generation",
        on_left=gate.set,
    )
    deadline = time.monotonic() + 5
    while "client_gone" not in caplog.text and time.monotonic() < deadline:
        time.sleep(0.01)
    assert '"outcome": "client_gone"' in caplog.text
    assert saved_rows() == (0, 0)


@pytest.mark.parametrize(
    "database",
    [None, lambda: Database(UNREACHABLE, pooled=False)],
    ids=["no database", "unreachable"],
)
def test_without_a_database_nothing_is_streamed_but_ask_still_answers(
    make_client, database
):
    client = make_client(database=database and database())
    for r in (
        ask(client),
        ask(client, QUERY, ID_NEVER),
        client.get(f"/ask/conversations/{ID_NEVER}"),
    ):
        assert r.status_code == 503
        assert not r.headers["content-type"].startswith("text/event-stream")
    assert client.post("/ask", json={"query": QUERY}).status_code == 200


def test_ask_saves_nothing(make_client):
    r = make_client().post("/ask", json={"query": QUERY, "conversation_id": ID_NEVER})
    assert r.status_code == 200
    assert saved_rows() == (0, 0)


def test_each_query_counts_against_the_rate_limit(make_client):
    client = make_client(rate_limiter=RateLimiter(per_minute=2, per_day=10))
    conversation, _ = asked(client)
    asked(client, SECOND, conversation["id"])
    r = ask(client, QUERY, conversation["id"])
    assert r.status_code == 429
    assert int(r.headers["retry-after"]) >= 1


def test_ask_does_not_count_toward_the_contract_daily_cap(make_client):
    client = make_client(daily_caps=DailyCaps(contracts=1, queries=1))
    conversation, _ = asked(client)
    asked(client, SECOND, conversation["id"])
    asked(client, QUERY, conversation["id"])


def test_deleting_a_user_deletes_their_law_conversations(make_client):
    mine = make_client("user_a", webhook_secret=SECRET)
    asked(mine)
    theirs, _ = asked(make_client("user_b"))
    body = json.dumps({"type": "user.deleted", "data": {"id": "user_a"}}).encode()
    signature = Webhook(SECRET).sign("msg_1", datetime.now(UTC), body.decode())
    r = mine.post(
        "/webhooks/clerk",
        content=body,
        headers={
            "svix-id": "msg_1",
            "svix-timestamp": str(int(time.time())),
            "svix-signature": signature,
        },
    )
    assert r.status_code == 200
    assert saved_rows() == (1, 2)  # only user_b's
    assert turns(make_client("user_b"), theirs["id"])
