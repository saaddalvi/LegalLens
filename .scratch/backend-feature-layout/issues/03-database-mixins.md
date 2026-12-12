# 03: Database composed from mixins

**What to build:** a prefactor with no visible change. Core's database module holds the engine and connection setup, the declarative base, the users and usage tables, and the queries that aren't tied to a feature: ensure and delete user, ping, daily-cap reserve and release, and dispose. The Contract queries (with the Contract, Clause, Contract conversation and Contract message tables) and the Law-conversation queries (with their two tables) become two mixins, still in the old top-level database module. These are composed into one `Database`, whose constructor and methods stay exactly the same. Alembic's metadata still sees every table. See `../spec.md`.

**Blocked by:** 01

**Status:** ready-for-agent

- [x] `Database` has the same constructor, environment-based constructor and public methods as before. Callers and tests don't change.
- [x] Core's database module imports nothing from Contracts or Ask. Feature helpers (Clause counting, conversation titles, turn conversion) live with the mixin that uses them.
- [x] The migrations environment imports every module that defines tables, and the table-set test from 01 still passes.
- [x] Running the migrations against a fresh database produces the same schema, and autogenerate proposes no changes.
- [x] The full suite passes, with no change to what any existing test asserts.
