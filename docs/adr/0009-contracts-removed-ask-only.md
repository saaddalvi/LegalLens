# Contract uploads are removed; LegalLens answers Queries about the law only

LegalLens could also take a user's own Contract (a rent agreement, a job offer, an NDA), explain it in a Contract brief, flag Clauses that differ from Indian law, and answer Queries about it in Contract conversations. In December 2026 the project's owner decided to keep only Ask, and the whole feature was removed: its screens, routes, prompts, evaluation, embedding model and tables.

What was true of the feature when it went:

- **Finding Flagged clauses was weak.** The last evaluation run found 1 of the 4 expected flags on three sample Contracts, and 1 of the 3 flags it returned was expected. Earlier runs were no better than 2 of 4. The sets are tiny, so these are rough figures. Its follow-up answers did well (94% in that run).
- **It was the only part that held private documents.** Contract text was stored in the database and sent to Gemini, and Clause excerpts to Voyage, whose terms allow training on them unless the organisation opts out (ADR 0007).
- **It was a large share of the code.** Removing it took out about 11,000 lines, tests included, along with a second embedding model, a second vector store, a second set of prompts and the daily caps.

Hiding it (removing the links, keeping the code) was rejected: the routes would still accept uploads, and every change to the shared answering code would still have to keep it working. Keeping it as a separate optional package was rejected for the same reason.

**Consequences.**

- ADR 0005 and ADR 0006 no longer apply. ADR 0007 still explains why Voyage embeds the Corpus; its half about Clauses does not apply. ADR 0008's package order is now `evaluation → ask → law → core`, and `Database` has three tables: `users`, `law_conversations` and `law_messages`.
- Migration `0007` drops the Contract tables and the daily counters. It deletes every stored Contract, and its downgrade brings back empty tables only. The older migrations stay, because a new database is built by running them all, so Postgres still needs the pgvector extension.
- "Should I sign this?" is still refused as personal advice, and the Indian Contract Act is still in the Corpus.
- An answer saved earlier may still have an empty `clauses` list on its Points. It is ignored when read.
- The git tag `with-contracts` marks the last version that had the feature. That version does not know migration `0007`, so to run it on a database that has been migrated, first take the database back to `0006` from this version's `backend/`, with `DATABASE_URL` set. The Contract tables come back empty:

  ```bash
  python -c "import os; from alembic import command; from legallens.migrate import config; command.downgrade(config(os.environ['DATABASE_URL']), '0006')"
  ```
