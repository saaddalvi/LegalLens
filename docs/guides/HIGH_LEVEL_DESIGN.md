# LegalLens: high-level design

The shape of the whole system: its parts, how a request moves through them, what is stored, and what limits it. The other guides hold the detail, and each section links to them. Terms such as **Query**, **Provision**, **Corpus**, **Verdict**, **Fallback**, **Citation**, **Point** and **Law conversation** are defined in [GLOSSARY.md](../../GLOSSARY.md).

## 1. Purpose and scope

LegalLens answers laypeople's questions about Indian law, in English or Hindi. Answers are grounded in statute text and link to the Provisions they cite. It is information, not legal advice.

| In scope | Out of scope |
|---|---|
| Questions about Indian law, including what remedies exist | Choosing for the user ("should I sue?") |
| Follow-ups within a saved Law conversation | Reading users' own documents ([ADR 0009](../adr/0009-contracts-removed-ask-only.md)) |
| Reading the Corpus without signing in | Case law and State amendments |

The design puts **verifiability before fluency**. A Citation's text comes from the Corpus, never from the model, and no answer reaches the browser before its Citation check.

The Corpus holds 3,895 Provisions from 24 Acts. Topics outside it are answered from the web, and the Trust label says so.

## 2. System context

```mermaid
flowchart LR
    U((User)) --> B[Browser]
    B -->|pages| FE["Next.js app<br/>(Vercel)"]
    B -->|"JSON and SSE<br/>with a Clerk token"| API["FastAPI backend<br/>(Railway, Docker)"]
    B -->|sign in| CL[Clerk]
    FE -->|"law reads, no token"| API

    API --> CH[("Chroma<br/>the Corpus, in the image")]
    API --> PG[("Postgres<br/>(Neon)")]
    API --> GM["Gemini<br/>all language model calls"]
    API --> VY["Voyage<br/>embeddings"]
    API --> TV["Tavily<br/>web Fallback"]
    API -->|"public keys (JWKS)"| CL
    CL -->|"user.deleted webhook"| API
```

| Container | Built with | Holds state? |
|---|---|---|
| Web app | Next.js 16 (App Router), React 19, Tailwind 4 | Cached `/law` reads |
| Backend | Python 3.14, FastAPI, Pydantic, SQLAlchemy | Rate limit counts and answer cache, in memory |
| Corpus | Chroma, on the backend's disk | Read-only at run time |
| Database | Postgres | Users and Law conversations |

The browser calls the backend directly. There are no Next.js API routes in between, so the backend must allow the site's origin through CORS.

## 3. Components

### 3.1 Backend

One package per feature, with dependencies pointing one way ([ADR 0008](../adr/0008-backend-packages-by-feature-with-one-way-layering.md), enforced by `tests/core/test_layering.py`).

```mermaid
flowchart TD
    MAIN["main.py<br/>composition root"] --> ASK
    MAIN --> LAW
    MAIN --> CORE
    EV["evaluation<br/>golden sets, judge, report"] --> ASK["ask<br/>Answerer, Pipeline, Citation check,<br/>Fallback, cache, request log,<br/>Law conversations"]
    ASK --> LAW["law<br/>Corpus, Provision references,<br/>ingestion, browse routes"]
    LAW --> CORE["core<br/>Gemini, embeddings, sign-in,<br/>rate limit, database, SSE, shared models"]
```

The part worth knowing best is the split inside `ask`:

| Module | Owns |
|---|---|
| `router.py` | HTTP: `/ask`, `/ask/stream`, Law conversations |
| `answering.py` (`Answerer`) | What surrounds an answer: cache, Stage labels, cancellation, request log, saving |
| `pipeline.py` (`Pipeline`) | The answer itself, Stage by Stage |
| `retrieval.py` | Which Provisions to fetch, and the Verdict thresholds |
| `citation_check.py` | Which of each Point's sources were really shown to the model |

The routes and the evaluation both answer through `Answerer`, so what is measured is what is served. The pipeline is plain Python; LangChain is used only as the Gemini client.

External services sit behind small interfaces (`LLM`, `WebFallback`, `Embedder`, `TokenVerifier`), and `create_app` accepts replacements, which is how tests run without them.

### 3.2 Frontend

| Area | Access | Rendering |
|---|---|---|
| `/` landing page | public | Next.js |
| `/law`, Acts and Provisions | public | Server Components with cached reads |
| `/ask`, `/ask/[id]` | signed in | Client side, calls the backend and reads the stream |
| `/sign-in`, `/sign-up` | public | Clerk's forms |

`proxy.ts` sends signed-out visitors away from `/ask`. That is a convenience: the security boundary is the backend's token check. See [FRONTEND.md](FRONTEND.md).

## 4. Key flows

### 4.1 Asking a Query

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant D as Postgres
    participant W as Answerer (worker thread)

    B->>A: POST /ask/stream (token, Query, conversation id?)
    A->>A: verify token, check rate limit
    A->>D: check the database, load earlier turns
    A->>W: answer the Query
    loop each Stage
        W-->>B: event stage
    end
    W->>D: save Query and answer (one transaction)
    W-->>B: event conversation
    W-->>B: event answer
```

- **Only Stages are streamed.** The answer arrives whole, after the Citation check. Its words are revealed gradually by the browser.
- **Saved before sent.** If saving fails, the stream ends in an `error` event and no answer is shown.
- **Leaving stops the work** at the next Stage, and nothing is saved.
- **The answer cache** is keyed on the Query, shared between users, and skipped for Follow-ups. A hit has no Stages but is still saved.
- `POST /ask` is the plain JSON route. It saves nothing and needs no database.

### 4.2 Corrective RAG

The central design choice ([ADR 0001](../adr/0001-corrective-rag-with-general-web-fallback.md), [ADR 0004](../adr/0004-llm-scored-verdict-and-tavily-fallback.md)): grade what was retrieved, and search the web only when the Corpus does not answer.

```mermaid
flowchart TD
    Q[Query] --> S{"Scope check"}
    S -->|out of scope| R[Refusal]
    S -->|in scope| F{Follow-up?}
    F -->|yes| RW["Rewrite to stand alone"]
    F -->|no| RET
    RW --> RET["Retrieve from the Corpus"]
    RET --> G{"Grader score"}
    G -->|"0.7 or more: correct"| GEN
    G -->|"between: ambiguous"| W1["Web Fallback,<br/>keep the Provisions"]
    G -->|"0.3 or less: incorrect"| W2["Web Fallback,<br/>drop the Provisions"]
    W1 --> GEN
    W2 -->|sources found| GEN["Generate Points"]
    W2 -->|no sources| NA["Cannot answer"]
    GEN --> C{"Citation check"}
    C -->|passes| OK["Answer, Citations, Trust label"]
    C -->|fails| AGAIN["Regenerate once"]
    AGAIN -->|a usable answer| OK
    AGAIN -->|still hallucinated| BL[Blocked]
```

- **Retrieval** fetches any Provision the Query names ("IPC 302") directly, adds the 15 nearest by embedding, and brings in the Superseding provision of anything repealed.
- **A Follow-up's rewrite** drives retrieval, grading and the Fallback. Generation still sees the user's own words, with up to 10 earlier turns.
- **Two kinds of failed check.** A Hallucinated citation blocks the answer if the rewrite has one too. A source that exists but was not shown to the model is dropped, and the answer is kept.
- **The Fallback** searches official domains first, then the open web only if they return nothing.

A first Query makes three Gemini calls on the straight path (scope, grade, generate). A Follow-up adds one, the Fallback adds one and a regeneration adds one. See [pipeline.md](pipeline.md).

### 4.3 Reading the law

`/law` pages call `GET /acts`, `/acts/{act}` and `/provision/{act}/{number}` from the Next.js server and cache the results for hours. These routes need no sign-in, call no language model and are not rate limited.

### 4.4 Building the Corpus (offline)

```mermaid
flowchart LR
    S["Pinned sources<br/>17 PDFs and a JSON dataset"] --> P["Parse into Provisions,<br/>apply patches"]
    P --> M["Link repealed Provisions<br/>to replacements"]
    M --> N["Add notes"]
    N --> R{"Check the result:<br/>any warnings?"}
    R -->|yes| KEEP["Embed nothing,<br/>keep the old Corpus"]
    R -->|no| E["Split and embed<br/>with Voyage"]
    E --> ST["Staging Chroma store"]
    ST --> LIVE["Replace the Corpus"]
    LIVE --> IMG["Bake into the<br/>Docker image"]
```

`python -m legallens.build_corpus` refuses a source whose hash differs and never replaces a good store with a suspicious build. See [INGESTION.md](INGESTION.md).

## 5. Data

### 5.1 Corpus (Chroma)

The logical unit is one Provision ([ADR 0002](../adr/0002-one-chunk-per-provision.md)). For search, a long one is stored as pieces of about 800 characters, each with its own vector. Search ranks a Provision by its best piece and always returns it whole.

Each entry carries its Act, chapter, number, Status and links to the replaced or Superseding provision. Vectors are Voyage `voyage-4-large`, 1,024 dimensions, compared by cosine distance. Changing the model means rebuilding the Corpus.

### 5.2 Database (Postgres)

```mermaid
erDiagram
    users ||--o{ law_conversations : owns
    law_conversations ||--o{ law_messages : contains
    users {
        text id "Clerk user id"
        timestamptz created_at
    }
    law_conversations {
        uuid id
        text user_id
        text title "first Query, shortened"
        timestamptz updated_at
    }
    law_messages {
        bigint id
        uuid conversation_id
        text role
        jsonb payload "a Query or an answer"
    }
```

Deletes cascade, so removing a user removes everything of theirs. The `users` row is created on the user's first signed-in request to the backend and holds no name or email. Clerk's `user.deleted` webhook deletes it. See [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).

## 6. Cross-cutting concerns

| Concern | Design |
|---|---|
| **Authentication** | Clerk session token, checked offline against Clerk's public keys (signature, expiry, issuer, authorised party) |
| **Authorisation** | Every conversation query filters on the token's user id. Someone else's id looks like a 404. No row-level security in Postgres |
| **Cost and abuse** | Per user: 5 Queries a minute and 50 a day. Queries are capped at 2,000 characters. Repeats are served from the cache (500 entries, 24 hours) |
| **Prompt injection** | Web snippets and earlier turns are fenced as untrusted data and escaped. Named sources are checked against what was shown |
| **Privacy** | The request log holds the Query's length and language, never its text. Query text does go to Gemini and Voyage, and to Tavily when the Fallback runs. See [DATA_FLOW.md](DATA_FLOW.md) |
| **Language** | Mostly Devanagari letters means Hindi. The answer and Stage labels follow. Provision text stays English |
| **Observability** | One JSON log line per Query: time per Stage, Verdict, rewrites, outcome. `/health` for liveness, `/ready` for the Corpus |

## 7. Failure behaviour

| What fails | What the user gets |
|---|---|
| Gemini call | Up to 3 tries, then 3 on a backup model if `GEMINI_FALLBACK_MODEL` is set. After that an error (503 or an `error` event). The next three rows are exceptions |
| Follow-up rewrite | The Query is searched as asked |
| Web search rewrite, or Tavily | Ambiguous Verdict: answered from the Provisions. Incorrect: "cannot answer" |
| Regeneration, when the first answer only named an unshown source | The first answer, without that source |
| Voyage | Up to 6 attempts with waits between them, so a Query can hang for over two minutes before it fails. Reading the law still works |
| Postgres down or not configured | `/ask/stream` and conversations answer 503. `/ask` and `/law` work |
| Clerk's keys unreachable | Signed-in routes answer 401 once the cached keys expire |
| Empty Corpus in deployment | `REQUIRE_CORPUS=1` makes this an error, instead of serving the 3-Provision sample used in development |

## 8. Deployment

| Part | Where | How it is released |
|---|---|---|
| Web app | Vercel | A push to GitHub |
| Backend and Corpus | Railway | Build the image locally, push to `ghcr.io`, set the new tag (`scripts/deploy_image.py`) |
| Schema | Neon | `python -m legallens.migrate`, run by hand before a release that needs it |

Secrets live in the hosts' settings, never in the image. `scripts/deploy-wizard.sh` walks through the whole process, and the [README](../../README.md#deploy) lists the settings.

## 9. Constraints and scaling

**The backend is designed to run as one instance.**

| To do this | What has to change |
|---|---|
| Run more than one replica | Rate limit counts and the answer cache are per process. Both need a shared store. The `Database` also remembers in memory which users it has created |
| Update the law | The Corpus is inside the image, so build it again and ship a new image |
| Change the embedding model | Rebuild the whole Corpus |
| Keep the cache and rate limit counts through restarts or sleep | Move them to a shared store, as above |

Answering holds a thread for its whole length, so throughput also depends on how long the model calls take. On Railway's Free plan the backend sleeps when idle, and the first request afterwards is slow or may fail.

**What the checks do not prove.** The Citation check shows that a cited Provision exists and that the model was given it, not that it supports the claim. Provision numbers that appear only in the answer's prose are not checked. Web sources are less reliable than Provisions. For measured quality, see [evaluation.md](evaluation.md).

## 10. Decisions

| Decision | Record |
|---|---|
| Corrective RAG with a general web Fallback | [ADR 0001](../adr/0001-corrective-rag-with-general-web-fallback.md) |
| One Chunk per Provision (since split into pieces for search) | [ADR 0002](../adr/0002-one-chunk-per-provision.md) |
| Gemini for all language model calls (its local embeddings part is replaced by 0007) | [ADR 0003](../adr/0003-gemini-only-with-local-multilingual-embeddings.md) |
| A model-scored Verdict, and Tavily | [ADR 0004](../adr/0004-llm-scored-verdict-and-tavily-fallback.md) |
| Voyage embeds the Corpus | [ADR 0007](../adr/0007-voyage-for-the-corpus-and-gemini-for-contract-clauses.md) |
| Backend packages by feature | [ADR 0008](../adr/0008-backend-packages-by-feature-with-one-way-layering.md) |
| Contracts removed | [ADR 0009](../adr/0009-contracts-removed-ask-only.md) |

ADRs 0005 and 0006 were about Contracts and no longer apply.
