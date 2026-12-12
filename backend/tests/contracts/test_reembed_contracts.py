"""Re-embedding gives every stored Clause piece a vector from the current embedder, and
leaves the Contract's text, Clauses and ownership alone. Needs a Postgres with pgvector."""

import asyncio

import pytest
from conftest import TEST_DB, connect

from legallens.contracts.clauses import ClausePiece
from legallens.contracts.models import ContractBrief
from legallens.contracts.reembed_contracts import reembed
from legallens.main import Database

BRIEF = ContractBrief(
    parties=[], purpose="", key_terms=[], obligations=[], flagged_clauses=[]
)


class Constant:
    """An embedder whose vectors say which text they came from: the length of the text."""

    def __init__(self):
        self.calls = []

    def embed(self, texts, *, is_query):
        self.calls.append((list(texts), is_query))
        return [[float(len(t))] + [0.0] * 1023 for t in texts]


@pytest.fixture
def stored(pg):
    with connect() as conn:
        conn.execute("TRUNCATE users CASCADE")

    async def store() -> None:
        db = Database(TEST_DB, pooled=False)
        await db.ensure_user("u1")
        for title, pieces in (
            ("One", [ClausePiece("1", "Rent", "Rent is Rs. 5.", 0)]),
            (
                "Two",
                [
                    ClausePiece("1", "Term", "A year.", 0),
                    ClausePiece("1", "Term", "Renewable.", 1),
                ],
            ),
        ):
            await db.add_contract(
                "u1",
                title=title,
                text="x",
                page_count=1,
                pieces=pieces,
                vectors=[[-1.0] + [0.0] * 1023 for _ in pieces],
                brief=BRIEF,
            )
        await db.dispose()

    asyncio.run(store())


def test_every_clause_piece_gets_a_vector_from_the_new_embedder(stored):
    embedder = Constant()

    async def run():
        db = Database(TEST_DB, pooled=False)
        try:
            return await reembed(db, embedder)
        finally:
            await db.dispose()

    assert asyncio.run(run()) == (2, 3)
    assert all(is_query is False for _, is_query in embedder.calls)
    with connect() as conn:
        rows = conn.execute(
            "SELECT text, embedding::text FROM clauses ORDER BY id"
        ).fetchall()
        assert [(t, float(v.strip("[]").split(",")[0])) for t, v in rows] == [
            ("Rent is Rs. 5.", 14.0),
            ("A year.", 7.0),
            ("Renewable.", 10.0),
        ]
        assert conn.execute("SELECT count(*) FROM contracts").fetchone()[0] == 2
