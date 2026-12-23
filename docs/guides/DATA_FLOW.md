# LegalLens: data and data flow

What data LegalLens uses, where it comes from, where it lives, and how it moves: from the source documents to an answer on screen, and from an uploaded Contract to its Contract brief and Contract conversations. Terms such as **Provision**, **Chunk**, **Corpus**, **Contract**, **Clause**, **Citation**, **Clause reference**, **Verdict**, **Stage**, **Point**, **Marker** and **Trust label** are defined in `GLOSSARY.md`.

There are three flows:

1. **Build time (offline):** official legal texts become a searchable Corpus.
2. **A Query on `/ask`:** answered from that Corpus, and sometimes from the web. The web app's Queries and their answers are saved to the user's Law conversations in Postgres; `POST /ask`, the non-streaming route, saves nothing.
3. **Contracts:** a user uploads a Contract and gets a Contract brief, then asks Queries about it in Contract conversations. All of this is stored in Postgres until the user deletes it.

Sections 1 and 7 to 8 cover all three. Section 2 is the build, section 3 is `/ask`, sections 4 and 5 are Contracts, and section 6 is logging. Deeper detail lives in [INGESTION.md](INGESTION.md), [pipeline.md](pipeline.md), [CONTRACTS.md](CONTRACTS.md), [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md), [API_ROUTES.md](API_ROUTES.md) and [FRONTEND.md](FRONTEND.md).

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
        UP[Contract upload] --> INTAKE[Read, check, split,<br/>embed, write brief]
        INTAKE --> PG[(Postgres + pgvector<br/>Contracts, Clauses,<br/>conversations)]
        CQ[Query about a Contract] --> CA[Contract answerer]
        PG <--> CA
        CA --> CANS[Answer + Clause references<br/>+ Citations, saved]
    end
    DB --> PIPE
    DB --> INTAKE
    DB --> CA
    PIPE <--> GEM[Gemini API]
    INTAKE <--> GEM
    CA <--> GEM
    PIPE <--> TAV[Tavily web search]
    CA <--> TAV
```

---

## 1. Data used

### 1.1 The Corpus: 3,693 Provisions across 15 Acts

| Act | Status | Provisions | Source |
|---|---|---|---|
| Constitution of India | in force (34 omitted or repealed Articles are `repealed`) | 499 | Open dataset `civictech-India/constitution-of-india`, pinned to a commit and a SHA-256 hash, then corrected by `sources/constitution_patches.json` |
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
| Model Tenancy Act, 2021 | **model** (a template, not law by itself) | 47 | LiveLaw copy of the Ministry of Housing text (unofficial) |

Where the files live:

- The Constitution JSON is downloaded automatically and cached in `backend/data/raw/`.
- The PDFs cannot be fetched automatically (India Code returns 504s and the Gazette needs a manual download). They sit in `backend/data/raw/criminal/` and `backend/data/raw/everyday/`, which are gitignored. Each is pinned by SHA-256 in `law/ingestion/sources.py`, and the build fails if a file is missing or its hash differs.
- The commented source registries are `backend/sources/criminal_codes.json` and `everyday_acts.json`. They record what each text was checked against.

### 1.2 Supporting data

| Data | Where | Used for |
|---|---|---|
| Corresponding-section tables (BNS to IPC, BNSS to CrPC, BSA to IEA) | NCRB "Sankalan" PDFs, `backend/data/raw/criminal/` | Linking each repealed Provision to the in-force one that replaced it (`superseded_by` / `supersedes`) |
| Patches | `sources/constitution_patches.json`, `sources/ipc_patches.json` | Corrections to source text |
| Sample Corpus | `backend/fixtures/sample_provisions.json` | A 3-Provision stand-in so the app starts with no built Corpus. It is written into the empty store; `REQUIRE_CORPUS=1` forbids it |
| Golden set | `backend/evaluation/golden_set.json` | 41 test Queries for the `/ask` evaluation |
| Sample Contracts | `backend/fixtures/contracts/` (a rent agreement, a job offer, an NDA, and `cases.json`) | The Contract evaluation. Written for testing, with no real personal data |
| Evaluation report | `backend/evaluation/report.md` | The saved results of both evaluations (section 3 and section 5) |
| Embedding models | None run locally. `voyage-4-large` (Voyage) for the Corpus and `gemini-embedding-2` (Gemini) for Contract Clauses, both asked for 1,024 dimensions | Turning Provisions, Clauses and Queries into vectors over HTTP ([ADR 0007](../adr/0007-voyage-for-the-corpus-and-gemini-for-contract-clauses.md)) |

### 1.3 User data: where it lives and for how long

| Data | Where | Lifetime |
|---|---|---|
| Clerk user id | `users` table (written on the first signed-in request when a database is configured, `/ask` included) and process memory | Until Clerk's `user.deleted` webhook |
| An `/ask` **Query** (up to 2,000 characters) | Backend memory while the request runs, as the answer cache's key, and in `law_messages` (through `/ask/stream`). A link that carries one has it in the page address (`/ask?q=...`) until it is answered | See the rows below |
| An `/ask` answer | In-memory answer cache (500 entries, 24 hours by default), shared by all users and keyed on the Query with case and spacing ignored. An answer labelled `none` is never cached; a refusal is | Cleared on restart |
| Law conversations | `law_conversations` (title: the first Query, shortened) and `law_messages` (each Query and its whole answer, with Citation text and web snippets) | Until the user deletes the conversation, or is deleted |
| Uploaded Contract file | Backend memory only (`MultiPartParser.spool_max_size` is raised so it is never spooled to disk) | The upload request |
| Contract text, Clauses, vectors, Contract brief, Contract conversations | Postgres (section 4.2). The browser holds what it shows in page memory, not in web storage | Until the user deletes it. There is no expiry |
| Per-minute and per-day rate-limit windows | In memory, per signed-in user | Cleared on restart |
| Daily cap counters | `usage` table, per user and UTC day | Kept until the user is deleted |
| Theme choice | `localStorage` key `theme` | Until cleared |
| Sign-in session | Managed by Clerk's frontend library | Clerk's settings (outside this repository) |

Two separate limits apply (`rate_limit.py`):

- `RateLimiter`: 5 per minute and 50 per 24 hours per user, one shared window across `/ask`, `/ask/stream` and Contract Queries.
- `DailyCaps`: 5 new Contracts and 50 Contract Queries per user per UTC day. A refused or failed upload is given back. A Contract Query stays counted even if answering fails.

### 1.4 External services and secrets

| Service | Receives | Setting |
|---|---|---|
| Google Gemini (default `gemini-3.5-flash-lite`, optional `GEMINI_FALLBACK_MODEL`) | `/ask`: the Query, retrieved Provision text, web snippets. Contracts: the uploaded PDF, Contract text, Clauses, Queries and earlier turns (section 7.1) | `GOOGLE_API_KEY` |
| Tavily (web search) | An LLM-rewritten search query made from the user's Queries, only on the Fallback path | `WEB_SEARCH_API_KEY` (unset means no Fallback sources) |
| Clerk (sign-in) | The user's sign-in details, directly from the browser. The backend reads the user id from the token, fetches Clerk's signing keys, and receives its webhook | `CLERK_ISSUER`, `CLERK_AUTHORIZED_PARTIES`, `CLERK_WEBHOOK_SECRET` (secret); frontend: `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY` (secret) |
| Voyage AI | Provision pieces when the Corpus is built; every Query that searches the Corpus; for a Contract, up to 40 Clause excerpts of 600 characters each at upload and the standalone Query in each Contract conversation. Voyage's terms allow training on it unless the organisation opts out, which needs a payment method and has not been done | `VOYAGE_API_KEY` (secret) |
| Postgres with pgvector (Neon) | Everything in section 4.2 | `DATABASE_URL` (secret). Unset means `/ask/stream` and the `/contracts` routes answer 503; `POST /ask` still works |
| Render, GitHub's registry | Nothing from the app's code. Render may host the backend; `ghcr.io` holds its image (code and Corpus, no secrets) | none |

The deployment scripts target Render (running a Docker image) for the backend and Vercel for the frontend (`backend/scripts/deploy_image.py`, `scripts/deploy-wizard.sh`). A host sees whatever passes through it. What each outside service retains is set by its own terms, not by this code.

Embedding, vector search over the Corpus, Clause splitting, reference checking, caching and rate limiting run in the backend process. Clause vector search runs inside Postgres.

---

## 2. Build-time flow: source documents to Corpus

Run with `cd backend && python -m legallens.build_corpus` (`backend/src/legallens/law/build_corpus.py`). Full detail: [INGESTION.md](INGESTION.md).

1. **Fetch and verify.** The Constitution dataset is downloaded (hash-checked). The criminal-law and everyday-law PDFs are read from `data/raw/` and each is hash-checked.
2. **Extract text.** `law/ingestion/pdf_text.py` turns each PDF into section records of the form `{section, chapter, text}`. There is one adapter per source layout: Gazette prints (BNS, BNSS, BSA, the Consumer Protection Act and the four Labour Codes), the Indian Contract Act, CrPC and IEA from India Code, the IPC from Indian Kanoon, the Transfer of Property Act's lease chapter, and the Model Tenancy Act. The adapters strip page furniture, side-headings, footnotes and amendment marks.
3. **Patch.** `law/ingestion/record_patches.py` (IPC) and the Constitution patch file apply recorded corrections. A patch that no longer matches is an error, not a silent skip.
4. **Parse into Provisions.** `law/ingestion/constitution.py`, `criminal_codes.py` and `everyday_acts.py` turn records into `Provision` objects (Act, chapter, number, Status, text). **One Section or Article is one Provision** (ADR 0002). Duplicate numbers are an error. The Constitution's Preamble is not ingested.
5. **Assign Status.** The old codes are `repealed`, as are Constitution Articles whose text says they are omitted or repealed. The new codes and the other Acts are `in_force`, and the Model Tenancy Act is `model`.
6. **Link old to new.** The NCRB tables are parsed (`law/ingestion/mapping_tables.py`). Each repealed Provision gets `superseded_by` (for example IPC 302 to BNS 103) and each in-force one gets `supersedes`. A mapping that names a Provision that does not exist is an error.
7. **Split long Provisions.** A Provision over 800 characters is split at line ends into pieces, because the embedding model reads only about 512 tokens (ADR 0002 amendment).
8. **Embed.** Each piece is embedded by Voyage (`voyage-4-large`, input type `document`), in requests of at most 12,000 characters. Queries later use input type `query`.
9. **Store.** Pieces go into a Chroma collection (`provisions`, cosine distance). The first piece of each Provision carries the whole verbatim text, so a Provision can be fetched whole by `(Act, number)`. The build writes to a `.building` directory.
10. **Report and gate.** `law/ingestion/report.py` checks each Act's Provision count (an exact number, or a range of 480 to 520 for the Constitution), missing Acts, duplicates and empty text. Any warning stops the build and the existing store is left untouched. Only a clean build replaces the live store at `CHROMA_PATH` (default `backend/data/chroma`).

The built store is gitignored. To deploy, `scripts/deploy_image.py` builds the backend image, into which the Dockerfile copies it.

---

## 3. A Query on `/ask`

Entry point: `POST /ask/stream` (Server-Sent Events) or `POST /ask` (plain JSON). The browser calls the FastAPI backend **directly** (`NEXT_PUBLIC_API_URL`) with the user's Clerk session token. Both routes call one `Answerer` (`backend/src/legallens/ask/answering.py`), which owns the answer cache, the Stage labels, cancellation and the request log line, and runs the corrective loop in `backend/src/legallens/ask/pipeline.py`. The parts it has in common with Contract answering are in `backend/src/legallens/ask/shared.py`. It returns an `Answered`: the `AskResponse` plus the **Decisions** the loop made. Stage by Stage detail: [pipeline.md](pipeline.md).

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
| 3 | `retrieval` | Three things combine: (a) Provisions the Query names outright ("IPC 302", "BNS 103") are fetched directly; (b) the Query is embedded and the 10 nearest Provisions are found, each ranked by its best piece; (c) any repealed Provision found brings its superseding Provision along, and matches that have a superseding Provision rank behind those that do not. | Query to whole Provisions (Chunks) |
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

The Corpus counts only when the answer has a Citation; web sources count whenever they were given to the model. Section 5 lists the extra labels for Contracts.

### What reaches the browser

An `AskResponse` JSON object, streamed as Server-Sent Events: `stage` events as each Stage starts (with a label in the Query's language), then one `answer` event (or an `error` event naming the Stage that failed). It contains:

- `response_type` (`answer` or `refusal`), `refusal_reason`, `suggested_reformulation`
- `answer` and `answer_language`
- `trust_label`
- `citations`: Act, chapter, number, Status, verbatim text, `superseded_by`, `supersedes`
- `fallback_sources`: title, URL, snippet
- `points`: each Point's text and the sources the model names for it (Provisions by Act and number, Clause numbers, web URLs). Empty for a refusal, a "cannot answer" and an answer saved before Points were recorded

The frontend renders the answer, ends each Point with a **Marker** for each of its sources, links Provision mentions to the Citations, and shows the Trust label. `/ask/stream` has saved the Query and answer to a Law conversation before sending them, and the browser reads them back from `GET /ask/conversations/{cid}`. The `/law` pages are different: the Next.js server reads `GET /acts`, `/acts/{act}` and `/provision/{act}/{number}` and caches the results. Those routes read the Corpus with no sign-in, Gemini calls or rate limit. See [FRONTEND.md](FRONTEND.md).

### Plain-RAG baseline and the evaluation

With `crag=False` the pipeline skips grading and the Fallback: scope check, retrieval, generation, Citation check. `python -m legallens.evaluate` runs the golden set through two `Answerer`s (one per mode, no answer cache, no HTTP in between) against the real Corpus, Gemini and Tavily. A Gemini judge scores each answer against its reference points (a case that expects a refusal is scored on whether it was refused). The golden set has 41 Queries: 15 English, 6 repealed-code, 6 out-of-scope, 5 Hindi, 5 poor-retrieval and 4 remedies. The `/ask` tables saved in `report.md` cover 36 cases, from before the set grew.

---

## 4. Contract upload: file to Contract brief

Entry point: `POST /contracts/stream`, with a PDF file, a DOCX file or pasted text. `ContractIntake.process` (`contracts/intake.py`) does the work. Full detail: [CONTRACTS.md](CONTRACTS.md).

```mermaid
flowchart TD
    A[PDF, DOCX or pasted text] --> G{Signed in, database,<br/>size, daily cap}
    G -->|fails| X[HTTP 401 / 503 / 422 / 413 / 429]
    G --> P{Type, page and<br/>length limits<br/>checked locally}
    P -->|fails| REF[refusal event,<br/>nothing stored]
    P --> R[reading: Gemini transcribes a PDF;<br/>DOCX and text are read locally]
    R --> C{contract_check: Gemini reads<br/>the first 6,000 characters}
    C -->|not a Contract<br/>or not English| REF
    C --> S[splitting: Clauses, by code]
    S --> I[indexing: Clause vectors,<br/>embedded locally]
    I --> B[brief: nearby Provisions from the Corpus,<br/>whole text to Gemini]
    B --> V[citation_check: verify Clause numbers<br/>and Citations, regenerate once]
    V --> DB[(One transaction:<br/>contract + clauses + brief)]
    DB --> OUT[answer event]
```

### 4.1 How the data is changed on the way

| Step | Data transformation |
|---|---|
| Accept | A file is identified by its first bytes (`%PDF` or `PK`), not its name. Files are limited to 20 MB; PDFs to 30 pages; DOCX and pasted text to 105,000 characters (30 pages of 3,500) |
| `reading` | A PDF is sent whole to Gemini, scanned or not, and comes back as plain text. DOCX text is taken from `word/document.xml` in the backend. Line endings and blank lines are tidied. The file is then discarded |
| `contract_check` | Gemini says whether it is a Contract, whether it is English, and suggests a title (kept to 120 characters) |
| `splitting` | `split_clauses` follows the Contract's own numbering. Text before the first numbered Clause is Clause "0". Without numbering, paragraphs are numbered in order. Clauses over 800 characters are stored in pieces that rejoin exactly |
| `indexing` | Each piece becomes a 1024-dimension vector |
| `brief` | `candidate_provisions` searches the Corpus locally (first 600 characters of up to 40 Clauses, at most 20 Provisions). Gemini drafts the **Contract brief** from the whole text, the Clause numbers and those Provisions. There is no Grader or Fallback here |
| `citation_check`, `citation_recheck` | Unknown Clause numbers and unverifiable Citations cause one regeneration. What still fails is dropped, as is a Flagged clause with no verified Citation. Flagged Clause text is copied from the split Clauses, and Citation text from the Corpus |

Events sent to the browser: `stage`, then one of `answer` (`id`, `title`, `clause_count`, `brief`), `refusal` (`reason`, `message`) or `error`. A refusal or a service failure stores nothing and returns the daily count. A client that leaves cancels the work and stays counted. Storing is the last step, so a connection lost just after it can still leave a saved Contract.

### 4.2 What is stored (Postgres)

| Table | Holds |
|---|---|
| `users` | The Clerk user id and creation time |
| `contracts` | Title, extracted text, page count (estimated for DOCX and pasted text) and the Contract brief (`brief`, JSON). The uploaded file is never kept |
| `clauses` | Each Clause (long ones in pieces): number, heading, text and vector |
| `contract_conversations` | One row per **Contract conversation**: its Contract, `title` (the first Query, shortened to 60 characters), `created_at`, `updated_at` (set on every later turn) |
| `contract_messages` | The Queries and answers: `contract_id`, `conversation_id`, `role`, `payload`. A Query and its answer share a `turn` id. A saved answer includes its copies of Clause text, Citation text and web snippets |
| `usage` | Per-user daily counts for the caps |

Foreign keys cascade. Deleting a conversation removes its messages; deleting a Contract removes its Clauses, conversations and messages; Clerk's `user.deleted` webhook removes the user and all of it. Reads and writes of Contract data are limited to the signed-in user's own Contracts, and someone else's id gets a 404. Schema, migrations and isolation: [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).

Corpus vectors stay in Chroma and Clause vectors in Postgres (ADR 0005). They use different embedding models (Voyage and Gemini, [ADR 0007](../adr/0007-voyage-for-the-corpus-and-gemini-for-contract-clauses.md)), so changing either means re-embedding what it embedded: `build_corpus` for the Corpus, `reembed_contracts` for every stored Clause.

---

## 5. A Query about a Contract

`POST /contracts/{id}/ask/stream`, through `ContractAnswerer` (`backend/src/legallens/contracts/answering.py`):

```mermaid
flowchart TD
    A[Query + optional conversation_id] --> H[Read the last 10 turns<br/>of that conversation only]
    H --> S{Scope check}
    S -->|personal advice / unrelated| R[Refusal]
    S -->|in scope, earlier turns| F[Rewrite the Follow-up<br/>into a standalone Query]
    S -->|in scope, first Query| C[Search the Contract's Clauses<br/>and grade them]
    F --> C
    C --> L[Corpus retrieval, grading,<br/>web Fallback if needed]
    L --> G[Generate, with the history]
    G --> V[Check Clause references<br/>and Citations]
    V --> SAVE
    R --> SAVE[(Save the Query and answer,<br/>creating the conversation if new)]
    SAVE --> OUT[conversation event,<br/>then answer event]
```

- Before any work, the route checks sign-in, the rate limit, that the Contract (and conversation, if named) is the user's, loads that conversation's earlier turns (a 503 if it cannot), and then counts the daily cap.
- A conversation is created only by its first answered Query, in the same transaction. A refusal or a "cannot answer" counts as an answer and is saved. A failure, or a client that leaves before the save, saves nothing.
- A new conversation starts with no history. The Contract brief is never part of any conversation's history.
- A **Follow-up** is first rewritten by Gemini, from the Query and the history, into a standalone Query in the Query's language (Stage `follow_up`). That rewrite drives the Clause search (a named "Clause 7" included), the Clause Grader, Corpus retrieval and the Corpus Grader. What is saved, shown and given to generation is the user's own wording, with the history. If the rewrite fails, the Query is searched as asked. A conversation's first Query is not rewritten.
- The Clause search takes any Clause the Query names, then the nearest by vector, up to 5 whole Clauses. If the Clause Grader's score is "incorrect", none are shown to the model and the answer opens by saying the Contract does not address the question.
- The web Fallback never sees the rewrite: its search is made from the user's own Queries in the conversation (the current one and the last 10 before it).
- Generation may only reference Clauses it was shown. Clause references quote the stored text. Each Point names its Clauses as well as its Provisions and web sources. A Clause that was not shown, or a Provision that is not in the Corpus, causes one regeneration, then the answer is blocked. A Provision or web source that was not shown is treated as on `/ask`: one regeneration, then it is dropped. The first answer is kept if the regenerated one has no Points, or has no source where the first still has one.
- There is no answer cache for Contract answers.

### What reaches the browser

`stage` events, then `conversation` (id and title) and `answer`, or `error`. The answer is a `ContractAnswer`: an `AskResponse` plus `clause_references` (number and verbatim text) and `redirect_to_ask`. When a Query is about neither the Contract nor its law, the page offers a link that asks it on `/ask`, which puts the Query in the page address and through the `/ask` flow.

Saved data is read back through `GET /contracts`, `GET /contracts/{id}` (Clauses, brief, conversation list) and `GET /contracts/{id}/conversations/{cid}` (the turns).

### The Trust label in a Contract conversation

| Label | The answer rests on |
|---|---|
| `contract` | Quoted Clauses only |
| `contract_and_corpus` | Clauses and statute text |
| `contract_and_fallback` | Clauses and web sources |
| `contract_corpus_and_fallback` | All three |
| `corpus`, `corpus_and_fallback`, `fallback` | No Clause quoted; as on `/ask` |
| `none` | A refusal, a "cannot answer", or an answer with no quoted Clause, Citation or web sources |

A "contract" label requires at least one Clause reference in the answer, and a "corpus" part at least one Citation. The web part reflects what was supplied to generation.

### Contract evaluation

`python -m legallens.evaluate --contracts` uploads the three sample Contracts through the app's own routes (in process, signed in as a throwaway user), scores each brief and 18 question cases, and deletes the Contracts. It needs its own database (`--database-url` or `EVAL_DATABASE_URL`). The saved report (2026-12-02, after the embedding change) shows flag recall 50%, flag precision 100%, 0 Hallucinated clause references of 57 checked, and follow-up accuracy 78%.

---

## 6. The request log

`request_log.py` writes one JSON line to stderr for each `/ask` Query, Contract Query and Contract upload that reaches the answering or intake code. Requests rejected earlier (401, 429, 404, 422, and an unsupported file type) write none.

| Field | Content |
|---|---|
| `event`, `endpoint` | `request`; `ask`, `ask_stream`, `contract_ask_stream` or `contracts_stream` (the evaluation uses `evaluation`) |
| `outcome` | `answer`, `error`, `client_gone`, or `refused` (uploads) |
| `language`, `query_chars` | The Query's language and **length**, never its text. An upload logs `en` and 0 |
| `cache_hit`, `total_ms`, `stages_ms` | Timings per Stage |
| `clause_grader_score`, `grader_score`, `verdict`, `fallback_sources`, `citation_recheck`, `unshown_recheck`, `citation_blocked` | Decisions, when reached; the last three only when true. `unshown_recheck` is a rewrite for a Provision or web source that was not shown, counted apart from `citation_recheck` (a Hallucinated citation, or a Clause that was not shown) |
| `response_type`, `trust_label` | For an answered Query |
| `error_stage` | The Stage running when it failed |

The line holds no user id, Contract id or text. Other log messages sit beside it:

- **Contract answering and intake** log failures by Stage and exception type only, because an error's text can quote the Contract.
- **`/ask`**, its web Fallback included, logs full tracebacks (`log.exception`). A Contract Query's failures are logged by type only. The request log line never carries the Query, but this code does not scrub whatever a failing library puts in its error message.
- A refused sign-in token logs the reason, not the token. The web server's own access log records request paths, which include Contract and conversation ids.

---

## 7. Where data is trusted, checked or protected

### 7.1 What leaves the backend for Gemini and Tavily

| Call | Sent |
|---|---|
| `/ask` scope check | The Query, and for a Follow-up up to 10 earlier turns |
| `/ask` Follow-up rewrite | The Query and up to 10 earlier turns |
| `/ask` web search rewrite | The Query, or a Follow-up's standalone rewrite, which is what Tavily's query is made from |
| `/ask` grading, generation | Provisions and the Query (for a Follow-up, grading gets the standalone rewrite). Generation also gets web snippets and a Follow-up's earlier turns |
| PDF reading | The whole PDF |
| Contract check | The first 6,000 characters of the text |
| Contract brief | The whole text, Clause numbers and Provisions |
| Contract scope check, Follow-up rewrite | The Query and up to 10 earlier turns (Queries and answers, which may quote Clauses) |
| Clause grading | The standalone Query and the retrieved Clauses |
| Corpus grading (Contract) | The standalone Query and Provisions |
| Contract generation | The Query, Clauses, Provisions, web snippets and earlier turns |
| Fallback rewrite (to Gemini), then search (to Tavily) | Only the user's Queries go into the rewrite; its output goes to Tavily |

**Contract text goes to Gemini and the database, and back to its owner. The web Fallback's search is built from the user's own Queries, never from Clause text, answers or the Follow-up rewrite (ADR 0006).** Personal details a user types into a Query can still reach Tavily through that rewrite. So can some Contract wording: a suggested starter question may include a Flagged clause's heading, and a Query sent that way counts as the user's own (see [CONTRACTS.md](CONTRACTS.md)).

### 7.2 Checks at each boundary

| Point | Protection |
|---|---|
| Source files | SHA-256 pinned; build fails on mismatch or missing file |
| Parsed text | Per-Act Provision counts, duplicate checks, cross-checks against other copies (`backend/scripts/verify_*.py`), recorded patches |
| Old-to-new links | A mapping to a non-existent Provision fails the build |
| Bad build | Never replaces a good store |
| Who is asking | Clerk token verified (signature, issuer, expiry, authorised party) on `/ask` and `/contracts` routes; the webhook by its Svix signature. CORS limits browser origins (`CORS_ORIGINS`) |
| Query in | Length-capped at 2,000 characters, scope-checked, rate-limited |
| Upload in | Size, type, page and length limits; checked to be an English Contract; daily cap |
| Web content in | Fenced as untrusted data and HTML-escaped before it reaches Gemini |
| Contract text and history in | Prompts call them untrusted data. In conversation prompts they are fenced and escaped. The Contract check and brief prompts fence the text without escaping it, and the PDF transcription prompt carries no such warning |
| Gemini output out | In an answer, each source a Point names is checked to be one the model was shown. In the brief, Citations are checked against the Corpus and Clause numbers against the Contract. Citation and Clause text always comes from storage, never from the model's answer |

---

## 8. Known limits worth knowing

**Sources**

- The IPC, Transfer of Property Act and Model Tenancy Act texts are unofficial prints. The IPC, CrPC and IEA are not yet checked against India Code, and India Code was unreachable for several Acts (see `sources/criminal_codes.json` and `sources/everyday_acts.json`).
- The Gazette-print Acts are as enacted, so they carry no later amendments.
- Only Chapter V (leases) of the Transfer of Property Act is included.
- The Model Tenancy Act is a template; the prompts tell the model to say so when citing it.

**What the checks do not prove**

- The Citation check proves a cited Provision exists in the Corpus and, in an answer, that the model was shown it. It does not prove that it supports the claim, and nor does a Marker. For the Contract brief it proves only that the Provision exists. Provision or Clause numbers mentioned only in the answer's prose are not checked.
- The Contract brief's free text (parties, purpose, term values, obligations, how a Flagged clause differs) is model writing. Only its Clause numbers and Citations are verified.
- For a PDF, the "verbatim" Clause text is Gemini's transcription, which is not compared with the file.
- Only the main body of a DOCX is read, and only its typed text. Numbers that Word generates automatically are not in that text, so Clause numbers may differ from the printed page.
- Web Fallback answers rest on less reliable sources. This is why the Trust label is always shown.
- Flag finding is weak on the sample Contracts (section 5).

**State and retention**

- The answer cache and rate limiter are per process and in memory, so a restart clears them.
- The answer cache is shared between users: the same Query returns the same cached answer to anyone.
- Contract data is stored unencrypted by the application and kept until deleted. The full extracted text (`contracts.text`) is stored, though no route reads it back. Database backups and history are outside this code.
