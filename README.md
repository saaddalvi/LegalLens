# LegalLens

LegalLens answers laypeople's questions about Indian law, in English or Hindi. Its answers are grounded in the text
of the law, and each one links to the exact Sections and Articles it cites so the reader can check it.

**It is for information only and is not legal advice.**

**Live demo:** <https://legal-lens-lake.vercel.app>. Reading the law needs no account; asking a question needs you to sign in.
The first request after a quiet spell can be slow, or fail once, while the backend wakes up.

**Contents:** [What it does](#what-it-does) · [How it works](#how-it-works) · [What law it covers](#what-law-it-covers) ·
[Tech stack](#tech-stack) · [Setup](#setup) · [Settings](#settings) · [API](#api) · [Tests](#tests) · [Logs](#logs) ·
[Deploy](#deploy) · [Evaluation](#evaluation) · [Limits](#limits) · [Repository layout](#repository-layout) ·
[Documentation](#documentation)

## What it does

- **Answers questions with sources.** Ask "What is the punishment for theft?" or the same in Hindi. Each paragraph of the
  answer ends with small numbers that lead to the sources it rests on, with the law's verbatim English text.
- **Checks its citations.** An answer that cites a Section or Article that does not exist in its collection of law is
  rewritten once, and blocked if the rewrite fails too.
- **Says where the support came from.** Every answer is labelled as resting on the stored law, on a web search, on both,
  or on nothing.
- **Handles replaced laws.** Ask about IPC 302 and it also brings in BNS 103, which replaced it.
- **Remembers the conversation.** Signed-in users can ask follow-up questions, and conversations are saved until they
  delete them.
- **Refuses to make decisions for people.** "What can I do if my wages are not paid?" gets the law and the remedies.
  "Should I sue?" is refused, with a suggested rewording.
- **Lets anyone read the law.** `/law` lists every Act and its text, without signing in.

The code and documents use a fixed vocabulary, defined in [GLOSSARY.md](GLOSSARY.md). The terms used most below: the
**Corpus** is the stored law, a **Provision** is one Section or Article, a **Query** is a user's question, and the
**Fallback** is the web search.

## How it works

LegalLens uses Corrective RAG (CRAG): it retrieves Provisions, has a model grade whether they answer the Query, and
searches the web only when they do not.

```mermaid
flowchart TD
    B[Browser<br/>Next.js app on Vercel] -->|"POST /ask/stream, answered over SSE"| API[FastAPI backend on Railway<br/>Clerk token, rate limit, answer cache]
    API --> S{Scope check<br/>Gemini}
    S -->|out of scope| R[Refusal]
    S -->|in scope| FU[Follow-ups only: rewrite<br/>to stand alone, Gemini]
    FU --> RET[Retrieve top 15<br/>Chroma + Voyage embeddings]
    RET --> G{Grader<br/>Gemini}
    G -->|correct| GEN[Generate<br/>Gemini]
    G -->|ambiguous: keep Provisions, add web| W[Web Fallback<br/>Tavily]
    G -->|incorrect: web only| W
    W --> GEN
    GEN --> CC{Citation check<br/>against the Corpus}
    CC -->|valid| A[Answer + Trust label<br/>+ verified Citations]
    CC -->|"invalid: one rewrite"| GEN
    CC -->|still hallucinated| X[Blocked:<br/>cannot answer reliably]
    A --> DB[(Postgres<br/>Law conversations)]
```

The chart shows what depends on what. To save waiting, steps that can run at the same time do: the scope check runs
alongside the search, and the answer is begun while the Grader works, then dropped if its Verdict calls for the web
([ADR 0010](docs/adr/0010-model-calls-of-one-answer-overlap.md)).

An answer is a list of Points, each naming the sources it rests on. The Citation check regenerates once
when a Point names a Provision that is not in the Corpus, then blocks the answer. A Provision or web source
that was not shown to the model also causes one rewrite, then is dropped as a source and the answer is kept.
Answers reach the browser only after that check. On screen each Point ends with Markers, small numbers that
lead to its sources. A Marker means the model says the Point rests on that source, not that the source proves it.

[docs/guides/pipeline.md](docs/guides/pipeline.md) follows a Query through every step, and
[docs/adr/](docs/adr/) records why it is built this way.

## What law it covers

3,895 Provisions from 24 Acts:

| Area | Acts (Provisions) |
|---|---|
| Constitution | Constitution of India (502) |
| Criminal law in force | Bharatiya Nyaya Sanhita (358), Bharatiya Nagarik Suraksha Sanhita (531), Bharatiya Sakshya Adhiniyam (170) |
| Criminal law, repealed | Indian Penal Code (575), Code of Criminal Procedure (535), Indian Evidence Act (185), linked to their replacements where there is one |
| Contracts and consumers | Indian Contract Act (192), Consumer Protection Act (107) |
| Renting | Transfer of Property Act, Chapter V on leases only (14); Model Tenancy Act (47), a template that States may adopt, not law in force by itself |
| Family | Hindu Marriage Act (35), Special Marriage Act (57), Protection of Women from Domestic Violence Act (37), Dowry Prohibition Act (13), Maintenance and Welfare of Parents and Senior Citizens Act (32), Muslim Personal Law (Shariat) Application Act (5), Dissolution of Muslim Marriages Act (5), Muslim Women (Protection of Rights on Divorce) Act (7), Muslim Women (Protection of Rights on Marriage) Act (8) |
| Work | Code on Wages (69), Industrial Relations Code (104), Code on Social Security (164), Occupational Safety, Health and Working Conditions Code (143) |

Other topics, such as RTI, inheritance or GST, are not in the Corpus and go to the web Fallback, which tries official domains first.
Some texts are unofficial prints, and several Acts are the text as enacted, with later amendments added from the Gazette.
[docs/guides/INGESTION.md](docs/guides/INGESTION.md) lists each source and how it was checked.

## Tech stack

| Part | Built with |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| Backend | Python 3.14, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Language model | Google Gemini (`gemini-3.5-flash-lite` by default), through `langchain-google-genai` |
| Search of the Corpus | Chroma, with Voyage `voyage-4-large` embeddings |
| Web Fallback | Tavily |
| Sign-in | Clerk |
| Database | Postgres (Neon) |
| Hosting | Vercel (frontend) and Railway (backend, as a Docker image) |

## Setup

You need **Python 3.14**, **Node.js 20.9 or later**, and accounts with these services:

| Service | What for |
|---|---|
| [Google AI Studio](https://aistudio.google.com/) | Gemini: every step that uses a language model |
| [Voyage AI](https://www.voyageai.com/) | Embeds the Corpus and every search of it |
| [Tavily](https://tavily.com/) | The web Fallback |
| [Clerk](https://clerk.com) | Sign-in. Without it every `/ask` route refuses every request |
| [Neon](https://neon.com/), or any Postgres with pgvector | Users and saved conversations. The web app's Ask page needs it |

Get the code. Every command block below starts from the repository root unless it says otherwise:

```bash
git clone https://github.com/saaddalvi/LegalLens.git
cd LegalLens
```

### Backend setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

All dependencies install from prebuilt wheels on 3.14, and no embedding model is downloaded or run locally (ADR 0007).

In `backend/.env`, set `GOOGLE_API_KEY`, `VOYAGE_API_KEY`, `WEB_SEARCH_API_KEY` (the Tavily key), `CLERK_ISSUER` and
`DATABASE_URL`. The rest are optional and listed under [Settings](#settings).

Only the server is told to read `.env`. The other commands read the environment, so this README runs them through
`dotenv`, which is installed with the backend.

### Create the database tables

From `backend/`, with the virtualenv active:

```bash
dotenv -f .env run -- python -m legallens.migrate
```

Run it again after pulling a new migration. The pgvector extension must be available: nothing uses it now, but the
older migrations do.

LegalLens used to explain uploaded Contracts too. That was removed (ADR 0009), and migration `0007` drops those tables
**with everything in them**. If your database holds Contracts you want to keep, copy them out before migrating. The git
tag `with-contracts` marks the last version with the feature.

### Build the Corpus

The built Corpus is not in the repository, and **neither are the 17 PDFs it is built from**. Only the Constitution is
downloaded for you. To build it from a fresh clone:

1. Find the PDFs listed in [INGESTION.md, section 1.2](docs/guides/INGESTION.md#12-statutes-pdfs-pinned-by-hash) and put
   them in `backend/data/raw/criminal/` (9 files) and `backend/data/raw/everyday/` (8 files), under the file names
   given there. That section names each source but has no download links. Three more files it marks as used only to check
   others are not needed to build. Each PDF is pinned by hash in `backend/src/legallens/law/ingestion/sources.py`, so
   a different edition or print of the same Act is refused.
2. Build, from `backend/` with the virtualenv active:

   ```bash
   dotenv -f .env run -- python -m legallens.build_corpus
   ```

The build applies the recorded corrections, prints Chunk counts per Act, and exits non-zero if a count or Chunk looks
wrong, leaving any existing Corpus as it was. Otherwise it replaces the store at `CHROMA_PATH` (default
`backend/data/chroma`). On a Voyage account without a payment method it takes about 80 minutes. Vectors from different
embedding models do not mix, so changing the model means building again.

**Without the PDFs** the app still runs: with no Corpus built, it fills the store with a 3-Provision sample on the first
question. That is enough to try the interface, but most Queries will go to the web Fallback.

To re-verify the Constitution against the official PDF (Ministry of Law and Justice, as on 1 May 2024), save it as
`backend/data/raw/coi_2024.pdf` and run `python scripts/verify_constitution.py` from `backend/`. The script gives the
address and checks the file's hash.

### Frontend setup

Create `frontend/.env.local`:

```bash
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Then, from the repository root:

```bash
cd frontend
npm install
```

### Run locally

In two terminals, each from the repository root:

```bash
# backend, http://localhost:8000
cd backend && .venv/bin/uvicorn legallens.main:app --env-file .env

# frontend, http://localhost:3000
cd frontend && npm run dev
```

`http://localhost:8000/ready` shows whether the Corpus loaded, how many Provisions it has, and whether it is only the
sample (`"fixture": true`).

## Settings

Environment variables for the backend (`backend/.env.example` has most of them, with their defaults):

| Variable | Default | What it does |
|---|---|---|
| `GOOGLE_API_KEY`, `VOYAGE_API_KEY`, `WEB_SEARCH_API_KEY` | none | Gemini (generation), Voyage (Corpus embeddings and every search of it), and Tavily for the web Fallback. Secrets. Without a payment method Voyage allows 3 requests a minute, and `VOYAGE_BATCH_CHARS` (default 12,000) can be raised once it has one. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | The Gemini model. Free-tier quotas are per model. |
| `GEMINI_FALLBACK_MODEL` | none | A second model used when a call to the first has failed 3 tries (503, spent quota). It gets 3 tries too. |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated frontend addresses allowed to call the backend. |
| `CHROMA_PATH` | `backend/data/chroma` | Where the built Corpus is. |
| `CLERK_ISSUER` | none | Your Clerk instance's Frontend API URL (for example `https://example.clerk.accounts.dev`). The backend verifies session tokens against its JWKS and checks this issuer. Without it every `/ask` route refuses every request. |
| `CLERK_AUTHORIZED_PARTIES` | `http://localhost:3000` | Comma-separated frontend origins whose tokens are accepted (the token's `azp` claim). |
| `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY` | 5 and 50 | Per signed-in user, on `/ask` and `/ask/stream`; over the limit gets HTTP 429 with `Retry-After`. Set both to 0 to turn it off, for example for local work. |
| `ANSWER_CACHE_SIZE`, `ANSWER_CACHE_TTL_SECONDS` | 500 and 86400 | Answers to repeated Queries are remembered in memory. Size 0 turns it off. An answer labelled `none` (such as a "cannot answer") is never remembered; a refusal is. |
| `OVERLAP_CALLS` | on | Makes the model calls of one answer at the same time where it can. A refusal can then spend two or three Gemini calls it does not use, and an answer with web sources one. Set to `0` to make them one after another. |
| `DATABASE_URL` | none | Postgres (Neon) for users and Law conversations. A secret. The web app needs it: without it `/ask/stream` answers 503 (`/ask` still works). Run `python -m legallens.migrate` against it first, and again after pulling a new migration. |
| `CLERK_WEBHOOK_SECRET` | none | Clerk's Svix signing secret (`whsec_...`) for `POST /webhooks/clerk`. A `user.deleted` event deletes that user's row and, by cascade, their data. A secret. |
| `REQUIRE_CORPUS` | off | Set to `1` to fail, instead of seeding the 3-Provision sample Corpus, when the store is empty. |
| `WARM_START` | off | Set to `1` to load the Corpus, make one embedding request and load the Gemini library at startup instead of on the first question. |

For the frontend (`frontend/.env.local`):

| Variable | What it does |
|---|---|
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Your Clerk instance's publishable key. |
| `CLERK_SECRET_KEY` | Your Clerk instance's secret key, used by the frontend server. A secret. |
| `NEXT_PUBLIC_API_URL` | The backend's address (default `http://localhost:8000`). |

## API

| Route | Sign-in | What it does |
|---|---|---|
| `POST /ask/stream` | yes | Answers a Query, streaming each Stage and then the answer, and saves it to a Law conversation. The web app uses this |
| `POST /ask` | yes | Answers one Query as plain JSON and saves nothing |
| `GET /ask/conversations` | yes | Lists the user's Law conversations |
| `GET`, `DELETE /ask/conversations/{id}` | yes | Reads or deletes one |
| `GET /acts`, `/acts/{act}`, `/provision/{act}/{number}` | no | Reads the Corpus |
| `POST /webhooks/clerk` | signed by Clerk | Deletes a user's data when their account is deleted |
| `GET /health`, `/ready` | no | Whether the process is up, and whether the Corpus loads. Use `/ready` as a deployment health probe |

Signed-in routes take a Clerk session token as a bearer token. The running backend serves interactive docs at `/docs`, and
[docs/guides/API_ROUTES.md](docs/guides/API_ROUTES.md) has every field and error.

On the website, `/` and `/law` are public. Signed-out visitors to `/ask` are sent to `/sign-in`, which holds Clerk's form, and come back to it.

## Tests

From the repository root:

```bash
(cd backend && .venv/bin/python -m pytest)
(cd frontend && npm test && npm run typecheck && npm run lint)
```

The backend's database tests need a Postgres with pgvector, **and they drop and recreate its `public` schema**, so never
point them at a real database. Without a reachable test database they are skipped. Locally, use Docker (or a throwaway
Neon branch via `TEST_DATABASE_URL`):

```bash
docker run -d --name legallens-test-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=legallens_test \
  -p 54329:5432 pgvector/pgvector:pg17   # the default TEST_DATABASE_URL points at this container
```

## Logs

Each question writes one JSON line to the server's log (Railway shows it in the deployment's logs), for seeing where
time and Gemini quota go:

```json
{"event": "request", "endpoint": "ask_stream", "outcome": "answer", "language": "en", "query_chars": 38,
 "cache_hit": false, "total_ms": 6120, "stages_ms": {"scope_check": 900, "retrieval": 410, "grading": 1100,
 "generation": 3300, "citation_check": 2}, "grader_score": 0.82, "verdict": "correct",
 "response_type": "answer", "trust_label": "corpus"}
```

A Stage's time is how long the answer waited in it. Calls overlap, so one that finished during an earlier Stage shows as
almost nothing; `OVERLAP_CALLS=0` shows each call's own time.

It also records the Fallback's source count, `citation_recheck`, `unshown_recheck` and `citation_blocked` when they
happen, and `error_stage` when a request fails. The Grader's score and Verdict are there to tune the 0.7 and 0.3
thresholds against real questions. A line never holds the Query or the answer, only the Query's length and
language, because Queries can describe people's personal situations.

## Deploy

The frontend goes on Vercel and the backend on Railway, as a Docker image. Railway does not build the image from
this repository: the built Corpus is gitignored, so a build from a clone fails. You build the image on your
machine, push it to GitHub's container registry (`ghcr.io`) and have Railway run it. Secrets live in the hosts'
settings and are never committed or put in the image.

You need Docker running, the backend virtualenv, a built Corpus, and accounts on GitHub, Railway, Vercel, Clerk
and Neon.

```bash
./scripts/deploy-wizard.sh
```

The wizard walks through the steps only you can do (registry token, Clerk keys and webhook, the Neon database,
the Railway service, the Vercel project, the allowed frontend address), runs the migrations and builds and pushes
the image for you after asking, and finishes by checking the live `/ready`, CORS and the webhook. It stores its
values, including the database connection string, in `.deploy.env`, which is gitignored, and can be re-run.

Use a Clerk **development** instance while the site is on a `*.vercel.app` address: Clerk's
[production instance](https://clerk.com/docs/guides/development/deployment/production) needs a domain you own.

What it does, if you would rather do it by hand:

1. **Build the Corpus** locally ([Build the Corpus](#build-the-corpus)).
2. **Run the migrations** (`DATABASE_URL=... python -m legallens.migrate`, from your machine), and again before
   any release that adds one. Migration `0007` permanently deletes every Contract stored by an earlier version (ADR 0009).
3. **Build and push the image**, with a new tag each time. First check that the built Corpus matches the sources, which
   `deploy_image.py` does not do, and rebuild it if it does not:

   ```bash
   (cd backend && .venv/bin/python scripts/verify_store.py --store data/chroma)
   docker login ghcr.io -u YOUR_GITHUB_USER   # a classic token with write:packages
   cd backend && .venv/bin/python scripts/deploy_image.py ghcr.io/your-github-user/legallens-api:v1 --push
   ```

   It builds for `linux/amd64` and refuses to ship an empty Corpus or the sample. The image installs the versions
   pinned in `backend/constraints.txt`, because a Chroma store is only guaranteed to load under the version that
   wrote it. It contains no embedding model. A new package on `ghcr.io` is private: make it public, because
   Railway pulls private images only on its Pro plan. Anyone can then download the code and the Corpus in it.
4. **Create the Railway service.** Verify your account at [railway.com/verify](https://railway.com/verify) first: an
   unverified trial has restricted outbound network access, which the backend needs. Then make an empty project and
   add a service from a **Docker Image**, with the image name from step 3.
   - Set `GOOGLE_API_KEY`, `VOYAGE_API_KEY`, `WEB_SEARCH_API_KEY`, `DATABASE_URL`, `CLERK_ISSUER` and, if you use
     them, `GEMINI_MODEL` and `GEMINI_FALLBACK_MODEL`. No port setting is needed.
   - In Settings, add an HTTP healthcheck on `/ready`. Deploy, then generate a domain under Public Networking.
   - In Clerk, add a webhook endpoint `https://<service>.up.railway.app/webhooks/clerk` subscribed to `user.deleted`,
     and set its signing secret as `CLERK_WEBHOOK_SECRET`.

   Railway holds changed variables back until you click **Deploy**.
5. **Deploy the frontend** on Vercel with root directory `frontend`, `NEXT_PUBLIC_API_URL` set to the Railway
   address, and `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY` from Clerk. The `NEXT_PUBLIC_` ones
   are read at build time, so changing them needs a redeploy.
6. **Allow the frontend.** Set `CORS_ORIGINS` and `CLERK_AUTHORIZED_PARTIES` on Railway to the Vercel address.
   Vercel preview addresses are not in the list, so previews cannot use the backend.

A push to GitHub redeploys the frontend but not the backend. To release the backend, push a new image (step 3,
or re-run the wizard) and set the image in the service's settings to the new tag. If the Corpus changed, redeploy the
frontend once the new backend is live, not before: its `/law` pages cache what they read for a day or two, and that
includes "Not in the Corpus" for an Act the old backend does not have.

Limits of Railway's [Free plan](https://docs.railway.com/pricing/free-plan) (1 vCPU and 0.5 GB of memory per
service, no credit card):

- New accounts start on a 30-day trial with a one-time $5. **When it ends, the backend stops** until you choose the Free
  plan on Railway's [Plans page](https://railway.com/workspace/plans) and redeploy.
- The Free plan gives $5 of usage a month, which does not roll over. If it runs out, the backend stops until the next
  billing cycle. In a local test the backend used about 280 MB, which is about $2.80 a month if it never slept, plus CPU.
- It sleeps 5 to 10 minutes after its last outbound traffic. The first request after that is slower and may get a 502, so
  a page can show an error until it is reloaded.
- You cannot choose the region.
- The rate limit and answer cache are in memory, so they start empty after each wake.

The streaming endpoint sends `X-Accel-Buffering: no` so proxies do not hold back Stage updates.

To run the image locally (needs a built Corpus at `backend/data/chroma` and Docker running):

```bash
docker build -t legallens-api backend
docker run --rm -p 7860:7860 --env-file backend/.env legallens-api   # then: curl localhost:7860/ready
```

## Evaluation

The evaluation compares CRAG with plain RAG (retrieve and generate, with no Grader and no Fallback) on 51 hand-written
Queries: English, Hindi, repealed codes, remedies, out-of-scope, and topics the Corpus does not cover.

**Answers** (2027-01-01, `gemini-3.5-flash-lite` with `gemini-3.1-flash-lite` as fallback):

| Metric | Plain RAG | CRAG |
|---|---|---|
| Answer accuracy | 82% (42 of 51) | **94%** (48 of 51) |
| Accuracy on topics the Corpus does not cover | 0% (0 of 5) | **80%** (4 of 5) |
| Answers citing an expected Provision (retrieval hit-rate) | 98% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 87% | 91% |
| Answers with an unsupported claim | 44% | 33% |

**Parts of the pipeline** (retrieval and Grader 2026-12-25; Follow-ups 2026-12-18, not rerun since answers began to be written as Points):

| Evaluation | Cases | Result |
|---|---|---|
| Retrieval | 30 | Recall@5 90%, Recall@10 95%, MRR 0.83 |
| Grader | 35 | 94% right Verdicts; 7% of answerable Queries sent to the Fallback needlessly; no uncovered Query passed |
| Follow-ups | 20 | 100% right scope decisions; Recall@10 94% with the rewrite against 44% without; answer accuracy 50% (8 of 16) |

How to read these:

- **CRAG's clear advantage is on topics the Corpus does not cover.** Elsewhere neither mode is reliably ahead.
- **Do not read much into one run.** CRAG has scored 68% to 94% on this model, most of it on 41 of these Queries.
- **A Gemini model is the judge, and it has not been checked against human labels.** Its claim-support figures are
  probably too harsh: another AI model labelled 30 of the claims and disagreed with all 15 the judge had not called
  supported. The 50% for Follow-ups is probably too low: on a read-through, five of the eight wrong answers were judge errors.

To run them, from `backend/` with the virtualenv active and a built Corpus:

| Command (after `dotenv -f .env run --`) | Measures | Keys it needs |
|---|---|---|
| `python -m legallens.evaluate` | Answers, both modes. About 480 Gemini requests, of the free tier's 500 a day | Gemini, Voyage, Tavily |
| `python -m legallens.evaluate --retrieval` | Retrieval | Voyage |
| `python -m legallens.evaluate --retrieval --grader` | Retrieval and the Grader | Gemini, Voyage |
| `python -m legallens.evaluate --follow-ups` | Follow-ups | Gemini, Voyage |

Each run replaces its own section of [backend/evaluation/report.md](backend/evaluation/report.md), which has every case.
[docs/guides/evaluation.md](docs/guides/evaluation.md) defines each figure and holds the history of runs, the limits, and how to
label claims by hand to check the judge.

## Limits

- The Corpus holds only the Acts above, with no case law or State amendments.
- Schedules are left out, so the Corpus cannot say which offences are bailable or which court tries them.
- Each Act in force is current to the date in [INGESTION.md](docs/guides/INGESTION.md#13-what-date-each-text-is-current-to), not to
  today. The Contract Act and the Transfer of Property Act have no confirmed date.
- Notifications and rules are not in the Corpus. A note on a Provision says that part of it is not in force or has
  no effect yet, that a later Act, rule or order changes its effect, or that a court has struck part of it down, but only
  where LegalLens found this.
- Answers on topics outside the Corpus rest on web pages, which are listed as sources but not checked as Citations are.
- "What can I do?" Queries are the weakest of those the Corpus covers: CRAG got 12 of 14 right in the latest run.
- Queries go to Gemini and Voyage, and to Tavily (rewritten as a search) when the Fallback runs.
  Voyage's terms allow training on what it is sent unless the account opts out.
  [docs/guides/DATA_FLOW.md](docs/guides/DATA_FLOW.md) says what is sent and stored where.

## Repository layout

```text
backend/
  src/legallens/
    ask/           answering a Query: pipeline, Citation check, Fallback, answer cache, routes
    law/           the Corpus: search, building it from the sources, routes to read it
    core/          shared: Gemini, embeddings, sign-in, rate limit, database
    evaluation/    the evaluations
    migrations/    database migrations
  evaluation/      test Queries, the latest report and claims to label
  scripts/         checks of the source texts, and the Docker image build
  sources/         corrections to the source texts and where they came from
  tests/
frontend/src/
  app/             pages and components: / (landing), /ask, /law
  lib/             streaming client, API types and helpers
docs/
  guides/          how each part works
  adr/             design decisions
scripts/           the deploy wizard
```

## Documentation

| Read | For |
|---|---|
| [GLOSSARY.md](GLOSSARY.md) | What each term means |
| [HIGH_LEVEL_DESIGN.md](docs/guides/HIGH_LEVEL_DESIGN.md) | The whole system on one page: parts, flows, data, limits |
| [PRODUCT.md](PRODUCT.md), [DESIGN.md](DESIGN.md) | Who it is for, product rules and visual design |
| [docs/adr/](docs/adr/) | Why it is built this way |
| [pipeline.md](docs/guides/pipeline.md) | How a Query is answered, step by step |
| [INGESTION.md](docs/guides/INGESTION.md) | Where the law's text comes from and how the Corpus is built |
| [API_ROUTES.md](docs/guides/API_ROUTES.md) | The backend's HTTP API |
| [FRONTEND.md](docs/guides/FRONTEND.md) | How the web app works |
| [AUTH_AND_DATABASE.md](docs/guides/AUTH_AND_DATABASE.md) | Sign-in, storage, deletion and limits on use |
| [DATA_FLOW.md](docs/guides/DATA_FLOW.md) | What data goes where |
| [evaluation.md](docs/guides/evaluation.md) | Every evaluation, its results and its limits |
