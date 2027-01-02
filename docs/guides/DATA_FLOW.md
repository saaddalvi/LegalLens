# LegalLens: data and data flow

What data LegalLens uses, where it comes from, where it lives, and how it moves: from the source documents to an answer on screen. Terms such as **Provision**, **Chunk**, **Corpus**, **Citation**, **Verdict**, **Stage**, **Point**, **Marker** and **Trust label** are defined in `GLOSSARY.md`.

There are two flows:

1. **Build time (offline):** official legal texts become a searchable Corpus.
2. **A Query on `/ask`:** answered from that Corpus, and sometimes from the web. The web app's Queries and their answers are saved to the user's Law conversations in Postgres; `POST /ask`, the non-streaming route, saves nothing.

Sections 1, 6 and 7 cover both. Section 2 is the build, section 3 is `/ask`, section 4 is what the database stores, and section 5 is logging. Deeper detail lives in [INGESTION.md](INGESTION.md), [pipeline.md](pipeline.md), [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md), [API_ROUTES.md](API_ROUTES.md) and [FRONTEND.md](FRONTEND.md).

```mermaid
flowchart LR
    subgraph Build["Build time: python -m legallens.build_corpus"]
        SRC[Source texts<br/>PDFs + JSON dataset] --> PARSE[Parse into<br/>Provisions]
        PARSE --> MAP[Link repealed to<br/>superseding Provisions]
        MAP --> EMB[Split and embed<br/>with Voyage]
        EMB --> DB[(Chroma store<br/>the Corpus)]
    end
    subgraph Run["Request time: signed-in user"]
        Q[Query on /ask] --> PIPE[Corrective RAG pipeline]
        PIPE --> ANS[Answer + Trust label<br/>+ verified Citations]
        ANS --> PG[(Postgres<br/>Law conversations)]
        PG -->|earlier turns| PIPE
    end
    DB --> PIPE
    PIPE <--> GEM[Gemini API]
    PIPE <--> TAV[Tavily web search]
```

---

## 1. Data used

### 1.1 The Corpus: 3,895 Provisions across 24 Acts

| Act | Status | Provisions | Source |
|---|---|---|---|
| Constitution of India | in force (34 omitted or repealed Articles are `repealed`) | 502 | Open dataset `civictech-India/constitution-of-india`, pinned to a commit and a SHA-256 hash, then corrected by `sources/constitution_patches.json` |
| Bharatiya Nyaya Sanhita (BNS) | in force | 358 | Gazette of India Extraordinary 250883 |
| Bharatiya Nagarik Suraksha Sanhita (BNSS) | in force | 531 | Gazette of India Extraordinary 250884 |
| Bharatiya Sakshya Adhiniyam (BSA) | in force | 170 | Gazette of India Extraordinary 250882 |
| Indian Penal Code (IPC) | **repealed** | 575 | Indian Kanoon print (unofficial), plus fixes from `sources/ipc_patches.json` |
| Code of Criminal Procedure (CrPC) | **repealed** | 535 | India Code consolidated text |
| Indian Evidence Act (IEA) | **repealed** | 185 | India Code consolidated text |
| Indian Contract Act, 1872 | in force | 192 | Legislative Department print via Drishti Judiciary (third-party mirror) |
| Consumer Protection Act, 2019 | in force | 107 | Gazette print via PRS India |
| Code on Wages, 2019 | in force | 69 | egazette.gov.in |
| Industrial Relations Code, 2020 | in force | 104 | Gazette print via PRS India |
| Code on Social Security, 2020 | in force | 164 | Gazette print via PRS India |
| Occupational Safety, Health and Working Conditions Code, 2020 | in force | 143 | Gazette print via PRS India |
| Transfer of Property Act, 1882 (Chapter V, leases, only) | in force | 14 | International Insolvency Institute print (unofficial) |
| Hindu Marriage Act, 1955 | in force | 35 | India Code's own print |
| Special Marriage Act, 1954 | in force | 57 | India Code's own print |
| Protection of Women from Domestic Violence Act, 2005 | in force | 37 | India Code's own print |
| Dowry Prohibition Act, 1961 | in force | 13 | India Code's own print |
| Maintenance and Welfare of Parents and Senior Citizens Act, 2007 | in force | 32 | India Code's own print |
| Muslim Personal Law (Shariat) Application Act, 1937 | in force | 5 | India Code's own print |
| Dissolution of Muslim Marriages Act, 1939 | in force | 5 | India Code's own print |
| Muslim Women (Protection of Rights on Divorce) Act, 1986 | in force | 7 | India Code's own print |
| Muslim Women (Protection of Rights on Marriage) Act, 2019 | in force | 8 | India Code's own print |
| Model Tenancy Act, 2021 | **model** (a template, not law by itself) | 47 | LiveLaw copy of the Ministry of Housing text (unofficial) |

Where the files live:

- The Constitution JSON is downloaded automatically and cached in `backend/data/raw/`.
- The PDFs cannot be fetched automatically (India Code returns 504s and the Gazette needs a manual download). They sit in `backend/data/raw/criminal/` and `backend/data/raw/everyday/`, which are gitignored. Each is pinned by SHA-256 in `law/ingestion/sources.py`, and the build fails if a file is missing or its hash differs.
- The commented source registries are `backend/sources/criminal_codes.json` and `everyday_acts.json`. They record what each text was checked against.

### 1.2 Supporting data

| Data | Where | Used for |
|---|---|---|
| Corresponding-section tables (BNS to IPC, BNSS to CrPC, BSA to IEA) | NCRB "Sankalan" PDFs, `backend/data/raw/criminal/` | Linking each repealed Provision to the in-force one that replaced it (`superseded_by` / `supersedes`) |
| Patches | `sources/constitution_patches.json`, `sources/ipc_patches.json`, `sources/act_patches.json` | Corrections to source text |
| Notes | `sources/provision_notes.json` | LegalLens's own words on a Provision: what is not in force or has no effect yet, what a later Act, rule or order changes, or what a court has struck down or settled |
| Sample Corpus | `backend/fixtures/sample_provisions.json` | A 3-Provision stand-in so the app starts with no built Corpus. It is written into the empty store; `REQUIRE_CORPUS=1` forbids it |
| Golden set | `backend/evaluation/golden_set.json` | 58 test Queries for the `/ask` evaluation |
| Evaluation report | `backend/evaluation/report.md` | The saved results of the evaluation (section 3) |
| Embedding models | None run locally. `voyage-4-large` (Voyage), asked for 1,024 dimensions | Turning Provisions and Queries into vectors over HTTP ([ADR 0007](../adr/0007-voyage-for-the-corpus-and-gemini-for-contract-clauses.md)) |

### 1.3 User data: where it lives and for how long

| Data | Where | Lifetime |
|---|---|---|
| Clerk user id | `users` table (written on the first signed-in request when a database is configured, `/ask` included) and process memory | Until Clerk's `user.deleted` webhook |
| An `/ask` **Query** (up to 2,000 characters) | Backend memory while the request runs, as the answer cache's key, and in `law_messages` (through `/ask/stream`). A link that carries one has it in the page address (`/ask?q=...` or `/ask?packed=...`) until it is answered | See the rows below |
| An `/ask` answer | In-memory answer cache (500 entries, 24 hours by default), shared by all users and keyed on the Query with case and spacing ignored. An answer labelled `none` is never cached; a refusal is | Cleared on restart |
| Law conversations | `law_conversations` (title: the first Query, shortened) and `law_messages` (each Query and its whole answer, with Citation text and web snippets) | Until the user deletes the conversation, or is deleted |
| Per-minute and per-day rate-limit windows | In memory, per signed-in user | Cleared on restart |
| Theme choice | `localStorage` key `theme` | Until cleared |
| Sign-in session | Managed by Clerk's frontend library | Clerk's settings (outside this repository) |

`RateLimiter` (`rate_limit.py`) allows 5 Queries per minute and 50 per 24 hours per user, counted together for `/ask` and `/ask/stream`.

### 1.4 External services and secrets

| Service | Receives | Setting |
|---|---|---|
| Google Gemini (default `gemini-3.5-flash-lite`, optional `GEMINI_FALLBACK_MODEL`) | The Query, a Follow-up's earlier turns, retrieved Provision text, web snippets (section 6.1) | `GOOGLE_API_KEY` |
| Tavily (web search) | An LLM-rewritten search query made from the user's Queries, only on the Fallback path | `WEB_SEARCH_API_KEY` (unset means no Fallback sources) |
| Clerk (sign-in) | The user's sign-in details, directly from the browser. The backend reads the user id from the token, fetches Clerk's signing keys, and receives its webhook | `CLERK_ISSUER`, `CLERK_AUTHORIZED_PARTIES`, `CLERK_WEBHOOK_SECRET` (secret); frontend: `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY` (secret) |
| Voyage AI | Provision pieces when the Corpus is built; every Query that searches the Corpus. Voyage's terms allow training on it unless the organisation opts out, which needs a payment method and has not been done | `VOYAGE_API_KEY` (secret) |
| Postgres (Neon) | Everything in section 4 | `DATABASE_URL` (secret). Unset means `/ask/stream` and `/ask/conversations` answer 503; `POST /ask` still works |
| Railway, GitHub's registry | Nothing from the app's code. Railway may host the backend; `ghcr.io` holds its image (code and Corpus, no secrets) | none |

The deployment scripts target Railway (running a Docker image) for the backend and Vercel for the frontend (`backend/scripts/deploy_image.py`, `scripts/deploy-wizard.sh`). A host sees whatever passes through it. What each outside service retains is set by its own terms, not by this code.

Vector search over the Corpus, reference checking, caching and rate limiting run in the backend process.

---

## 2. Build-time flow: source documents to Corpus

Run with `cd backend && python -m legallens.build_corpus` (`backend/src/legallens/law/build_corpus.py`). Full detail: [INGESTION.md](INGESTION.md).

1. **Fetch and verify.** The Constitution dataset is downloaded (hash-checked). The criminal-law and everyday-law PDFs are read from `data/raw/` and each is hash-checked.
2. **Extract text.** `law/ingestion/pdf_text.py` turns each PDF into section records of the form `{section, chapter, text}`. There is one adapter per source layout: Gazette prints (BNS, BNSS, BSA, the Consumer Protection Act and the four Labour Codes), the Indian Contract Act, CrPC and IEA from India Code, the IPC from Indian Kanoon, the Transfer of Property Act's lease chapter, and the Model Tenancy Act. The adapters strip page furniture, side-headings, footnotes and amendment marks.
3. **Patch.** `law/ingestion/record_patches.py` (statutes: `ipc_patches.json` and `act_patches.json`) and the Constitution patch file apply recorded corrections. A patch that no longer matches is an error, not a silent skip.
4. **Parse into Provisions.** `law/ingestion/constitution.py`, `criminal_codes.py` and `everyday_acts.py` turn records into `Provision` objects (Act, chapter, number, Status, text). **One Section or Article is one Provision** (ADR 0002). Duplicate numbers are an error. The Constitution's Preamble is not ingested.
5. **Assign Status.** The old codes are `repealed`, as are Constitution Articles whose text says they are omitted or repealed. The new codes and the other Acts are `in_force`, and the Model Tenancy Act is `model`.
6. **Link old to new.** The NCRB tables are parsed (`law/ingestion/mapping_tables.py`). Each repealed Provision gets `superseded_by` (for example IPC 302 to BNS 103) and each in-force one gets `supersedes`. A mapping that names a Provision that does not exist is an error. A note then goes on a Provision where LegalLens found that part of it is not in force or has no effect yet, that a later Act, rule or order changes its effect, or that a court has struck part of it down or settled how it is read (`sources/provision_notes.json`). It is kept apart from the text.
7. **Report and gate.** `law/ingestion/report.py` checks each Act's Provision count (an exact number, or a range of 480 to 520 for the Constitution), missing Acts, duplicates, empty text, State amendments, footnote marks, unpaired square brackets and sub-sections out of order. Any warning stops the build before anything is embedded, and the existing store is left untouched.
8. **Split long Provisions.** A Provision over 800 characters is split at line ends into pieces, because the embedding model reads only about 512 tokens (ADR 0002 amendment).
9. **Embed.** Each piece is embedded by Voyage (`voyage-4-large`, input type `document`), in requests of at most 12,000 characters. Queries later use input type `query`.
10. **Store.** Pieces go into a Chroma collection (`provisions`, cosine distance). The first piece of each Provision carries the whole verbatim text, so a Provision can be fetched whole by `(Act, number)`. The build writes to a `.building` directory, which replaces the live store at `CHROMA_PATH` (default `backend/data/chroma`) once it is complete.

The built store is gitignored. To deploy, `scripts/deploy_image.py` builds the backend image, into which the Dockerfile copies it.

---

## 3. A Query on `/ask`

Entry point: `POST /ask/stream` (Server-Sent Events) or `POST /ask` (plain JSON). The browser calls the FastAPI backend **directly** (`NEXT_PUBLIC_API_URL`) with the user's Clerk session token. Both routes call one `Answerer` (`backend/src/legallens/ask/answering.py`), which owns the answer cache, the Stage labels, cancellation and the request log line, and runs the corrective loop in `backend/src/legallens/ask/pipeline.py`. Retrieval and the Verdict thresholds are in `backend/src/legallens/ask/retrieval.py`. It returns an `Answered`: the `AskResponse` plus the **Decisions** the loop made. Stage by Stage detail: [pipeline.md](pipeline.md).

```mermaid
flowchart TD
    A[Query + session token] --> AU{Token valid?}
    AU -->|no| U[HTTP 401]
    AU -->|yes| B{Rate limit<br/>5/min, 50/day per user}
    B -->|over| X[HTTP 429]
    B -->|ok| C{Answer cache hit?}
    C -->|yes| Z[Return cached answer]
    C -->|no| D[Detect language<br/>Devanagari majority = Hindi]
    D --> E{Scope check<br/>Gemini}
    E -->|not Indian law /<br/>personal advice| R[Refusal + suggested<br/>reformulation, label none]
    E -->|in scope, first Query| F[Retrieve]
    E -->|in scope, Follow-up| FU[Rewrite into a<br/>standalone Query<br/>Gemini]
    FU --> F
    F --> G{Grade<br/>Gemini, score 0 to 1}
    G -->|"≥ 0.7 correct"| H1[Generate from<br/>Provisions]
    G -->|"between: ambiguous"| W[Rewrite Query, web Fallback]
    G -->|"≤ 0.3 incorrect"| W
    W -->|ambiguous + sources| H2[Generate from<br/>Provisions + web]
    W -->|ambiguous, no sources| H1
    W -->|incorrect + sources| H3[Generate from<br/>web only]
    W -->|incorrect, no sources| N[Cannot answer, label none]
    H1 --> V
    H2 --> V
    H3 --> V
    V{Check the sources<br/>each Point names}
    V -->|all were shown| OUT[Answer + Points<br/>+ Citations + Trust label]
    V -->|not shown, or<br/>not in the Corpus| RG[Regenerate once]
    RG --> V2{Check again}
    V2 -->|a usable answer,<br/>either attempt| OUT
    V2 -->|not in the Corpus,<br/>both times| N2[Blocked: cannot answer reliably]
```

### Step by step

| # | Stage (id) | What happens | Data in, data out |
|---|---|---|---|
| 0 | Sign-in, rate limit, cache | A missing or invalid token gets HTTP 401, and an over-limit user HTTP 429, before any work. The Query is normalised (case and spacing ignored) and looked up in the in-memory cache. A hit returns the stored answer with no Gemini calls and no Stages. A **Follow-up** (a Query in a conversation with earlier turns) skips the cache. | Token and Query to cached answer or continue |
| 1 | Language | Hindi if most letters are Devanagari, otherwise English. The answer is written in that language. | Query to `en` / `hi` |
| 2 | `scope_check` | Gemini classifies the Query as `in_scope`, `not_indian_law` or `personal_advice`. Out-of-scope queries stop here with a polite reason and a suggested reformulation. A Follow-up is read with the conversation's last 10 turns. | Query (+ history) to `ScopeDecision` |
| 2a | `follow_up` (Follow-ups only) | Gemini rewrites the Query into a standalone Query in English (whatever its language), which Stages 3 to 5 use. Generation still gets the user's own words, with the history. A failed rewrite falls back to the Query as asked. | Query + history to standalone Query |
| 3 | `retrieval` | Three things combine: (a) Provisions the Query names outright ("IPC 302", "BNS 103") are fetched directly; (b) the Query is embedded and the 15 nearest Provisions are found, each ranked by its best piece; (c) any repealed Provision found brings its superseding Provision along, and matches that have a superseding Provision rank behind those that do not. | Query to whole Provisions (Chunks) |
| 4 | `grading` | Gemini scores 0.0 to 1.0 how well those Provisions answer the Query. The score becomes a **Verdict**: ≥ 0.7 correct, ≤ 0.3 incorrect, otherwise ambiguous (ADR 0004). | Query + Provisions to score and Verdict |
| 5 | `fallback` (if not correct) | Gemini rewrites the Query as an English search query. Tavily searches official domains first (`gov.in`, `nic.in`, `prsindia.org`, `indiankanoon.org`), and the open web only if those return nothing. Up to 5 results, snippets cut to 1,000 characters. Any failure yields no sources. | Rewritten query to title, URL and snippet per source |
| 6 | `generation` | Gemini writes the answer in the Query's language, told to use only the supplied Provisions and web sources. Web snippets are fenced as untrusted data with angle brackets escaped. Repealed and `model` Provisions are marked. The answer comes back as **Points**, each naming the listed sources that state it. | Provisions + sources + Query to Points, each with (Act, number) pairs and web source ids |
| 7 | `citation_check` | Each source a Point names must be one the model was shown. Provisions that were become **Citations** carrying the **verbatim English text from the Corpus**, not Gemini's version. If a Provision is not in the Corpus (a **Hallucinated citation**), the `citation_recheck` Stage regenerates once, and a second failure blocks the answer. A Provision or web source that was not shown also causes one rewrite, but is then only dropped as a source. If that rewrite fails, has no Points, or has no source where the first answer still has one, the first answer is kept without it. | Points to checked Points and Citations |
| 8 | Finish | For each cited repealed Provision, its superseding Provision is added to the Citations. The response is cached (except an answer labelled `none`; refusals are cached), and one log line is written. | Final `AskResponse` |

Answers built from web sources alone are checked too: each web source a Point names must be one of those found. No Provision was shown, so any the model names is dropped, the `citation_check` Stage is not named, and the answer carries no Citations and lists the web sources instead.

### The Trust label on `/ask`

| Label | Meaning | How it arises |
|---|---|---|
| `corpus` | Supported by statute text only | At least one Citation, no web sources |
| `corpus_and_fallback` | Statute text plus web sources | At least one Citation, Verdict ambiguous, web sources found |
| `fallback` | Web sources only, no Citations | Web sources found and nothing cited |
| `none` | No source supports it | A refusal of an Out-of-scope query, a "cannot answer" (no web sources, or a reference that could not be verified), or an answer with no Citation and no web sources |

The Corpus counts only when the answer has a Citation; web sources count whenever they were given to the model.

### What reaches the browser

An `AskResponse` JSON object, streamed as Server-Sent Events: `stage` events as each Stage starts (with a label in the Query's language), then one `answer` event (or an `error` event naming the Stage that failed). It contains:

- `response_type` (`answer` or `refusal`), `refusal_reason`, `suggested_reformulation`
- `answer` and `answer_language`
- `trust_label`
- `citations`: Act, chapter, number, Status, verbatim text, `superseded_by`, `supersedes`, `note`
- `fallback_sources`: title, URL, snippet
- `points`: each Point's text and the sources the model names for it (Provisions by Act and number, web URLs). Empty for a refusal, a "cannot answer" and an answer saved before Points were recorded

The frontend renders the answer, ends each Point with a **Marker** for each of its sources, links Provision mentions to the Citations, and shows the Trust label. `/ask/stream` has saved the Query and answer to a Law conversation before sending them, and the browser reads them back from `GET /ask/conversations/{cid}`. The `/law` pages are different: the Next.js server reads `GET /acts`, `/acts/{act}` and `/provision/{act}/{number}` and caches the results. Those routes read the Corpus with no sign-in, Gemini calls or rate limit. See [FRONTEND.md](FRONTEND.md).

### Plain-RAG baseline and the evaluation

With `crag=False` the pipeline skips grading and the Fallback: scope check, retrieval, generation, Citation check. `python -m legallens.evaluate` runs the golden set through two `Answerer`s (one per mode, no answer cache, no HTTP in between) against the real Corpus, Gemini and Tavily. A Gemini judge scores each answer against its reference points (a case that expects a refusal is scored on whether it was refused). The golden set has 41 Queries: 15 English, 6 repealed-code, 6 out-of-scope, 5 Hindi, 5 poor-retrieval and 4 remedies. The `/ask` tables saved in `report.md` cover 36 cases, from before the set grew.

---

## 4. What is stored (Postgres)

| Table | Holds |
|---|---|
| `users` | The Clerk user id and creation time |
| `law_conversations` | One row per **Law conversation**: its user, `title` (the first Query, shortened to 60 characters), `created_at`, `updated_at` (set on every later turn) |
| `law_messages` | The Queries and answers: `conversation_id`, `role`, `payload`. A Query and its answer share a `turn` id. A saved answer includes its copies of Citation text and web snippets |

- `/ask/stream` saves a Query and its answer in one transaction, creating the conversation if it is new, before the answer is sent. A refusal or a "cannot answer" counts as an answer and is saved. A failure, or a client that leaves before the save, saves nothing.
- Foreign keys cascade. Deleting a conversation removes its messages, and Clerk's `user.deleted` webhook removes the user and everything of theirs. Reads and writes are limited to the signed-in user's own conversations, and someone else's id gets a 404. Schema, migrations and isolation: [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).
- LegalLens once stored uploaded Contracts here too. Migration `0007` drops those tables ([ADR 0009](../adr/0009-contracts-removed-ask-only.md)).

---

## 5. The request log

`request_log.py` writes one JSON line to stderr for each Query that reaches the answering code. Requests rejected earlier (401, 429, 404, 422) write none.

| Field | Content |
|---|---|
| `event`, `endpoint` | `request`; `ask` or `ask_stream` (the evaluation uses `evaluation`) |
| `outcome` | `answer`, `error` or `client_gone` |
| `language`, `query_chars` | The Query's language and **length**, never its text |
| `cache_hit`, `total_ms`, `stages_ms` | Timings per Stage: how long the answer waited in each |
| `grader_score`, `verdict`, `fallback_sources`, `citation_recheck`, `unshown_recheck`, `citation_blocked` | Decisions, when reached; the last three only when true. `unshown_recheck` is a rewrite for a Provision or web source that was not shown, counted apart from `citation_recheck` (a Hallucinated citation) |
| `response_type`, `trust_label` | For an answered Query |
| `error_stage` | The Stage running when it failed |

The line holds no user id or conversation id. Other log messages sit beside it:

- **`/ask`**, its web Fallback included, logs a failure as the types of its errors, any HTTP status, and the file and line (`error_summary` in `core/errors.py`). It leaves out the messages and the traceback, because an error can quote the Query or the model's reply. Only an embedding error keeps its message, which never quotes the texts sent.
- A refused sign-in token logs the reason, not the token. The web server's own access log records request paths, which include conversation ids.

---

## 6. Where data is trusted, checked or protected

### 6.1 What leaves the backend for Gemini and Tavily

| Call | Sent |
|---|---|
| `/ask` scope check | The Query, and for a Follow-up up to 10 earlier turns |
| `/ask` Follow-up rewrite | The Query and up to 10 earlier turns |
| `/ask` web search rewrite | The Query, or a Follow-up's standalone rewrite, which is what Tavily's query is made from |
| `/ask` grading, generation | Provisions and the Query (for a Follow-up, grading gets the standalone rewrite). Generation also gets web snippets and a Follow-up's earlier turns |

Personal details a user types into a Query can reach Gemini, Voyage and, through the web search rewrite, Tavily.

### 6.2 Checks at each boundary

| Point | Protection |
|---|---|
| Source files | SHA-256 pinned; build fails on mismatch or missing file |
| Parsed text | Per-Act Provision counts, duplicate checks, cross-checks against other copies (`backend/scripts/verify_*.py`), recorded patches |
| Old-to-new links | A mapping to a non-existent Provision fails the build |
| Bad build | Never replaces a good store |
| Who is asking | Clerk token verified (signature, issuer, expiry, authorised party) on `/ask` routes; the webhook by its Svix signature. CORS limits browser origins (`CORS_ORIGINS`) |
| Query in | Length-capped at 2,000 characters, scope-checked, rate-limited |
| Web content in | Fenced as untrusted data and HTML-escaped before it reaches Gemini |
| History in | A Follow-up's earlier turns are fenced as untrusted data and escaped |
| Gemini output out | In an answer, each source a Point names is checked to be one the model was shown. Citation text always comes from the Corpus, never from the model's answer |

---

## 7. Known limits worth knowing

**Sources**

- The IPC, Transfer of Property Act and Model Tenancy Act texts are unofficial prints. The IPC, CrPC and IEA are not checked against a second official copy that is current (see `sources/criminal_codes.json`). `sources/currency.json` says what date each Act in force is current to.
- The Gazette-print Acts are as enacted, so they carry no later amendments except those recorded in `backend/sources/act_patches.json`.
- Only Chapter V (leases) of the Transfer of Property Act is included.
- The Model Tenancy Act is a template; the prompts tell the model to say so when citing it.

**What the checks do not prove**

- The Citation check proves a cited Provision exists in the Corpus and, in an answer, that the model was shown it. It does not prove that it supports the claim, and nor does a Marker. Provision numbers mentioned only in the answer's prose are not checked.
- Web Fallback answers rest on less reliable sources. This is why the Trust label is always shown.

**State and retention**

- The answer cache and rate limiter are per process and in memory, so a restart clears them.
- The answer cache is shared between users: the same Query returns the same cached answer to anyone.
- Law conversations are stored unencrypted by the application and kept until deleted. Database backups and history are outside this code.
