# LegalLens: sign-in and the database

Who a request comes from, what is stored about that user, how it is kept apart from other users' data, how it is deleted, and what limits how much one user can do. Terms such as **Contract**, **Clause**, **Contract brief**, **Contract conversation** and **Follow-up** are defined in `GLOSSARY.md`.

Related docs: [API_ROUTES.md](API_ROUTES.md) for request and response bodies, [CONTRACTS.md](CONTRACTS.md) for what the Contract feature does with the data, [DATA_FLOW.md](DATA_FLOW.md) for trust boundaries and privacy, [FRONTEND.md](FRONTEND.md) for sign-in in the browser.

## At a glance

```mermaid
flowchart LR
    B[Browser] -->|sign in| C[Clerk]
    B -->|"Authorization: Bearer session token"| API[FastAPI backend]
    API -->|"fetch public keys (JWKS), cached"| C
    C -->|"user.deleted webhook, Svix-signed"| API
    API -->|"users, Contracts, Clause vectors,<br/>conversations, daily counts"| PG[(Postgres + pgvector<br/>on Neon)]
    API -->|"Provisions, no user data"| CH[(Chroma<br/>the Corpus)]
```

| Concern | Who does it | Where |
|---|---|---|
| Signing in, passwords, sessions | Clerk. LegalLens stores none of it | Clerk's service |
| Sending signed-out visitors to sign in | Next.js proxy (a convenience, not the security boundary) | `frontend/src/proxy.ts` |
| Verifying the token | `ClerkVerifier` | `backend/src/legallens/core/auth.py` |
| Requiring a user on a route | `current_user`, `limit` | `backend/src/legallens/main.py` |
| Tables and every query | `Database`, composed of per-feature mixins | `Database` in `backend/src/legallens/main.py`; the tables and queries live in `core/database.py`, `ask/database.py` and `contracts/database.py` |
| Schema changes | Alembic | `backend/src/legallens/migrate.py`, `migrations/` |
| Per-minute limit and daily caps | `RateLimiter`, `DailyCaps` | `backend/src/legallens/core/rate_limit.py` |

`POST /ask` works without a database (ADR 0005, `docs/adr/0005-contract-clauses-in-pgvector-corpus-in-chroma.md`). `/ask/stream`, which the web app uses and which saves what it answers, the Law conversation routes, the Contract routes and the webhook need it.

---

## 1. Sign-in and token verification

### 1.1 The path of one request

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as Next.js proxy
    participant C as Clerk
    participant A as FastAPI
    participant D as Postgres

    B->>N: GET /ask or /contracts
    N-->>B: signed out, so go to Clerk sign-in
    B->>C: sign in
    C-->>B: session
    B->>C: getToken()
    C-->>B: short-lived session token (JWT)
    B->>A: request with Authorization Bearer token
    A->>A: current_user reads the header
    opt signing keys not cached
        A->>C: GET issuer/.well-known/jwks.json
        C-->>A: public keys
    end
    A->>A: check signature, exp, nbf, iss, azp, sub
    alt token refused or no verifier configured
        A-->>B: 401 with WWW-Authenticate Bearer
    else token accepted
        opt database configured and user not yet remembered
            A->>D: INSERT users ON CONFLICT DO NOTHING
        end
        A-->>B: the route runs for this user id
    end
```

In the browser, the screens call Clerk's `getToken()` and add the `Authorization` header themselves. The proxy only guards pages: `needsSignIn` in `frontend/src/lib/protected-routes.ts` matches `/ask` and `/contracts` (and anything below them), and leaves `/` and `/law` public. The backend never relies on that check. See [FRONTEND.md](FRONTEND.md).

### 1.2 What `current_user` does

`current_user` (inside `create_app` in `main.py`) is a FastAPI dependency:

1. Splits the `Authorization` header. The scheme must be `bearer` (any case), the token must be non-empty, and a verifier must be configured. Otherwise: 401, "Sign in to use LegalLens."
2. Runs `verifier.verify(token)` in a worker thread (`asyncio.to_thread`), because it may fetch keys over the network.
3. On `InvalidToken`, logs `token refused: <reason>` (never the token) and answers 401.
4. If a database is configured, calls `database.ensure_user(user)`. A failure is logged and ignored, so a database outage does not turn into a refused `/ask`.
5. Returns the Clerk user id, a string. That string is the only identity the rest of the backend knows.

The verifier is injected into `create_app` through the `TokenVerifier` protocol, so tests use `FakeVerifier` (`tests/conftest.py`) and the evaluation harness uses its own.

### 1.3 What `ClerkVerifier.verify` checks

| Check | Detail |
|---|---|
| Signature | RS256 only, against the key whose `kid` the token names, from `<CLERK_ISSUER>/.well-known/jwks.json`. An HS256 token is refused |
| `exp` | Required, must be in the future. No clock leeway is configured |
| `nbf`, `iat` | Checked by PyJWT when present: not in the future, again with no leeway |
| `iss` | Required, must equal `CLERK_ISSUER` (a trailing slash is stripped from the setting) |
| `sub` | Required, a non-empty string. This is the user id |
| `azp` | Must be one of `CLERK_AUTHORIZED_PARTIES`, the frontend origins. A token with no `azp` is refused |

No audience is passed to `jwt.decode`, so PyJWT refuses a token that carries a non-empty `aud` claim.

PyJWT errors and `ValueError` become `InvalidToken`. That includes failing to fetch the keys, so an unreachable JWKS endpoint looks like a 401 to the caller, with the real reason only in the log.

**Why `certifi`.** A python.org Python on macOS has no system certificates and could not fetch the JWKS, which would refuse every token. The verifier builds its SSL context from certifi's CA bundle.

**Key caching.** `PyJWKClient` is created once and caches the key set. The following is the behaviour of the version installed locally (PyJWT 2.15.1, not pinned for deployment): the set is cached for 5 minutes, an unknown `kid` forces at most one refresh per 30 seconds, a fetch times out after 30 seconds, and the lookup holds a lock while fetching.

**Verification is offline.** Apart from fetching keys, the backend asks Clerk nothing. A token stays valid until it expires, even if its session was ended or its user deleted in the meantime.

---

## 2. Which routes need what

| Route | Signed in | Per-minute / per-day limit | Daily cap | Database |
|---|---|---|---|---|
| `GET /health`, `GET /ready` | no | no | no | no |
| `GET /acts`, `/acts/{act}`, `/provision/{act}/{number}` | no | no | no | no |
| `/docs`, `/redoc`, `/openapi.json` (FastAPI's defaults, left on) | no | no | no | no |
| `POST /webhooks/clerk` | no, Svix signature instead | no | no | required |
| `POST /ask` | yes | yes | no | optional |
| `POST /ask/stream` | yes | yes | no | required |
| `GET /ask/conversations` | yes | no | no | required |
| `GET /ask/conversations/{cid}` | yes | no | no | required |
| `DELETE /ask/conversations/{cid}` | yes | no | no | required |
| `POST /contracts/stream` | yes | **no** | contracts | required |
| `POST /contracts/{id}/ask/stream` | yes | yes | queries | required |
| `GET /contracts`, `GET /contracts/{id}` | yes | no | no | required |
| `GET`, `DELETE /contracts/{id}/conversations/{cid}` | yes | no | no | required |
| `DELETE /contracts/{id}` | yes | no | no | required |

The order of checks matters for what gets counted:

- **`/ask`:** 401, then the rate limit (429), then dependencies (503). `limit` depends on `current_user`, so unauthenticated requests use up nobody's allowance.
- **`/ask/stream`:** 401, rate limit (429), 503 (no database, or it cannot be reached), 404 (conversation not yours), 503 (answerer cannot be built), then the stream.
- **Upload:** 401, 503 (no database), 422 (neither or both of file and text), 413 (file over 20 MB), daily cap (429), then either a `refusal` event, a 503, or the stream.
- **Contract Query:** 401, rate limit (429), 503 (no database), 404 (Contract or conversation not yours), 503 (answerer cannot be built), daily cap (429), then the stream.

Both limits answer before any stream starts, so a 429 is always a plain HTTP response.

CORS is set from `CORS_ORIGINS` and exposes `Retry-After` and `X-Limit-Scope` so the page can read them. CORS is a browser rule, not authentication. The token travels in a header that the page sets, not in a cookie.

---

## 3. How a user row comes to exist

There is no sign-up step in LegalLens and no `user.created` webhook. The row is created lazily:

- `current_user` calls `Database.ensure_user` on every authenticated request.
- `ensure_user` runs `INSERT ... ON CONFLICT DO NOTHING`, then remembers the id in an in-process set (`Database._known`), so later requests from that user do not touch the database at all.
- `delete_user` removes the id from the set before deleting the row.

The row holds only the Clerk user id and a timestamp. No name, email or other profile data is copied from Clerk.

Every other table hangs off this row by foreign key, so a Contract cannot be stored for a user without it. The cache is per process and trusts itself: if the row disappears by any route other than this process's `delete_user` (a manual SQL delete, a reset database, a second server instance handling the webhook), this process will not recreate it until it restarts, and writes for that user fail on the foreign key.

---

## 4. The Clerk webhook

`POST /webhooks/clerk` is how deleting an account in Clerk deletes the data here (`clerk_webhook` in `main.py`).

1. No `CLERK_WEBHOOK_SECRET` or no database: **503**.
2. The raw body and headers go to `svix.webhooks.Webhook(secret).verify`. The signature is an HMAC-SHA256 over the message id, timestamp and exact body bytes, sent in the `svix-id`, `svix-timestamp` and `svix-signature` headers. The library also rejects a timestamp more than 5 minutes old or ahead.
3. A failed check (or a `ValueError`, such as a body that is not JSON) is **400** "Invalid webhook signature."
4. If `type` is `user.deleted` and `data.id` is a non-empty string, `delete_user(id)` runs.
5. Every correctly signed event, handled or not, answers **200** `{"status": "ok"}`.

Deleting a user who has no row is a harmless no-op, so a redelivery is safe. If the delete itself fails, the exception is not caught and the response is a 500. Whether and when the event is sent again is up to Clerk's delivery service; this code keeps no queue and never reconciles with Clerk's user list.

---

## 5. The database

### 5.1 Connection

`Database` (`db.py`) wraps an async SQLAlchemy engine over psycopg 3.

- `Database.from_env()` returns `None` when `DATABASE_URL` is empty. Creating the engine does not connect, so a wrong address is only discovered on first use.
- `driver_url` rewrites Neon's `postgresql://` or `postgres://` to `postgresql+psycopg://`.
- `pool_pre_ping=True`, because Neon suspends idle computes and drops their connections.
- `pooled=False` opens a connection per use, for tests and the evaluation harness, which run each request on a new event loop.
- The app's lifespan disposes the engine on shutdown.

### 5.2 Schema

```mermaid
erDiagram
    users ||--o{ law_conversations : owns
    law_conversations ||--o{ law_messages : contains
    users ||--o{ contracts : owns
    users ||--o{ usage : "daily counts"
    contracts ||--o{ clauses : "split into"
    contracts ||--o{ contract_conversations : has
    contracts ||--o{ contract_messages : has
    contract_conversations ||--o{ contract_messages : contains

    users {
        text id PK
        timestamptz created_at
    }
    law_conversations {
        uuid id PK
        text user_id FK
        text title
        timestamptz created_at
        timestamptz updated_at
    }
    law_messages {
        bigint id PK
        uuid conversation_id FK
        text role
        jsonb payload
        timestamptz created_at
    }
    contracts {
        uuid id PK
        text user_id FK
        text title
        text text
        int page_count
        jsonb brief
        timestamptz created_at
    }
    clauses {
        bigint id PK
        uuid contract_id FK
        text number
        text heading
        text text
        int piece
        vector embedding
    }
    contract_conversations {
        uuid id PK
        uuid contract_id FK
        text title
        timestamptz created_at
        timestamptz updated_at
    }
    contract_messages {
        bigint id PK
        uuid contract_id FK
        uuid conversation_id FK
        text role
        jsonb payload
        timestamptz created_at
    }
    usage {
        text user_id PK
        date day PK
        int contracts
        int queries
    }
```

Every foreign key is `ON DELETE CASCADE`. All columns are `NOT NULL` except `contracts.brief`.

#### `users`

| Column | Notes |
|---|---|
| `id` text, primary key | The Clerk user id |
| `created_at` | Default `now()` |

#### `law_conversations` and `law_messages`

The saved Law conversations of Ask. `law_conversations` has `id`, `user_id` (references `users.id`, indexed, **the ownership column**), `title` (as for Contract conversations), `created_at` and `updated_at`. `law_messages` has `id`, `conversation_id` (indexed), `role`, `payload` and `created_at`, with payloads shaped like those of `contract_messages` below, the answer being an `AskResponse`.

A conversation is created in the same transaction as its first Query and answer (`add_law_turn`), so a failed or abandoned Query leaves nothing. A user can delete one conversation, which takes its messages with it (`delete_law_conversation`); deleting the user deletes all of them, by cascade.

#### `contracts`

| Column | Notes |
|---|---|
| `id` uuid, primary key | Generated in Python (`uuid4`) |
| `user_id` | References `users.id`. Indexed. **The ownership column**: all access control leads here |
| `title` | From the Contract check, cut to 120 characters, or "Untitled Contract" |
| `text` | The whole extracted text. The uploaded file is never stored |
| `page_count` | Real pages for a PDF, an estimate from length otherwise |
| `brief` jsonb, nullable | The Contract brief: `parties`, `purpose`, `key_terms`, `obligations`, `flagged_clauses`. Null only for a Contract uploaded before briefs existed |
| `created_at` | Orders the Contract list, newest first |

#### `clauses`

One row per **piece** of a Clause: a long Clause is several rows with the same `number`.

| Column | Notes |
|---|---|
| `id` bigint identity, primary key | Insertion order, which is reading order. Pieces are joined in this order |
| `contract_id` | References `contracts.id`. Indexed |
| `number`, `heading`, `text` | The Contract's own numbering; `0` is the text before the first numbered Clause |
| `piece` | 0 for the first or only piece |
| `embedding` `vector(1024)` | `gemini-embedding-2` at 1,024 dimensions (`EMBEDDING_DIMENSIONS`; ADR 0007) |

There is no owner column: ownership comes through the Contract. There is no vector index either. A search first narrows to one Contract's rows and then orders them by cosine distance, which is cheap for a document of about 30 pages.

#### `contract_conversations`

| Column | Notes |
|---|---|
| `id` uuid, primary key | |
| `contract_id` | References `contracts.id`. Indexed |
| `title` | The first Query on one line, at most 60 characters with an ellipsis (`conversation_title`) |
| `created_at`, `updated_at` | `updated_at` is bumped by each new turn; the list is ordered by it |

A conversation row exists only once it has a Query and its answer.

#### `contract_messages`

| Column | Notes |
|---|---|
| `id` bigint identity, primary key | Order of messages |
| `contract_id` | References `contracts.id`. Indexed |
| `conversation_id` | References `contract_conversations.id`. Indexed |
| `role` | `user` or `assistant`. Plain text, no database constraint |
| `payload` jsonb | See below |
| `created_at` | |

Each turn is two rows sharing a `turn` id:

```json
{"type": "query",  "turn": "<uuid>", "text": "..."}
{"type": "answer", "turn": "<uuid>", "response": { "...a ContractAnswer...": true }}
```

`_turns` pairs them by `turn` rather than by adjacency, and drops an answer with no Query. `contract_id` repeats what the conversation already says; `add_turn` keeps the two consistent, since no database constraint does.

#### `usage`

| Column | Notes |
|---|---|
| `user_id`, `day` | Composite primary key. `day` is the UTC date |
| `contracts`, `queries` | Counters, default 0 |

One row per user per day on which something was counted. Nothing prunes old rows.

Alembic also keeps its own `alembic_version` table.

**Not stored anywhere in the database:** Queries and answers of `POST /ask`, uploaded files, per-minute rate limit state (memory only).

---

## 6. Migrations

Run them with `python -m legallens.migrate` (needs `DATABASE_URL`). `migrate.py` builds the Alembic config in code, so there is no `alembic.ini`, and the scripts ship inside the package. It doubles any `%` in the URL because Alembic's config parser treats it specially. `migrations/env.py` runs online only, and all pending revisions run inside one transaction, so a failed upgrade leaves the schema as it was.

The backend does **not** migrate on startup: the Dockerfile only starts uvicorn. Migrate before starting a new release (the deploy wizard offers to).

| Revision | What it does |
|---|---|
| `0001_users` | `CREATE EXTENSION IF NOT EXISTS vector`, creates `users`. Downgrade drops the table and leaves the extension |
| `0002_contracts_and_clauses` | Creates `contracts` and `clauses` (with `vector(1024)`) and their indexes |
| `0003_contract_messages` | Creates `contract_messages`: then one conversation per Contract, with the Contract brief as its first message |
| `0004_usage` | Creates `usage` |
| `0005_contract_conversations` | Several Contract conversations per Contract, described below |
| `0006_law_conversations` | Creates `law_conversations` and `law_messages`. Nothing to backfill |

`0005` changes data as well as schema:

1. Creates `contract_conversations`, adds `contracts.brief` and a nullable `contract_messages.conversation_id`.
2. Moves each brief from its message into `contracts.brief`, then deletes the brief messages.
3. For each Contract that still has messages, creates one conversation, titled with its first Query and dated from its first and last message, and points the messages at it. A Contract with no Queries gets none.
4. Makes `conversation_id` `NOT NULL`.

It imports `conversation_title` from `db.py` (defined in `ask/database.py`), so editing that function would change what this old migration produces on a fresh run over old data. Its downgrade merges all of a Contract's conversations back into one, losing their boundaries and titles. `tests/contracts/test_conversation_migration.py` seeds rows at `0004`, upgrades and checks the result.

---

## 7. Isolation between users

There is no row-level security in Postgres, and the app uses a single database role. Isolation is entirely the application's job, with these habits:

1. **The user id comes only from the verified token.** No route reads it from the path, query or body. (The webhook takes one from its body, but only after the signature check.)
2. **Every Contract method on `Database` takes `user_id`** and ties the query to `contracts.user_id`.
3. **Child tables are reached through the Contract.** `search_clauses` and `get_clauses` join `clauses` to `contracts` and filter on both ids. Conversation reads, appends and deletes all use `_owned_conversation`, which requires the conversation id, its Contract id and the owner to match, so a conversation id cannot be used under another Contract.
4. **Check, then read.** `get_contract` and `get_conversation` first prove ownership, then fetch child rows by id alone on the same connection. If you add a method like these, keep the check first.
5. **Not yours looks like not there.** Both give 404, so ids cannot be probed. `require_uuids` turns a malformed id into the same 404.
6. **Writes check too.** `add_turn` raises `LookupError` if the Contract or conversation is not the user's. `delete_contract` and `delete_conversation` return false, which becomes 404.

`/ask` has an **answer cache** shared between users, keyed on the Query (see [pipeline.md](pipeline.md)). Only a conversation's first Query uses it, so nothing that depends on one user's history is cached. Contract answers are never cached.

---

## 8. Transactions that matter

| Operation | What is atomic | Why it matters |
|---|---|---|
| `add_contract` | The `contracts` row (with brief) and every `clauses` row | A Contract is never half-indexed. It is the last step of intake, so a refusal or failure stores nothing |
| `add_turn` | Creating or touching the conversation, plus both messages | No empty conversations and no Query without its answer. For an existing conversation, the `UPDATE` of `updated_at` also locks the row against a concurrent delete until commit |
| `reserve` | One `INSERT ... ON CONFLICT DO UPDATE ... WHERE count < cap` | Concurrent requests cannot both take the last slot |
| `release` | One `UPDATE` using `greatest(count - 1, 0)` | A count never goes negative |
| `delete_user`, `delete_contract`, `delete_conversation` | One `DELETE`, cascades included | Nothing of the deleted thing is left behind |
| `upgrade` | All pending migrations | No half-migrated schema |

A reservation and the work it pays for are **separate** transactions. If the process dies in between, the count stays spent.

If a Contract or conversation is deleted while an answer is being written about it, the save fails and the stream ends in `error`.

---

## 9. Deletion

| Action | Trigger | What goes |
|---|---|---|
| Delete a conversation | `DELETE /contracts/{id}/conversations/{cid}` | The conversation and its messages |
| Delete a Contract | `DELETE /contracts/{id}` | The Contract, its text, brief, Clauses, vectors, conversations and messages. The day's `usage` count stays |
| Delete an account | Clerk's `user.deleted` webhook | The `users` row, all Contracts and everything under them, and `usage` rows |

These are hard deletes with 204 (the webhook: 200). There is no soft delete and no route in LegalLens for deleting an account: that starts in Clerk. What Clerk, Neon backups or model providers retain is outside this code; see [DATA_FLOW.md](DATA_FLOW.md).

An account's data is deleted only if the webhook is configured and delivered. Users deleted while it was not keep their rows.

---

## 10. Limits

Two independent mechanisms protect the model quota.

| | Per-minute / per-day limit | Daily caps |
|---|---|---|
| Class | `RateLimiter` | `DailyCaps` plus `Database.reserve` |
| Applies to | `/ask`, `/ask/stream`, Contract Queries, sharing **one** allowance | Uploads (`contracts`) and Contract Queries (`queries`), counted separately |
| Defaults | 5 per 60 seconds, 50 per 24 hours | 5 Contracts, 50 Queries per UTC day |
| Window | Sliding | Calendar day, resets at midnight UTC |
| Storage | Process memory, lost on restart | The `usage` table |
| 429 headers | `Retry-After` | `Retry-After` and `X-Limit-Scope: daily` |
| Off | Both settings 0 (one at 0 turns off that window only) | That cap set to 0 |
| Refunds | None | Uploads only |

### 10.1 `RateLimiter`

For each user id it keeps a queue of request times from the last 24 hours, behind a thread lock. `check` drops old entries, works out the wait for whichever windows are full, and returns the longer one. A rejected request is not recorded, so retrying early does not extend the wait. Past 10,000 tracked users, idle ones are swept.

Things that follow from this:

- A request counts as soon as it passes the check, even if it then gets a 404, a 503, a daily-cap 429, or a cached answer.
- With the defaults, `/ask` and Contract Queries draw on the same 50 per 24 hours, so a user who also uses `/ask` meets this limit before the 50 Contract-Query cap.
- The message is "Too many requests. Please wait a moment and try again." even when `Retry-After` is many hours.

### 10.2 Daily caps: when counted, when given back

`reserve` in `main.py` (used by `contracts/router.py`) counts **before** any work or stream starts and returns the day it counted on. `give_back` releases that same day, so a refusal that arrives after midnight does not credit the new day. If giving back fails, it is logged and the count stays.

| What happens | Counted? |
|---|---|
| 401, 404, 413, 422, rate-limit 429, and a Contract Query's 503 | No, these come before the reservation |
| Over the cap (429) | No |
| **Upload** ends in `answer` | Yes (deleting the Contract later does not return it) |
| Upload ends in `refusal` (wrong file type, unreadable, too long, not a Contract, not English) | No, given back |
| Upload ends in `error`, or intake cannot be built (503) | No, given back |
| Upload: the client disconnects | **Yes**, otherwise leaving would reset the cap |
| **Contract Query**: answer, refusal, or "cannot answer" | Yes |
| Contract Query: `error`, or the client disconnects | **Yes**, a Query is never given back |
| `/ask` Query | Never; daily caps do not apply |

---

## 11. Settings, and what happens when something is missing

Values are read when `main.py` builds the module-level `app`. `backend/.env.example` lists them.

| Variable | Default | If missing or off |
|---|---|---|
| `CLERK_ISSUER` | none | A warning at startup. **Every** signed-in route answers 401, Contract routes included. Public routes work |
| `CLERK_AUTHORIZED_PARTIES` | `http://localhost:3000` | The default applies only when the variable is unset. Set but empty refuses every token. Values are trimmed; a trailing slash will not match |
| `DATABASE_URL` | none | `POST /ask` works. `/ask/stream`, so the web app's Ask page, `/ask/conversations` and the `/contracts` routes answer 503 (a malformed Contract id may get 404 first). The webhook answers 503 |
| `CLERK_WEBHOOK_SECRET` | none | The webhook answers 503; nothing else changes |
| `CORS_ORIGINS` | `http://localhost:3000` | Split on commas **without** trimming spaces |
| `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY` | 5, 50 | Both 0 or below: no limiter |
| `DAILY_CONTRACT_CAP`, `DAILY_QUERY_CAP` | 5, 50 | 0 or below: that cap is off |
| `TEST_DATABASE_URL` | the local Docker address | Tests only. Read the warning in section 13 |

A non-numeric limit or cap stops the app from starting.

**A database that is configured but broken** behaves differently from a missing one:

| Situation | `POST /ask` | `/ask/stream`, `/ask/conversations` | Contract routes and webhook |
|---|---|---|---|
| Unreachable | Answers, after the `ensure_user` attempt fails | 503 | Unhandled error, so 500 (not 503). Inside a stream, an `error` event |
| Not migrated | Answers; "could not record the user" is logged | 503 where a missing table is read; otherwise an `error` event when saving | 500 |

`/ready` checks only the Corpus, so it reports ready in both cases.

The frontend needs `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY` and `NEXT_PUBLIC_API_URL`; see [FRONTEND.md](FRONTEND.md).

---

## 12. Deployment: the sign-in and database steps

`scripts/deploy-wizard.sh` walks through them (nothing is deployed yet, per `README.md`):

- **Clerk keys.** It asks for the publishable key and derives `CLERK_ISSUER` by base64-decoding the host inside it, then checks that the JWKS answers.
- **Neon.** It asks for a connection string for a database used only by the live site, and offers to run the migrations before anything is deployed.
- **Render settings.** You add `DATABASE_URL`, `CLERK_WEBHOOK_SECRET`, `CLERK_ISSUER`, `CLERK_AUTHORIZED_PARTIES` and `CORS_ORIGINS` as environment variables of the service.
- **Webhook.** An endpoint at `<backend>/webhooks/clerk` subscribed to `user.deleted` only.
- **Final check.** An unsigned POST to the webhook must return 400 (503 means not configured). This proves a secret and a database URL are set, **not** that the secret is the right one or the database reachable.

It keeps what you paste (including the database connection string but not the registry token) in `.deploy.env`, which is gitignored and created readable by you only. It advises a Clerk development instance while the site is on a `*.vercel.app` address.

---

## 13. Local test database

The database tests need a real Postgres with pgvector. From `README.md`:

```bash
docker run -d --name legallens-test-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=legallens_test \
  -p 54329:5432 pgvector/pgvector:pg17
cd backend && .venv/bin/python -m pytest
```

> **Warning: the tests run `DROP SCHEMA public CASCADE` on `TEST_DATABASE_URL`.** Never point it at a database with anything you want to keep.
>
> Also never leave it **set but empty**. The default (`postgresql://postgres:postgres@localhost:54329/legallens_test`) applies only when the variable is unset. `backend/.env.example` contains an empty `TEST_DATABASE_URL=`; if that is exported into your shell, the tests pass an empty string to psycopg, which connects using libpq's own defaults and `PG*` variables, and drops that database's `public` schema. Delete the line or give it a value.

How it works:

- The `pg` fixture in `tests/conftest.py` (module scope) drops and recreates `public`, then runs `upgrade` to head. `test_conversation_migration.py` does its own drop, to stop at `0004`.
- Fixtures then `TRUNCATE users CASCADE` between tests.
- **If the database is unreachable, these tests are skipped, not failed.** A green run may not have tested the database at all; check the skip count (`pytest -rs`).
- The tests build `Database(TEST_DB, pooled=False)` and never read `DATABASE_URL` for it.
- The Contract evaluation likewise takes `--database-url` or `EVAL_DATABASE_URL` and ignores `DATABASE_URL`; it writes to whatever you give it.

| Test file | Covers | Needs Postgres |
|---|---|---|
| `test_clerk_verifier.py` | Signature, expiry, issuer, party, subject, `from_env` | no |
| `test_auth.py` | 401 before any work, public routes, limits per user, token not logged | no |
| `test_rate_limit.py` | Windows, shared allowance, `Retry-After`, settings | no |
| `test_users_db.py` | Row creation, webhook signature and deletion, `/ask` with no or dead database | partly |
| `tests/contracts/test_delete_and_caps.py` | Cascades, caps, refunds, midnight, CORS headers | yes (except the settings test) |
| `tests/contracts/test_conversation_migration.py` | Migration `0005` on old rows | yes |
| `test_law_conversations.py` | Saving and reading Law conversations, ownership, cascade, 503s | yes |
| `tests/contracts/test_contracts.py`, `test_contract_conversation.py` | Among much else, sign-in and other users' ids getting 404 | partly |

---

## 14. Known gaps and risks

Found by reading the code. None of these was reproduced against a running service.

**Abuse and cost**

- **Uploads that fail are free and unthrottled.** `/contracts/stream` has no per-minute limit, and a refused or errored upload is given back. A signed-in user can repeat, say, a long non-Contract PDF indefinitely, costing Gemini calls each time without ever reaching the daily cap.
- **Bodies are read before sign-in is checked.** FastAPI parses a form body before running dependencies, and the app sets no total request size limit, so an unauthenticated large upload is received in full (spilling to a temporary file past about 20 MB) before the 401.
- The per-minute limiter lives in memory: a restart (including a sleeping Render service waking) clears it, and several instances would each count separately.
- A Contract Query that fails because of the service still costs one of the day's Queries. The spec says every Query counts, but uploads are treated more generously.

**Accounts and deletion**

- **A deleted user's unexpired token recreates their row.** Tokens are verified offline, and the next request after `user.deleted` inserts the row again (`test_valid_user_deleted_removes_the_row_and_a_new_request_recreates_it` expects this). Anything stored in that window has no later webhook to remove it. Clerk's tokens are short-lived, which narrows the window; their lifetime is not set or checked here.
- The `_known` cache can disagree with the database (section 3), including a narrow race between `ensure_user` and `delete_user` in the same process.
- Deletion depends on the webhook arriving. Nothing reconciles missed events.
- A disconnect that lands just as `add_contract` commits could leave a stored Contract the client was never told about, because cancellation and the commit are not coordinated.

**Availability**

- **A hanging database can stall `/ask`.** `ensure_user` is awaited before the answer. psycopg's default connect timeout is 130 seconds (version 3.3.9, installed locally) and the code sets none, so unless the URL carries `connect_timeout`, a database that drops packets can delay every request from a not-yet-remembered user. The test for a dead database uses a refused port with `connect_timeout=1`.
- Database failures on Contract routes surface as 500. Starlette produces unhandled 500s outside the CORS middleware, so the browser is likely to see a network error instead.
- If Clerk's JWKS cannot be fetched once the cached keys expire, all signed-in routes answer 401 ("Sign in to use LegalLens"), which misdescribes the problem. Verifications queue behind the fetch lock meanwhile.

**Defence in depth and upkeep**

- Isolation rests on every query being written correctly: there is no row-level security as a second line.
- Stored `brief` and answer JSON is re-validated against the current Pydantic models on read, with no version field. An incompatible model change would break old rows unless a migration rewrites them.
- `backend/constraints.txt` pins none of the sign-in or database libraries, so a deployment may run newer versions than the ones tested.
- Some text lags behind the code: `.env.example`, the `auth.py` startup warning and `README.md` describe sign-in or limits as covering only `/ask` and `/ask/stream`; several places say Contracts will be stored "later"; ADR 0005 says queries filter on the Contract's id, while the access control is the owner's `user_id`.

---

## 15. File map

| File | What is in it |
|---|---|
| `backend/src/legallens/core/auth.py` | `ClerkVerifier`, `TokenVerifier`, `InvalidToken` |
| `backend/src/legallens/main.py` | `create_app`, `current_user`, `limit`, `clerk_webhook`, `reserve`, `give_back`, `require_uuids`, `Database` (composed from the three database modules below), the health, readiness and webhook routes |
| `backend/src/legallens/contracts/database.py` | Contract, Clause and Contract conversation tables and queries, `_owned_conversation`, `EMBEDDING_DIMENSIONS` |
| `backend/src/legallens/ask/database.py` | Law conversation tables and queries, `conversation_title` |
| `backend/src/legallens/core/database.py` | `driver_url`, the users and usage tables and queries |
| `backend/src/legallens/core/rate_limit.py` | `RateLimiter`, `DailyCaps` |
| `backend/src/legallens/migrate.py` | `upgrade`, the `python -m legallens.migrate` entry point |
| `backend/src/legallens/migrations/env.py`, `versions/` | Alembic environment and the five revisions |
| `backend/.env.example` | Settings |
| `frontend/src/proxy.ts`, `frontend/src/lib/protected-routes.ts` | Which pages require sign-in |
| `scripts/deploy-wizard.sh` | Guided deployment, including Clerk, Neon and the webhook |
| `backend/tests/conftest.py` | `FakeVerifier`, `auth_for`, the `pg` fixture |
| `docs/adr/0005-contract-clauses-in-pgvector-corpus-in-chroma.md` | Why two stores |
