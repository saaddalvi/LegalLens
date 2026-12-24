"""Migration 0007 drops the Contract tables, and only those. Runs against a real Postgres with
pgvector (see the README)."""

import json

import psycopg
import pytest
from alembic import command
from conftest import TEST_DB, connect

from legallens.migrate import config, upgrade

CONTRACT = "11111111-1111-1111-1111-111111111111"
CONVERSATION = "22222222-2222-2222-2222-222222222222"
LAW = "33333333-3333-3333-3333-333333333333"
ANSWER = json.dumps({"type": "answer", "turn": "t", "response": {"answer": "Yes."}})


def tables(conn) -> set[str]:
    rows = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    return {name for (name,) in rows} - {"alembic_version"}


@pytest.fixture
def before():
    """A database at the revision before, holding one user with a Contract and a Law
    conversation."""
    try:
        conn = connect()
    except psycopg.OperationalError as exc:
        pytest.skip(f"no test Postgres at TEST_DATABASE_URL ({exc})")
    with conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        upgrade(TEST_DB, "0006")
        conn.execute("INSERT INTO users (id) VALUES ('user_a')")
        conn.execute("INSERT INTO usage (user_id, day) VALUES ('user_a', '2026-12-01')")
        conn.execute(
            "INSERT INTO contracts (id, user_id, title, text, page_count) "
            "VALUES (%s, 'user_a', 'Rent agreement', '1. Rent', 1)",
            (CONTRACT,),
        )
        conn.execute(
            "INSERT INTO clauses (contract_id, number, heading, text, piece, embedding) "
            "VALUES (%s, '1', 'Rent', '1. Rent', 0, %s::vector)",
            (CONTRACT, str([0.0] * 1024)),
        )
        conn.execute(
            "INSERT INTO contract_conversations (id, contract_id, title) "
            "VALUES (%s, %s, 'What is the rent?')",
            (CONVERSATION, CONTRACT),
        )
        conn.execute(
            "INSERT INTO contract_messages (contract_id, conversation_id, role, payload) "
            "VALUES (%s, %s, 'assistant', %s)",
            (CONTRACT, CONVERSATION, ANSWER),
        )
        conn.execute(
            "INSERT INTO law_conversations (id, user_id, title) "
            "VALUES (%s, 'user_a', 'What is bail?')",
            (LAW,),
        )
        conn.execute(
            "INSERT INTO law_messages (conversation_id, role, payload) "
            "VALUES (%s, 'assistant', %s)",
            (LAW, ANSWER),
        )
        yield conn


def test_the_contract_tables_go_and_users_and_law_conversations_stay(before):
    assert "contracts" in tables(before)
    upgrade(TEST_DB)
    assert tables(before) == {"users", "law_conversations", "law_messages"}
    assert before.execute("SELECT id FROM users").fetchall() == [("user_a",)]
    assert before.execute("SELECT title FROM law_conversations").fetchall() == [
        ("What is bail?",)
    ]
    [(payload,)] = before.execute("SELECT payload FROM law_messages").fetchall()
    assert payload["response"] == {"answer": "Yes."}


def test_the_downgrade_brings_back_the_same_tables_empty(before):
    def columns():
        return before.execute(
            "SELECT table_name, column_name, data_type, is_nullable, column_default "
            "FROM information_schema.columns WHERE table_schema = 'public' "
            "ORDER BY table_name, ordinal_position"
        ).fetchall()

    def rules():
        return before.execute(
            "SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) "
            "FROM pg_constraint WHERE connamespace = 'public'::regnamespace "
            "UNION ALL SELECT tablename, indexname, indexdef FROM pg_indexes "
            "WHERE schemaname = 'public' ORDER BY 1, 2, 3"
        ).fetchall()

    was = columns(), rules()
    upgrade(TEST_DB)
    command.downgrade(config(TEST_DB), "0006")
    assert (columns(), rules()) == was
    assert before.execute("SELECT count(*) FROM contracts").fetchone() == (0,)
    assert before.execute("SELECT count(*) FROM law_messages").fetchone() == (1,)
