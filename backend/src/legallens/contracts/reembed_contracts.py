"""Re-embed every stored Contract's Clauses: `python -m legallens.reembed_contracts`
(DATABASE_URL and GOOGLE_API_KEY must be set).

Run it after changing the Clause embedding model (ADR 0007). Vectors from different models
have the same size here but mean different things, so Clauses embedded by the old model would
be searched with Query vectors from the new one and come back in the wrong order, without any
error. It embeds the same text the upload did, one Contract at a time, and is safe to run again
after an interruption.
"""

import asyncio
import sys

from sqlalchemy import bindparam, select, update

from ..core.database import CoreDatabase
from ..core.embeddings import Embedder, GeminiEmbedder
from .database import Clause


async def reembed(database: CoreDatabase, embedder: Embedder) -> tuple[int, int]:
    """Returns (Contracts, Clause pieces) re-embedded."""
    async with database.engine.connect() as conn:
        rows = (
            await conn.execute(
                select(Clause.contract_id, Clause.id, Clause.text).order_by(
                    Clause.contract_id, Clause.id
                )
            )
        ).all()
    by_contract: dict[str, list] = {}
    for row in rows:
        by_contract.setdefault(row.contract_id, []).append(row)
    for pieces in by_contract.values():
        vectors = await asyncio.to_thread(
            embedder.embed, [p.text for p in pieces], is_query=False
        )
        async with database.engine.begin() as conn:
            await conn.execute(
                update(Clause)
                .where(Clause.id == bindparam("piece_id"))
                .values(embedding=bindparam("vector")),
                [
                    {"piece_id": p.id, "vector": v}
                    for p, v in zip(pieces, vectors, strict=True)
                ],
            )
    return len(by_contract), len(rows)


def main() -> int:
    database = CoreDatabase.from_env()
    if database is None:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 2

    async def run() -> tuple[int, int]:
        try:
            return await reembed(database, GeminiEmbedder())
        finally:
            await database.dispose()

    contracts, pieces = asyncio.run(run())
    print(f"Re-embedded {pieces} Clause pieces in {contracts} Contracts.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
