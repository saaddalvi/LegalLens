# Backend: group modules by feature

**Status:** ready-for-agent

## Problem Statement

The backend package is one flat folder of about 40 modules. Which feature a module belongs to shows only in loose filename prefixes. Three files hold one layer each for every feature:

- the app module holds every route, written as closures inside the app factory
- the database module holds every table and every query on one `Database` class
- the models module holds every Pydantic model

Adding or changing a feature means editing all three. A Law conversation change, for example, touched routes, queries and models in three places that also contain all the Contract code. Nothing in the layout shows which way dependencies may point, so a backwards import (shared infrastructure reaching into a feature) goes unnoticed. The flat tests folder of 60+ files has the same problem.

## Solution

Reorganise the backend into one package per feature, plus a shared core. Behaviour does not change.

- **core**: shared infrastructure with no knowledge of any feature (auth, rate limiting, language detection, embeddings, the LLM client, the database engine and the users and usage tables, and the shared model vocabulary)
- **law**: the Corpus, provision references, ingestion, building the Corpus, and the routes for browsing Acts and Provisions
- **ask**: answering a Query about the law (the corrective pipeline, Fallback, Citation checks, the answer cache, the request log), Law conversations, and the ask routes
- **contracts**: Contract intake, Clauses, the Contract brief, Contract conversations, re-embedding, and the Contract routes
- **evaluation**: the answer, retrieval and Contract evaluations and their report

Each feature owns its routes, models, tables and queries. Dependencies point one way, `evaluation → contracts → ask → law → core`, and a test enforces this. The app module only builds shared dependencies and mounts each feature's router. Tests move into matching per-feature folders.

## User Stories

1. As a developer adding to a feature, I want its routes, models, tables and queries in one folder, so that I don't hunt across three shared files.
2. As a developer, I want to tell which feature a module belongs to from where it lives, so that I don't have to infer it from a filename prefix.
3. As a developer working on Contracts, I want Contract code separate from Law conversation code, so that a Contract change can't accidentally touch Ask behaviour.
4. As a developer working on Ask, I want the corrective pipeline, Fallback, Citation checks and answer cache together, so that I can read the whole answering flow in one place.
5. As a developer working on the Corpus, I want ingestion, Corpus building and provision references under law, so that everything about the source law sits together.
6. As a developer, I want shared infrastructure in a core package that imports no feature, so that I can change a feature without breaking core.
7. As a developer, I want a failing test when an import points against `evaluation → contracts → ask → law → core`, so that the layering can't quietly erode.
8. As a reviewer, I want the dependency direction written down and enforced, so that I don't have to police it by eye in every PR.
9. As a developer adding a new feature, I want a clear template (a package with its own routes, models and tables), so that I know where each piece goes.
10. As a developer, I want each feature's routes defined in that feature, so that the app module stays short and only wires routers together.
11. As a developer, I want sign-in, rate limiting, daily caps and the database check shared by every router from one place, so that features don't reimplement them.
12. As a developer, I want the routes, paths, status codes, response bodies and streaming frames to stay exactly the same, so that the frontend needs no change.
13. As a developer, I want the app factory's name and arguments unchanged, so that the existing tests and evaluation code keep working.
14. As an operator deploying the Space, I want the server entry point unchanged, so that the Dockerfile and deploy need no edits.
15. As an operator, I want the documented commands (build the Corpus, migrate, evaluate, re-embed Contracts) to keep working under the same names, so that the README, deploy script and guides stay correct.
16. As an operator running migrations, I want Alembic to keep seeing all 8 tables after the database split, so that autogenerate never proposes dropping a table.
17. As a developer, I want a test that fails if the migration metadata stops holding exactly the 8 current tables, so that a missed import is caught before it reaches a migration.
18. As a developer, I want each feature's tables and queries in that feature while the app still receives one `Database`, so that call sites and tests don't change.
19. As a developer, I want the database schema unchanged, so that the move needs no migration.
20. As a developer, I want Contract models (Clauses, Contract brief, Contract summaries) in contracts, Ask models (requests and the answer) in ask, and browse models (Act summaries, Act index) in law, so that each feature owns its own shapes.
21. As a developer, I want the shared vocabulary (Provision, Citation, Fallback source, Trust label, Conversation references and summaries, and the turn and Clause reference types the LLM client needs) in core, so that core has no feature imports.
22. As a developer, I want tests in folders matching the features, so that I find a feature's tests next to its code.
23. As a developer, I want every existing test to pass unchanged in what it asserts after each step, so that I know the move changed nothing.
24. As a reviewer, I want the move in small commits (one package or one split each), so that each diff is easy to check.
25. As a reviewer, I want moved files to keep their git history, so that blame and log still work.
26. As a coding agent, I want module locations that match the GLOSSARY's sections (Law, Contracts, Conversations), so that I can find code from the domain terms.
27. As a new contributor, I want the developer guides to name the new module locations, so that the docs match the code.
28. As a future maintainer, I want an ADR recording the layout and the layering rule, so that the reasoning survives.

## Implementation Decisions

- **Five packages:** core, law, ask, contracts and evaluation. The app factory, the migration runner and the migrations stay at the top level.
- **Dependency order:** `evaluation → contracts → ask → law → core`. The current imports already follow it. The one exception is the database module, which imports the Contract models and Clause helpers, and splitting it (below) removes that. Contracts may use ask because Contract answering reuses the answering pipeline and Citation checks, and the Contract answer extends the Ask answer.
- **Pure moves first.** Moves use `git mv` and import rewrites only, with no logic changes, leaves first: core, then law, then ask, then contracts and evaluation. No re-export shims are left behind for moved modules, except the command shims below.
- **The LLM client stays whole, in core.** It is one Gemini class that implements every feature's prompts, so the model types it needs (Provision, Fallback source, both conversation turn types and Clause reference) live in the shared core vocabulary. Splitting it per feature is out of scope.
- **The models module splits** into the shared core vocabulary plus one models module per feature, as described in the user stories.
- **The database module splits into per-feature mixins composed into one `Database`.** Core keeps the engine, the declarative base, the users and usage tables, and the user, ping and usage-reservation queries. Contracts owns the Contract, Clause, Contract conversation and Contract message tables and queries. Ask owns the Law conversation and Law message tables and queries. `Database` stays a single object with the same methods and constructor, so `create_app(database=...)` and the tests that build one don't change.
- **Alembic metadata** must import every feature's tables so the shared base sees all 8: `users`, `contracts`, `clauses`, `contract_conversations`, `contract_messages`, `law_conversations`, `law_messages`, `usage`. The schema doesn't change, so no new migration is needed.
- **The app module splits into one router per feature.** The app factory keeps its name and every argument. It builds a small shared context: the lazily built Corpus, LLM and Fallback, the current-user, rate-limit, database-required and UUID checks, and daily-cap reserve and give-back. It passes that context to each feature's router builder and mounts the result. Health, readiness and the Clerk webhook stay in the app module. Route paths, methods, response models, status codes and streaming frames are unchanged.
- **The server entry point** (the app module's `app`) is unchanged.
- **Commands keep their names.** Building the Corpus, evaluation and Contract re-embedding move into their features. Thin top-level shims keep `python -m legallens.build_corpus`, `.evaluate` and `.reembed_contracts` working, and re-export what existing callers import (the evaluation entry and the retrieval run). The migrate command is not moved.
- **Each step is one commit,** and the full suite passes after each.
- **Record the layout and the layering rule as a new ADR** (the next number after 0007).

## Testing Decisions

- **A good test here checks external behaviour:** HTTP responses from the app, results from `Database`, output from commands. It never checks which file something lives in. The move succeeds when the existing suite passes unchanged in what it asserts.
- **Main seam (existing):** the app factory driven over HTTP with the shared fakes and the signed-in helper in the test configuration. Twelve test files already do this, covering Ask, streaming, Law conversations, Contracts, Contract conversations, auth, rate limits, readiness, deletion and daily caps.
- **Database seam (existing):** about a dozen test files build a real `Database`, covering users, Contracts, conversations, request logging, re-embedding and the conversation migration. Because `Database` keeps its shape, these must pass untouched.
- **New check, layering:** one test walks the backend package's imports and fails if any module imports from a package later in `evaluation → contracts → ask → law → core`. Add it when the packages exist, after the last move step.
- **New check, table set:** one test asserts the shared declarative base's metadata holds exactly the 8 tables listed above. Add it with the database split.
- **No per-feature router tests.** Routers are tested through the app factory, which is the highest seam.
- **Test layout:** tests move into core, law, ask, contracts and evaluation folders that mirror the packages. The shared test configuration stays at the root of the tests folder. Test file names are already unique, so pytest needs no package markers.

## Out of Scope

- Splitting the LLM client per feature along its existing protocols for Ask, Contract conversations and Contract documents. That split would also let the two turn types and Clause reference leave core.
- Replacing `Database` with separate per-feature stores.
- Any frontend change, including tidying the frontend's root-level components and its shared helpers folder.
- Any change to behaviour, routes, the database schema, migrations, configuration or deployment.
- Renaming domain concepts or public functions beyond what the module moves need.

## Further Notes

- The GLOSSARY's sections (Law, Retrieval, Corrective loop, Answer, Contracts, Conversations) map onto the packages. Retrieval, Corrective loop and Answer all fall under ask, with the Corpus under law.
- The developer guides (pipeline, auth and database, Contracts, ingestion, data flow) and the README name module paths. Update them in the final step.
- The commands named in the README, the deploy script and the guides must keep working throughout. Check them with each step that touches their modules.

## Comments
