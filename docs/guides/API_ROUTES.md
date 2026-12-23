# LegalLens: API routes

Reference for the backend HTTP API (FastAPI, `backend/src/legallens/main.py`). Terms in **bold** (Provision, Corpus, Query, Stage, Trust label, Citation) are defined in `GLOSSARY.md`. For what happens behind the routes, see [pipeline.md](pipeline.md) (answering an `/ask` Query), [CONTRACTS.md](CONTRACTS.md) (Contracts), [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md) (sign-in, storage, limits) and [DATA_FLOW.md](DATA_FLOW.md) (where data goes).

## Overview

| Method | Path | Purpose | Auth | Limits | Used by |
|---|---|---|---|---|---|
| GET | `/health` | Liveness: the process is up | None | None | Liveness checks |
| GET | `/ready` | Readiness: the Corpus loads | None | None | `scripts/deploy-wizard.sh` |
| GET | `/acts` | List every Act with its Provision count | None | None | `/law` page |
| GET | `/acts/{act}` | Index of one Act's Provisions (first-line snippets) | None | None | `/law/[act]` page |
| GET | `/provision/{act}/{number}` | Full text of one Provision | None | None | `/law/[act]/[number]` page (where Citations link to) |
| POST | `/ask` | Answer a Query, returned as one JSON body | Bearer | Rate limit | Scripts, simple clients (not the frontend) |
| POST | `/ask/stream` | Answer a Query in a **Law conversation**, streamed as Server-Sent Events with progress Stages, and save it | Bearer | Rate limit | The `/ask` screen of the frontend |
| GET | `/ask/conversations` | The user's Law conversations, the latest asked in first | Bearer | None | Sidebar of the `/ask` screen |
| GET | `/ask/conversations/{cid}` | One Law conversation's Queries and answers | Bearer | None | `/ask/[id]` page |
| DELETE | `/ask/conversations/{cid}` | Delete one Law conversation | Bearer | None | Sidebar of the `/ask` screen |
| POST | `/contracts/stream` | Upload a **Contract** and get its **Contract brief**, streamed | Bearer | Daily cap | `/contracts` screen |
| GET | `/contracts` | The user's Contracts, newest first | Bearer | None | `/contracts` screen |
| GET | `/contracts/{id}` | One Contract: brief, Clauses and its **Contract conversations** | Bearer | None | `/contracts/[id]` page |
| DELETE | `/contracts/{id}` | Delete a Contract and everything of it | Bearer | None | Contract list and page |
| POST | `/contracts/{id}/ask/stream` | Answer a Query about a Contract in a Contract conversation, streamed | Bearer | Rate limit and daily cap | `/contracts/[id]` page |
| GET | `/contracts/{id}/conversations/{cid}` | The turns of one Contract conversation | Bearer | None | `/contracts/[id]` page |
| DELETE | `/contracts/{id}/conversations/{cid}` | Delete one Contract conversation | Bearer | None | Conversation list on the Contract page |
| POST | `/webhooks/clerk` | Clerk's `user.deleted`: delete the user's data | Svix signature | None | Clerk |

- **Base URL:** `http://localhost:8000` locally; the frontend reads it from `NEXT_PUBLIC_API_URL`. The Docker image serves on port 7860.
- **Format:** JSON, UTF-8, except the upload (form data) and the streams (`text/event-stream`). No versioning prefix. A JSON request body needs `Content-Type: application/json` (otherwise **422**).
- **Errors:** `{ "detail": "..." }`. For a **422** raised by request validation, `detail` is a list of field errors.
- **CORS:** allowed origins come from `CORS_ORIGINS` (comma-separated, default `http://localhost:3000`; spaces around the commas are not trimmed). All methods and request headers are allowed, and `Retry-After` and `X-Limit-Scope` are exposed so the frontend can read them.
- **Docs:** FastAPI serves interactive OpenAPI docs at `/docs` and the schema at `/openapi.json`.

---

## Authentication

Every `/ask` and `/contracts` route needs a Clerk session token:

```
Authorization: Bearer <token>
```

`ClerkVerifier` (`auth.py`) checks the RS256 signature against the Clerk instance's JWKS, the expiry (and not-before time), the issuer (`CLERK_ISSUER`) and the `azp` claim, which must be one of `CLERK_AUTHORIZED_PARTIES`. The token's `sub` is the user id.

Any failure is **401** `"Sign in to use LegalLens."` with `WWW-Authenticate: Bearer`. That includes a missing header, an expired token, a JWKS that cannot be fetched, and a backend started without `CLERK_ISSUER` (which refuses every token).

When a database is configured, a user's first authenticated request also creates their `users` row. If that write fails, it is logged and the request carries on, so `/ask` survives a database outage (the routes that need the database then answer 503 themselves). See [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).

---

## Reading the law (no Gemini calls)

These routes read only the Corpus. They need no token and are never rate limited. If the dependencies cannot load they return `503 "The service is unavailable. Please retry shortly."`.

### `GET /acts`

Lists the Acts in the Corpus, sorted by name. The counts below are illustrative; real counts depend on the built Corpus.

```json
[
  { "act": "Constitution of India", "provisions": 123 },
  { "act": "Indian Penal Code", "provisions": 456 }
]
```

### `GET /acts/{act}`

Index of one Act in statute order (`21` before `21A` before `100`). Each entry carries only the first non-empty line of the text, cut to 160 characters, not the full text.

- `act`: the Act name exactly as returned by `/acts` (URL-encode spaces, e.g. `Indian%20Penal%20Code`).
- **404** `"No such Act in the Corpus."` when the name matches nothing.

```json
{
  "act": "Constitution of India",
  "provisions": [
    { "number": "14", "chapter": "Part III", "status": "in_force", "snippet": "The State shall not deny to any person equality before the law…" }
  ]
}
```

### `GET /provision/{act}/{number}`

One Provision, with its full verbatim text.

- `act`: Act name as above. `number`: the Provision number, e.g. `302` or `21A`. The letter may be typed in either case (`21a` finds `21A`).
- **404** `"No such Provision in the Corpus."`

Response (`Provision`):

| Field | Type | Notes |
|---|---|---|
| `act` | string | |
| `chapter` | string | e.g. `Part III`, `Chapter XVI` |
| `number` | string | |
| `status` | `"in_force"` \| `"repealed"` \| `"model"` | |
| `text` | string | Verbatim English Provision text |
| `superseded_by` | string \| null | Set on a repealed Provision: its replacement |
| `supersedes` | string \| null | Set on an in-force Provision: its old equivalent |

References in `superseded_by` / `supersedes` are `"<Act> <number>"`, joined by `"; "` when there are several.

---

## Asking a question

Both routes take the same body and answer through the same `Answerer` (`backend/src/legallens/ask/answering.py`), which runs the Corrective RAG pipeline; they differ in how the result is delivered and in whether it is kept: `/ask/stream` saves each Query and answer to a Law conversation and so needs a database; `/ask` saves nothing and needs none. The routes in `main.py` are thin adapters: the `Answerer` owns the answer cache, the Stage labels, cancellation and the request log line.

### Request body (`AskRequest`)

```json
{ "query": "What is the punishment for theft?" }
```

- `query`: required string. At most 2000 characters, counted before trimming. Leading and trailing whitespace is then trimmed, and what is left must not be blank. Violations return **422**.
- English and Hindi (Devanagari) Queries are supported. The language is detected automatically: Hindi when Devanagari is most of the letters, otherwise English.
- `conversation_id` (`/ask/stream` only, optional): the Law conversation to add this Query to. Without it the Query starts a new one. `/ask` ignores it, and answers every Query on its own. With it, the Query is a **Follow-up**: the model is shown that conversation's last 10 turns only. The scope check reads the Query with them, and a standalone rewrite of it (in its own language) drives retrieval, the Grader and the web Fallback. What is saved, shown and answered is the user's own wording. If the rewrite fails, the Query is searched for as asked.

### Response (`AskResponse`)

| Field | Type | Notes |
|---|---|---|
| `response_type` | `"answer"` \| `"refusal"` | `refusal` when the Query is out of scope |
| `refusal_reason` | string \| null | Set on a refusal |
| `suggested_reformulation` | string \| null | On a refusal, a Query that can be asked as it stands; null when there is none to suggest |
| `answer` | string | The answer text (the Points' texts joined with blank lines), or the refusal or "cannot answer" message |
| `answer_language` | `"en"` \| `"hi"` | |
| `trust_label` | `TrustLabel` | Where the answer came from (below) |
| `citations` | `Citation[]` | The Provisions the Points name, each checked to be one the model was shown; `text` is always the verbatim English Provision text. The Superseding provision of a cited repealed one is added |
| `fallback_sources` | `{ title, url, snippet }[]` | Web sources, when the Fallback was used |
| `points` | `Point[]` | The answer's Points in order, each with its sources (below). Empty for a refusal, a "cannot answer" message and an answer saved before Points were recorded |

A `Citation` has `act`, `chapter`, `number`, `status`, `text`, `superseded_by`, `supersedes` (same meaning as `Provision`).

A `Point` is one paragraph of the answer, with the sources the model says it rests on:

| Field | Type | Notes |
|---|---|---|
| `text` | string | The paragraph |
| `citations` | `{ act, number }[]` | Provisions, each one of the answer's `citations` |
| `clauses` | string[] | Clause numbers, each one of `clause_references`. Always empty from `/ask*` |
| `web` | string[] | URLs, each one of `fallback_sources` |

Every source was shown to the model for this Query. Whether it states what the Point says is not checked. All three lists may be empty. A Superseding provision that LegalLens added is in `citations`, but no Point names it unless the model did too.

**Trust label values** (`TrustLabel` in `models.py`):

| Value | Support | Returned by |
|---|---|---|
| `corpus` | Corpus (at least one Citation) | `/ask*` and Contract Queries |
| `fallback` | Web Fallback | `/ask*` and Contract Queries |
| `corpus_and_fallback` | Both | `/ask*` and Contract Queries |
| `contract` | The user's Contract | Contract Queries only |
| `contract_and_corpus` | Contract and Corpus | Contract Queries only |
| `contract_and_fallback` | Contract and Fallback | Contract Queries only |
| `contract_corpus_and_fallback` | All three | Contract Queries only |
| `none` | No source: a refusal, a "cannot answer" message, or an answer that quotes no Clause, cites nothing and had no web sources | `/ask*` and Contract Queries |

The Corpus counts only when `citations` is not empty, and the Contract only when `clause_references` is not empty. The Fallback counts whenever `fallback_sources` is not empty: those sources were given to the model, and their use cannot be checked.

A refusal is HTTP 200 with `response_type: "refusal"` and `trust_label: "none"`. A "cannot answer" message (no reliable sources, or an answer that still fails the check after a rewrite) is also HTTP 200, with `response_type: "answer"` and `trust_label: "none"`.

### `POST /ask`

Blocks until the whole pipeline finishes, then returns one `AskResponse`.

- **200**: `AskResponse`.
- **401**: no valid token.
- **422**: invalid body.
- **429**: rate limited (see [Limits](#limits)).
- **503** `"The service is unavailable. Please retry shortly."`: the pipeline or its dependencies (Corpus, Gemini) failed.

### `POST /ask/stream`

Same pipeline, returned as `text/event-stream` (Server-Sent Events) so the UI can show progress. Response headers: `Cache-Control: no-cache`, `X-Accel-Buffering: no`.

**401**, **422**, **429**, **404** (`"No such conversation."`: a `conversation_id` that is unknown, malformed or someone else's) and **503** (no database, a database that cannot be reached, or dependencies that cannot load) are returned as ordinary HTTP errors *before* the stream starts. Failures after the stream has started, including a failure to save the answer, arrive as an `error` event.

The Query and its answer are saved together, and a new conversation (titled with its first Query, shortened to 60 characters) is created in the same transaction. A failed or abandoned request saves nothing. Refusals and cached answers are saved like any other.

**Events**

| Event | Data | When |
|---|---|---|
| `stage` | `{ "id": string, "label": string }` | Each time the pipeline enters a Stage. `label` is localised to the Query's language (English or Hindi) |
| `conversation` | `{ "id": string, "title": string }` | The conversation it was saved to; sent just before `answer` |
| `answer` | An `AskResponse` | Final result; the stream then closes |
| `error` | `{ "stage": string \| null, "message": string }` | Answering or saving failed; `stage` is the Stage that was running (null if none had started); the stream then closes |
| *(comment)* `: keepalive` | none | Sent after 10 s of silence so proxies do not idle out; ignore it. All three streams do this |

Example:

```
event: stage
data: {"id": "scope_check", "label": "Checking your question"}

event: stage
data: {"id": "retrieval", "label": "Searching the statutes"}

...

event: conversation
data: {"id": "0b2f…", "title": "What does Article 21 protect?"}

event: answer
data: {"response_type": "answer", "answer": "…", "trust_label": "corpus", …}
```

**Stage ids** (in pipeline order; not all appear on every request):

| id | English label | Notes |
|---|---|---|
| `scope_check` | Checking your question | Always first; out-of-scope Queries end here with a refusal |
| `follow_up` | Understanding your follow-up | Only when the conversation has earlier turns |
| `retrieval` | Searching the statutes | |
| `grading` | Checking whether the statutes answer your question | Skipped in plain-RAG mode (used for evaluation, not by the served app) |
| `fallback` | Searching the web for more information | Only when the Grader's Verdict is ambiguous or incorrect |
| `generation` | Writing the answer | Not reached when the Verdict is incorrect and the Fallback returns nothing |
| `citation_check` | Verifying citations against the statutes | Only when the answer is written from Provisions (not Fallback-only) |
| `citation_recheck` | A citation could not be verified; rewriting and rechecking | When the first answer named a Hallucinated citation, or a Provision or web source that was not shown to the model. A Fallback-only answer can reach it without `citation_check` |

The exact Hindi and English labels live in `STAGE_LABELS` in `backend/src/legallens/ask/answering.py`.

**Client disconnect:** if the client closes the connection, the `Answerer` is cancelled and stops at its next Stage (logged as `client_gone`), so abandoned requests stop spending Gemini quota. `/ask` has no such cancellation.

**Answer cache hit:** the stream contains just `conversation` and `answer`, with no `stage` events.

### `GET /ask/conversations`

The signed-in user's Law conversations, the latest asked in first: `[{ "id": string, "title": string, "created_at": string, "updated_at": string }]`. `updated_at` is when its latest Query was answered. Contract conversations are not in it, and the turns are not included. A user with none gets `[]`.

- **401**: no valid token.
- **503**: no database, or it cannot be reached.

### `GET /ask/conversations/{cid}`

The Queries and answers of one Law conversation, oldest first: `[{ "query": string, "response": AskResponse }]`.

- **401**: no valid token.
- **404** `"No such conversation."`: unknown, malformed or someone else's, so its existence is not revealed.
- **503**: no database, or it cannot be reached.

### `DELETE /ask/conversations/{cid}`

**204**, no body. Removes that conversation and its turns.

- **401**, **404** and **503** as for the `GET` above. Deleting one already deleted is a **404**.

---

## Contracts

Every route here needs a bearer token and a database (`DATABASE_URL`); without a database they answer **503**. Each one reads and writes only the signed-in user's data. On the routes that take an id, one that is unknown, malformed or someone else's is **404** (`"No such Contract."` or `"No such conversation."`), so its existence is not revealed. The two conversation routes say `"No such conversation."` even when it is the Contract id that is wrong. A database that is configured but failing gives a plain **500**, except while a Contract Query's earlier turns are loaded, which is a **503**.

How a Contract is read, split, briefed and answered about is in [CONTRACTS.md](CONTRACTS.md).

### `POST /contracts/stream`

`multipart/form-data` with exactly one of:

| Field | Notes |
|---|---|
| `file` | A PDF or DOCX file, told apart by its first bytes, not its name or content type. At most 20 MB (20 × 1024 × 1024 bytes) |
| `text` | The Contract pasted as text. Blank counts as not sent. A URL-encoded form body also works for this field |

The Contract may be at most 30 pages: a PDF's own page count, or 105,000 characters (30 × 3500) for DOCX and pasted text.

**Errors before the stream**, as ordinary HTTP responses:

| Status | When |
|---|---|
| 400 | The form cannot be parsed, including a `text` field over 1 MB (Starlette's limit on a non-file part) |
| 401 | No valid token |
| 503 | No database, or the dependencies (Corpus, LLM) cannot load |
| 422 | Both `file` and `text`, or neither (`"Send either a file or the pasted text of the Contract."`) |
| 413 | File over 20 MB (`"That file is too large."`) |
| 429 | Daily cap on new Contracts reached |

FastAPI reads the whole form before it checks the token, so even an unauthenticated upload is received in full. `contracts/router.py` raises Starlette's spool threshold so that a file within the size limit stays in memory; a larger one spills to a temporary file on disk before the **413**.

**Events** (same headers and keepalives as `/ask/stream`):

| Event | Data | When |
|---|---|---|
| `stage` | `{ id, label }` | Each Stage as it starts (labels are English only) |
| `answer` | `{ id, title, clause_count, brief }` | The Contract was saved; the stream then closes |
| `refusal` | `{ reason, message }` | The upload cannot be explained; the stream then closes |
| `error` | `{ stage, message }` | The service failed; the stream then closes |

| Stage id | Label | Notes |
|---|---|---|
| `reading` | Reading your file | Where Gemini transcribes a PDF. Sent for DOCX and pasted text too |
| `contract_check` | Checking that it is a Contract in English | |
| `splitting` | Finding the Clauses | |
| `indexing` | Indexing the Clauses | |
| `brief` | Writing the brief | |
| `citation_check` | Verifying Clause references and Citations | |
| `citation_recheck` | Something could not be verified; rewriting and rechecking | Only when the draft held a Hallucinated clause reference or Hallucinated citation |

**Refusal reasons** (`REFUSALS` in `contracts/intake.py`; `message` is a sentence for the user):

| `reason` | When | Stages sent first |
|---|---|---|
| `unsupported_file` | The file starts like neither a PDF nor a ZIP (DOCX), including an empty file | None |
| `too_long` | Over the page or character limit, or a DOCX whose `word/document.xml` unzips to over 20 MB | None |
| `unreadable` | A PDF or DOCX that cannot be parsed | None |
| `unreadable` | No text came out, or no Clauses could be made of it | Up to `reading` or `splitting` |
| `not_a_contract` | Not a Contract | Up to `contract_check` |
| `not_english` | Not in English | Up to `contract_check` |

`answer` carries the new Contract's `id`, its `title` (suggested by the model, cut to 120 characters, else `"Untitled Contract"`), `clause_count` and `brief`:

```
brief = {
  parties: string[],
  purpose: string,
  key_terms: [{ label, value, clause }],
  obligations: [{ party, obligations: [{ text, clauses: string[] }] }],
  flagged_clauses: [{ clause_reference: { number, text }, how_it_differs, citations: Citation[] }]
}
```

Nothing of the Contract is stored unless the intake succeeds: the one write of it is the last step. A client that disconnects cancels the work at its next wait (a model call already running still finishes, unused). A disconnect after that write leaves the Contract saved even though no `answer` arrived, which is why the frontend reloads the list after a dropped connection.

### `GET /contracts`

A list, newest first, of:

| Field | Type | Notes |
|---|---|---|
| `id` | string | UUID |
| `title` | string | |
| `created_at` | datetime | |
| `page_count` | int | Estimated from the length for DOCX and pasted text |
| `clause_count` | int | Distinct top-level Clause numbers: `7.2` and `7(a)` count under 7, and Clause `0` (the text before the first number) is not counted |

### `GET /contracts/{id}`

The fields above, plus:

| Field | Type | Notes |
|---|---|---|
| `clauses` | `{ number, heading, text }[]` | Verbatim, in order. Can be longer than `clause_count` |
| `brief` | object \| null | The Contract brief; null for a Contract uploaded before briefs existed |
| `conversations` | `{ id, title, created_at, updated_at }[]` | Its Contract conversations, the latest asked first (`updated_at`). Empty until a first Query is answered |

A conversation's `title` is its first Query on one line, shortened at a word boundary to at most 60 characters with an ellipsis. The turns are not included.

### `DELETE /contracts/{id}`

**204**, no body. Removes the Contract with its Clauses, vectors and all its Contract conversations.

### `POST /contracts/{id}/ask/stream`

```json
{ "query": "What is the deposit?", "conversation_id": "…" }
```

- `query`: as for `/ask`.
- `conversation_id`: optional. Without it (or with `null`) the Query starts a new Contract conversation; with it the Query is appended to that one, and the model is shown that conversation's last 10 turns only. One that is not this Contract's is **404**. Such a Follow-up is rewritten into a standalone Query for Clause retrieval, Corpus retrieval and the Grader; the saved Query stays as sent, and the Fallback's web search is built from the user's own Queries, never from the rewrite.

**401**, **422**, **404**, **429** (rate limit, or the daily cap, marked `X-Limit-Scope: daily`) and **503** (no database, dependencies that cannot load, or a conversation's earlier turns that cannot be loaded) come before the stream starts, and a Query refused with a 404 or 503 is not counted against the daily cap. The events are:

| Event | Data | When |
|---|---|---|
| `stage` | `{ id, label }` | Each Stage as it starts, labelled in the Query's language |
| `conversation` | `{ id, title }` | Once, just before `answer`: the conversation the Query was saved to |
| `answer` | A `ContractAnswer` (below) | Final result; the stream then closes |
| `error` | `{ stage, message }` | Answering or saving failed; the stream then closes |

| Stage id | English label | Notes |
|---|---|---|
| `scope_check` | Checking your question | Personal advice and unrelated Queries end here with a refusal |
| `follow_up` | Understanding your follow-up | Only when the conversation has earlier turns |
| `clause_retrieval` | Searching your Contract | |
| `clause_grading` | Checking whether your Contract answers your question | |
| `retrieval` | Searching the statutes | |
| `grading` | Checking whether the statutes answer your question | |
| `fallback` | Searching the web for more information | Only when the Verdict on the Corpus is not correct |
| `generation` | Writing the answer | Not reached when there are no Clauses, Provisions or web sources to answer from |
| `citation_check` | Verifying Clause references and citations | Whenever an answer was generated |
| `citation_recheck` | A reference could not be verified; rewriting and rechecking | When the first answer named a Clause, Provision or web source that was not shown to the model, or a Hallucinated citation |

A `ContractAnswer` is an `AskResponse` plus:

| Field | Type | Notes |
|---|---|---|
| `clause_references` | `{ number, text }[]` | The Clauses its Points name, with their stored verbatim text |
| `redirect_to_ask` | bool | True on the refusal of a Query about neither the Contract nor its law |

Differences from `/ask`: a refusal here always has a `suggested_reformulation` (a stock one if the model gave none), and when no Clause bears on the Query, a generated answer starts with `"Your Contract does not address this question."` (or its Hindi equivalent), a Point with no source. There is no answer cache.

The Query and its answer are saved together, in the transaction that creates the conversation when there is none. A refusal is saved like any answer. A Query that fails, or whose client leaves before it is saved, saves nothing and leaves no empty conversation; the work stops at the next Stage boundary.

### `GET /contracts/{id}/conversations/{cid}`

A list of `{ query, response }`, oldest first, where `response` is the `ContractAnswer` that the `answer` event carried. The Contract brief is not part of it.

### `DELETE /contracts/{id}/conversations/{cid}`

**204**. Removes that conversation and its turns; the Contract and its other conversations stay.

---

## Clerk webhook

### `POST /webhooks/clerk`

No bearer token: the request is authenticated by its Svix signature (`svix-id`, `svix-timestamp` and `svix-signature` headers, checked against `CLERK_WEBHOOK_SECRET`; a timestamp more than 5 minutes off is rejected).

| Status | When |
|---|---|
| 200 `{"status": "ok"}` | Signature valid. A `user.deleted` event deletes the user in `data.id` and, by cascade, all their data. Other event types are accepted and ignored |
| 400 `"Invalid webhook signature."` | Missing or bad signature headers, stale timestamp, or a body that is not JSON |
| 503 `"Webhooks are not configured."` | `CLERK_WEBHOOK_SECRET` or `DATABASE_URL` is unset |
| 500 | The delete failed in the database |

---

## Limits

### Rate limit (`/ask`, `/ask/stream`, Contract Queries)

Per signed-in user, in-memory sliding windows: 5 requests per minute and 50 per 24 hours by default, one allowance shared by all three routes. State is per process, so a restart clears it. Rejected requests are not counted, so retrying early does not extend the wait.

Rejection is **429** `"Too many requests. Please wait a moment and try again."` with a `Retry-After` header (seconds). Both windows send the same message and no `X-Limit-Scope`.

The limit runs right after the token check, so a request still uses up a slot when it is then rejected for an invalid field (**422**; unparseable JSON does not), a **404**, a **503** or the daily cap, or is served from the answer cache.

### Daily caps (new Contracts, Contract Queries)

5 new Contracts and 50 Contract Queries per user by default, resetting at midnight UTC, counted in the database (`Database.reserve`). Every Contract Query counts, in a new conversation or an old one.

Rejection is **429** with `Retry-After` (seconds until midnight UTC) and `X-Limit-Scope: daily`:
`"You have reached today's limit of 5 Contracts. It resets at midnight UTC."` (or `... 50 questions about Contracts. ...`).

| Outcome after being counted | Upload | Contract Query |
|---|---|---|
| Success | Counts | Counts |
| Refusal | Given back | Counts |
| Service error (including an upload's 503 on loading dependencies) | Given back | Counts |
| Client leaves | Counts, so leaving cannot reset the cap | Counts |

Requests rejected earlier (400, 401, 404, 413, 422, and a Contract Query's rate limit or 503) are never counted against a daily cap.

The default 24-hour rate limit (50) is also shared with `/ask`, so a user who asks both kinds of Query meets it before the Query cap.

---

## Cross-cutting behaviour

### Answer cache (`/ask`, `/ask/stream` only)

Answers to repeated Queries are remembered in memory, keyed on the Query with spacing and letter case normalised (the cache belongs to one `Answerer`, so it is never shared between pipeline modes). It is shared by all users. Refusals are cached; "cannot answer" messages are not, since they may come from a passing outage. Cache hits skip the pipeline and are logged with `cache_hit`. They still count against the rate limit, because the limit runs first. A Follow-up neither reads nor writes the cache, since its answer depends on the earlier turns.

### Request logging

Each `/ask`, `/ask/stream`, Contract Query and Contract upload that gets as far as answering or intake writes one structured log line (`endpoint`: `ask`, `ask_stream`, `contract_ask_stream`, `contracts_stream`). It holds per-Stage timings, Grader and Citation-check outcomes and how the request ended (`answer`, `refused` for an upload, `error`, `client_gone`), and never the Query, the answer or Contract text, only the Query's length and language (0 characters for an upload). Requests rejected with an HTTP error before that, and `unsupported_file` refusals, write no such line. See `request_log.py`.

### Error summary

| Status | Where | Meaning |
|---|---|---|
| 400 | `POST /contracts/stream` | Unparseable form, or `text` over 1 MB |
| 400 | `/webhooks/clerk` | Invalid signature or body |
| 401 | `/ask*`, `/contracts*` | Missing or invalid bearer token |
| 404 | `/acts/{act}`, `/provision/...` | Act or Provision not in the Corpus |
| 404 | `/contracts/{id}...` | No such Contract or Contract conversation for this user |
| 404 | `/ask/stream`, `/ask/conversations/{cid}` | No such Law conversation for this user |
| 413 | `POST /contracts/stream` | File over 20 MB |
| 422 | `/ask*`, Contract Queries | Invalid body: missing, blank or over-long `query`, wrong content type |
| 422 | `POST /contracts/stream` | Not exactly one of `file` and `text` |
| 429 | `/ask*`, Contract Queries | Rate limited; honour `Retry-After` |
| 429 | `POST /contracts/stream`, Contract Queries | Daily cap reached (`X-Limit-Scope: daily`) |
| 500 | `/contracts*`, `/webhooks/clerk` | A database call failed. Starlette sends this without CORS headers, so a browser sees a network error |
| 503 | `/ready`, browse routes | The Corpus or another dependency cannot load |
| 503 | `/ask`, before an `/ask/stream` starts | Dependencies cannot load; for `/ask`, also a failure while answering |
| 503 | `/ask/stream`, `/ask/conversations`, `/ask/conversations/{cid}` | No database, or it cannot be reached |
| 503 | `/contracts*` | No database; for the upload and Contract Queries, also dependencies that cannot load; for Contract Queries, also earlier turns that cannot be loaded |
| 503 | `/webhooks/clerk` | Not configured |

Checks run in this order: reading the body (400 for a bad form, 422 for unparseable JSON), then the token (401), then the rate limit (429), then field validation (422), then the route's own checks.

---

## Configuration (environment variables)

The app reads only the process environment; locally, start it with `uvicorn legallens.main:app --env-file .env`.

| Variable | Default | Effect on the API |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:3000` | Allowed browser origins, comma-separated |
| `CLERK_ISSUER` | none | Clerk Frontend API URL, used to verify bearer tokens; without it every authenticated route answers 401 |
| `CLERK_AUTHORIZED_PARTIES` | `http://localhost:3000` | Comma-separated frontend origins whose tokens are accepted (`azp`) |
| `CLERK_WEBHOOK_SECRET` | none | Svix signing secret for `/webhooks/clerk`; without it the route answers 503 |
| `DATABASE_URL` | none | Postgres for users, Law conversations, Contracts and daily counts; run `python -m legallens.migrate` against it |
| `RATE_LIMIT_PER_MINUTE` | `5` | Per-user limit on `/ask`, `/ask/stream` and Contract Queries; `0` turns this window off |
| `RATE_LIMIT_PER_DAY` | `50` | The same over 24 hours; `0` turns it off |
| `DAILY_CONTRACT_CAP`, `DAILY_QUERY_CAP` | `5`, `50` | New Contracts and Contract Queries per user per UTC day; `0` disables |
| `ANSWER_CACHE_SIZE` | `500` | Cached answers; `0` disables the cache |
| `ANSWER_CACHE_TTL_SECONDS` | `86400` | Cache lifetime |
| `CHROMA_PATH` | `backend/data/chroma` | Where the Corpus store lives |
| `REQUIRE_CORPUS` | unset | `1`: fail instead of seeding the 3-Provision sample Corpus when the store is empty |
| `WARM_START` | unset | `1`: load the Corpus and make one embedding request at startup, so the first question is fast and a bad `VOYAGE_API_KEY` shows at once |
| `GOOGLE_API_KEY` | none | Gemini access, for answering and Contract intake |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | The Gemini model |
| `GEMINI_FALLBACK_MODEL` | none | A second model tried when a call to the first still fails after its retries |
| `WEB_SEARCH_API_KEY` | none | Web Fallback search (Tavily); without it the Fallback finds no sources |

`backend/.env.example` also lists `TEST_DATABASE_URL`, which only the tests use. The Contract evaluation reads `EVAL_DATABASE_URL`. Neither affects the served API.

---

## Health and readiness

- `GET /health` → `200 {"status": "ok"}`. Only says the process is up; touches nothing else.
- `GET /ready` → `200 {"status": "ready", "provisions": <int>, "fixture": <bool>}` once the Corpus loads. `fixture: true` means only the 3-Provision sample is loaded, which signals a deployment that lost its built Corpus. **503** `"The service is not ready."` if the dependencies fail to load (for example `REQUIRE_CORPUS=1` with an empty store).
- `/ready` does not call Gemini, Tavily or the database, so a missing key or a database outage does not show there. Nor does it run a search: a `WARM_START` whose embedding request failed (for example a missing `VOYAGE_API_KEY`) is logged, but `/ready` can still report ready.

---

## Examples

The authenticated examples need a Clerk session token. With the frontend open and signed in, run `await window.Clerk.session.getToken()` in the browser console. Session tokens are short-lived, so fetch a fresh one if you get a 401.

```bash
# no token needed
curl localhost:8000/acts
curl "localhost:8000/acts/Constitution%20of%20India"
curl "localhost:8000/provision/Constitution%20of%20India/21A"

TOKEN='paste the session token here'

curl -X POST localhost:8000/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"query": "What does Article 21 protect?"}'

# -N disables curl's buffering so events print as they arrive
curl -N -X POST localhost:8000/ask/stream \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"query": "What does Article 21 protect?"}'

# add "conversation_id" to that body to continue a Law conversation; list them, read one, delete it
curl localhost:8000/ask/conversations -H "Authorization: Bearer $TOKEN"
curl "localhost:8000/ask/conversations/$CONVERSATION_ID" -H "Authorization: Bearer $TOKEN"
curl -i -X DELETE "localhost:8000/ask/conversations/$CONVERSATION_ID" -H "Authorization: Bearer $TOKEN"

# upload a file, or pasted text read from a file (note the < instead of @)
curl -N -X POST localhost:8000/contracts/stream \
  -H "Authorization: Bearer $TOKEN" -F 'file=@lease.pdf'
curl -N -X POST localhost:8000/contracts/stream \
  -H "Authorization: Bearer $TOKEN" -F 'text=<lease.txt'

curl localhost:8000/contracts -H "Authorization: Bearer $TOKEN"
curl "localhost:8000/contracts/$CONTRACT_ID" -H "Authorization: Bearer $TOKEN"

# add "conversation_id" to the body to continue a Contract conversation
curl -N -X POST "localhost:8000/contracts/$CONTRACT_ID/ask/stream" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"query": "What is the deposit?"}'

curl "localhost:8000/contracts/$CONTRACT_ID/conversations/$CONVERSATION_ID" \
  -H "Authorization: Bearer $TOKEN"
curl -i -X DELETE "localhost:8000/contracts/$CONTRACT_ID/conversations/$CONVERSATION_ID" \
  -H "Authorization: Bearer $TOKEN"
curl -i -X DELETE "localhost:8000/contracts/$CONTRACT_ID" \
  -H "Authorization: Bearer $TOKEN"
```

## Frontend usage

All calls from the browser send the Clerk token; the `/law` reads are made by the Next.js server without one. See [FRONTEND.md](FRONTEND.md).

| Frontend file (under `frontend/src/`) | Calls |
|---|---|
| `app/chat/conversation.tsx` (through `app/ask/ask-view.tsx`) | `GET /ask/conversations/{cid}` for a saved conversation, `POST /ask/stream` |
| `app/ask/law-conversations.ts` | `GET /ask/conversations` |
| `app/contracts/contracts-screen.tsx` | `GET /contracts`, `POST /contracts/stream` |
| `app/contracts/[id]/contract-view.tsx` | `GET /contracts/{id}` |
| `app/chat/conversation.tsx` (through `contracts/[id]/contract-conversation.tsx`) | `GET /contracts/{id}/conversations/{cid}` for a saved conversation, `POST /contracts/{id}/ask/stream` |
| `app/contracts/confirm-delete.tsx` | `DELETE /contracts/{id}` (through `delete-contract.tsx`), `DELETE /contracts/{id}/conversations/{cid}` and `DELETE /ask/conversations/{cid}` (through `app/chat/conversation-list.tsx`); a 404 counts as already deleted |
| `lib/law-api.ts` | `GET /acts`, `GET /acts/{act}`, `GET /provision/{act}/{number}` (server-side, cached for hours; a 404 is treated as "not found" and any other failure throws, uncached) |

The streams are read with `fetch` and `readEvents` in `lib/sse.ts`, not `EventSource`, which cannot send a POST or an `Authorization` header.
