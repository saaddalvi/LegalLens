"""Law conversations, through `POST /ask/stream` and the `/ask/conversations` routes.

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
    RecordingFallback,
    auth_for,
    connect,
    parse_sse,
    post_then_leave,
)
from fastapi.testclient import TestClient
from svix.webhooks import Webhook

from legallens.ask.answer_cache import AnswerCache
from legallens.ask.database import conversation_title
from legallens.ask.request_log import LOGGER_NAME
from legallens.core.llm import ScopeDecision
from legallens.core.rate_limit import RateLimiter
from legallens.main import Database, create_app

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
        kw.setdefault("fallback", FakeFallback())
        app = create_app(
            verifier=FakeVerifier(),
            corpus=make_corpus(),
            llm=llm or FakeLLM(),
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


def test_an_answer_saved_before_points_reads_back_with_none(make_client):
    client = make_client()
    conversation, answer = asked(client)
    assert answer["points"]
    with connect() as conn:
        conn.execute(
            "UPDATE law_messages SET payload = payload #- '{response,points}'"
            " WHERE role = 'assistant'"
        )
    (turn,) = turns(client, conversation["id"])
    assert turn["response"] == {**answer, "points": []}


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
    assert client.delete(f"/ask/conversations/{conversation_id}").status_code == 404
    assert ask(client, QUERY, conversation_id).status_code == 404
    assert saved_rows() == (0, 0)


def listed(client) -> list[dict]:
    r = client.get("/ask/conversations")
    assert r.status_code == 200, r.text
    return r.json()


def test_conversations_are_listed_with_the_latest_asked_in_first(make_client):
    client = make_client()
    assert listed(client) == []
    one, _ = asked(client)
    two, _ = asked(client, SECOND)
    assert [(c["id"], c["title"]) for c in listed(client)] == [
        (two["id"], SECOND),
        (one["id"], QUERY),
    ]
    asked(client, SECOND, one["id"])  # continuing an old one moves it to the top
    assert [c["id"] for c in listed(client)] == [one["id"], two["id"]]


def test_the_list_holds_only_the_callers_conversations(make_client):
    mine, _ = asked(make_client("user_a"))
    theirs = make_client("user_b")
    assert listed(theirs) == []
    other, _ = asked(theirs, SECOND)
    assert [c["id"] for c in listed(theirs)] == [other["id"]]
    assert [c["id"] for c in listed(make_client("user_a"))] == [mine["id"]]


def test_deleting_a_conversation_leaves_the_others(make_client):
    client = make_client()
    one, _ = asked(client)
    two, _ = asked(client, SECOND)
    r = client.delete(f"/ask/conversations/{one['id']}")
    assert (r.status_code, r.content) == (204, b"")
    assert [c["id"] for c in listed(client)] == [two["id"]]
    assert client.get(f"/ask/conversations/{one['id']}").status_code == 404
    assert client.delete(f"/ask/conversations/{one['id']}").status_code == 404
    assert saved_rows() == (1, 2)  # its messages went with it


def test_another_users_conversation_cannot_be_deleted(make_client):
    conversation, _ = asked(make_client("user_a"))
    theirs = make_client("user_b")
    assert theirs.delete(f"/ask/conversations/{conversation['id']}").status_code == 404
    assert saved_rows() == (1, 2)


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
        client.get("/ask/conversations"),
        client.get(f"/ask/conversations/{ID_NEVER}"),
        client.delete(f"/ask/conversations/{ID_NEVER}"),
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


def test_the_browser_may_read_when_the_limit_lifts_across_origins(make_client):
    client = make_client(rate_limiter=RateLimiter(per_minute=1, per_day=10))
    asked(client)
    origin = {"Origin": "http://localhost:3000"}
    r = client.post("/ask/stream", json={"query": SECOND}, headers=origin)
    assert r.status_code == 429
    assert "retry-after" in r.headers["access-control-expose-headers"].lower()


def test_a_conversation_deleted_while_answering_is_an_error_and_saves_nothing(
    make_client,
):
    class DeletesIt(FakeLLM):
        def classify(self, query, history=()):
            if history:
                with connect() as conn:
                    conn.execute("DELETE FROM law_conversations")
            return super().classify(query, history)

        def standalone_law_query(self, query, history):
            return query

    client = make_client(llm=DeletesIt())
    conversation, _ = asked(client)
    events = parse_sse(ask(client, SECOND, conversation["id"]).text)
    assert events[-1][0] == "error"
    assert saved_rows() == (0, 0)


@pytest.mark.parametrize(
    ("query", "title"),
    [
        ("What is\nthe   deposit?", "What is the deposit?"),
        ("a" * 60, "a" * 60),
        (
            "What happens to my security deposit if I leave the flat before the year ends?",
            "What happens to my security deposit if I leave the flat…",
        ),
        ("x" * 75, "x" * 59 + "…"),  # one long word has no boundary to cut at
        (
            "क्या मकान मालिक मेरी जमा राशि पूरी तरह रोक सकता है अगर मैं साल पूरा होने से पहले घर छोड़ूँ?",
            "क्या मकान मालिक मेरी जमा राशि पूरी तरह रोक सकता है अगर मैं…",
        ),
    ],
)
def test_a_long_first_query_is_shortened_at_a_word_boundary_for_the_title(query, title):
    assert conversation_title(query) == title


def test_an_answer_saved_when_points_could_name_clauses_still_reads_back(make_client):
    client = make_client()
    conversation, _ = asked(client)
    with connect() as conn:
        conn.execute(
            "UPDATE law_messages SET payload = jsonb_set(payload, "
            "'{response,points,0,clauses}', '[]') WHERE role = 'assistant'"
        )
    [turn] = turns(client, conversation["id"])
    assert turn["response"]["points"]
    assert "clauses" not in turn["response"]["points"][0]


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


# --- Follow-ups ----------------------------------------------------------------------------

FOLLOW_UP = "What about for a minor?"
STANDALONE = "What is the punishment under IPC 302 when the offender is a minor?"


class FollowUpLLM(FakeLLM):
    """Rewrites any Follow-up to STANDALONE and records what the model is given."""

    def __init__(self, score: float = 1.0):
        super().__init__(score)
        self.rewrites: list[tuple[str, list[str]]] = []
        self.graded: list[str] = []
        self.web_rewrites: list[str] = []
        self.generated: list[tuple[str, list[str]]] = []

    def standalone_law_query(self, query, history):
        self.rewrites.append((query, [t.query for t in history]))
        return STANDALONE

    def grade(self, query, provisions):
        self.graded.append(query)
        return super().grade(query, provisions)

    def rewrite(self, query):
        self.web_rewrites.append(query)
        return query

    def generate(self, query, provisions, sources=(), language="en", history=()):
        self.generated.append((query, [t.query for t in history]))
        return super().generate(query, provisions, sources, language)


def stages(response) -> list[str]:
    return [data["id"] for name, data in parse_sse(response.text) if name == "stage"]


def test_a_follow_up_is_searched_for_as_a_standalone_query(make_client):
    llm, web = FollowUpLLM(), RecordingFallback()
    client = make_client(llm=llm, fallback=web)
    conversation, _ = asked(client)
    llm.score = 0.5  # ambiguous, so the web is searched too

    r = ask(client, FOLLOW_UP, conversation["id"])

    answer = parse_sse(r.text)[-1][1]
    assert stages(r)[:3] == ["scope_check", "follow_up", "retrieval"]
    assert llm.rewrites == [(FOLLOW_UP, [QUERY])]
    assert answer["citations"][0]["number"] == "302"  # the Provision the rewrite names
    assert llm.graded[-1] == STANDALONE
    assert llm.web_rewrites == web.queries == [STANDALONE]
    # The model writing the answer, and the saved conversation, have the user's own words.
    assert llm.generated[-1] == (FOLLOW_UP, [QUERY])
    assert turns(client, conversation["id"])[-1] == {
        "query": FOLLOW_UP,
        "response": answer,
    }


def test_a_first_query_is_not_rewritten(make_client):
    llm = FollowUpLLM()
    r = ask(make_client(llm=llm))
    assert llm.rewrites == []
    assert "follow_up" not in stages(r)
    assert llm.graded == [QUERY]
    assert llm.generated == [(QUERY, [])]


def test_a_hindi_follow_up_is_rewritten_and_answered_in_hindi(make_client):
    llm = FollowUpLLM()
    client = make_client(llm=llm)
    conversation, _ = asked(client)
    hindi = "नाबालिग के लिए क्या?"

    r = ask(client, hindi, conversation["id"])

    assert llm.rewrites == [(hindi, [QUERY])]
    assert parse_sse(r.text)[-1][1]["answer_language"] == "hi"
    labels = {d["id"]: d["label"] for n, d in parse_sse(r.text) if n == "stage"}
    assert labels["follow_up"] == "आपका अगला प्रश्न समझा जा रहा है"


@pytest.mark.parametrize("rewrite", ["fails", "is blank"])
def test_a_follow_up_whose_rewrite_gives_nothing_is_answered_as_asked(
    make_client, rewrite
):
    class NoRewriteLLM(FollowUpLLM):
        def standalone_law_query(self, query, history):
            if rewrite == "fails":
                raise RuntimeError("gemini 503")
            return "  "

    llm = NoRewriteLLM()
    client = make_client(llm=llm)
    conversation, _ = asked(client)

    _, answer = asked(client, FOLLOW_UP, conversation["id"])

    assert answer["response_type"] == "answer"
    assert llm.graded[-1] == FOLLOW_UP


def test_only_the_last_ten_turns_of_the_open_conversation_are_used(make_client):
    llm = FollowUpLLM()
    client = make_client(llm=llm)
    asked(client, "Something from another conversation")
    queries = [f"Question {n}" for n in range(12)]
    conversation, _ = asked(client, queries[0])
    for query in queries[1:]:
        asked(client, query, conversation["id"])

    asked(client, FOLLOW_UP, conversation["id"])

    assert llm.rewrites[-1][1] == queries[-10:]
    assert llm.generated[-1][1] == queries[-10:]


def test_a_new_conversation_knows_nothing_of_earlier_ones(make_client):
    llm = FollowUpLLM()
    client = make_client(llm=llm)
    asked(client)

    asked(client, FOLLOW_UP)

    assert llm.rewrites == []
    assert llm.generated[-1] == (FOLLOW_UP, [])


class HistoryScopeLLM(FollowUpLLM):
    """A scope check that, like Gemini, can only place a Follow-up given what came before."""

    def classify(self, query, history=()):
        if query == "So should I sue them?":
            return ScopeDecision(category="personal_advice", reason="Not for me.")
        if query == FOLLOW_UP and not history:
            return ScopeDecision(category="not_indian_law", reason="No legal topic.")
        return ScopeDecision(category="in_scope")


@pytest.mark.parametrize("overlap", [False, True])
def test_the_scope_check_reads_a_follow_up_with_the_history(make_client, overlap):
    llm = HistoryScopeLLM()
    client = make_client(llm=llm, overlap=overlap)
    conversation, _ = asked(client)

    _, minor = asked(client, FOLLOW_UP, conversation["id"])
    r = ask(client, "So should I sue them?", conversation["id"])

    assert minor["response_type"] == "answer"
    assert parse_sse(r.text)[-1][1]["response_type"] == "refusal"
    assert stages(r) == ["scope_check"]  # refused before any rewrite or search
    if not overlap:  # the rewrite is started during the scope check
        assert len(llm.rewrites) == 1


def test_a_follow_up_neither_reads_nor_writes_the_answer_cache(make_client):
    llm = FollowUpLLM()
    client = make_client(llm=llm, cache=AnswerCache())
    asked(client, FOLLOW_UP)  # cached as a first Query
    conversation, _ = asked(client)

    # The same words as the cached Query, asked as a Follow-up: answered afresh.
    r = ask(client, FOLLOW_UP, conversation["id"])
    assert "generation" in stages(r)

    # And a Follow-up's answer is not served to someone asking those words first.
    asked(client, SECOND, conversation["id"])
    r = ask(client, SECOND)
    assert "generation" in stages(r)
