# LegalLens

Indian-law assistant using Corrective RAG. See `GLOSSARY.md` and `docs/adr/`.

Demo: not deployed yet. [Deploy](#deploy) explains how, and this line gets the link once it is live.

LegalLens is for information only and is not legal advice.

## Architecture

```mermaid
flowchart LR
    B[Browser] -->|"POST /ask/stream (SSE)"| F[Next.js frontend<br/>Vercel]
    F --> API[FastAPI backend<br/>Render]
    API --> RL[Rate limit and<br/>answer cache]
    RL --> S{Scope check<br/>Gemini}
    S -->|out of scope| R[Refusal]
    S -->|in scope| RET[Retrieve top 10<br/>Chroma + Voyage embeddings]
    RET --> G{Grader<br/>Gemini}
    G -->|correct| GEN[Generate<br/>Gemini]
    G -->|ambiguous / incorrect| W[Web Fallback<br/>Tavily]
    W --> GEN
    GEN --> CC{Citation check<br/>against the Corpus}
    CC -->|valid| A[Answer + Trust label<br/>+ verified Citations]
    CC -->|hallucinated or not shown| GEN
```

An answer is a list of Points, each naming the sources it rests on. The Citation check regenerates once
when a Point names a Provision that is not in the Corpus, then blocks the answer. A Provision or web source
that was not shown to the model also causes one rewrite, then is dropped as a source and the answer is kept.
Answers reach the browser only after that check. On screen each Point ends with Markers, small numbers that
lead to its sources. A Marker means the model says the Point rests on that source. See `docs/adr/` for why.

## Backend setup

Requires **Python 3.14** (recorded in `backend/pyproject.toml`). All dependencies install from prebuilt wheels on 3.14.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

No embedding model is downloaded or run locally (ADR 0007): the Corpus is embedded by Voyage and Contract Clauses by Gemini,
both over HTTP. A Corpus built with another embedding model must be rebuilt (`python -m legallens.build_corpus`, which needs
`VOYAGE_API_KEY`), and stored Contracts re-embedded (`python -m legallens.reembed_contracts`); vectors from different models
do not mix.

## Build the Corpus

```bash
cd backend && python -m legallens.build_corpus
```

Downloads the Constitution dataset pinned in `ingestion/sources.py` (hash-checked), applies the
corrections recorded in `backend/sources/constitution_patches.json`, prints Chunk counts per Act
and exits non-zero if a count or Chunk looks wrong. The vector store is rebuilt from scratch at
`CHROMA_PATH` (default `backend/data/chroma`).

To re-verify the text against the official Constitution of India PDF (Ministry of Law and Justice,
as on May 2022, hosted on the India Code CDN):

```bash
cd backend && python scripts/verify_constitution.py path/to/official.pdf
```

## Run locally

Secrets come from environment variables only. Copy `backend/.env.example` to `backend/.env`
and set `GOOGLE_API_KEY`, `VOYAGE_API_KEY` (embeds the Corpus) and `WEB_SEARCH_API_KEY` (a Tavily key for the web Fallback). The other settings are optional; the table below lists them.

```bash
# backend (http://localhost:8000); uses the built Corpus; seeds a small fixture Corpus on first question if none is built
cd backend && .venv/bin/uvicorn legallens.main:app --env-file .env

# frontend (http://localhost:3000); set NEXT_PUBLIC_API_URL if the backend is elsewhere
cd frontend && npm install && npm run dev
```

### Settings

These are environment variables for the backend (`backend/.env.example` has them with their defaults). The frontend's are in the second table.

| Variable | Default | What it does |
|---|---|---|
| `GOOGLE_API_KEY`, `VOYAGE_API_KEY`, `WEB_SEARCH_API_KEY` | none | Gemini (generation and Contract Clause embeddings), Voyage (Corpus embeddings and every search of it), and Tavily for the web Fallback. Secrets. Without a payment method Voyage allows 3 requests a minute, and `VOYAGE_BATCH_CHARS` (default 12,000) can be raised once it has one. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | The Gemini model. Free-tier quotas are per model. |
| `GEMINI_FALLBACK_MODEL` | none | A second model tried once when the first still fails after 3 retries (503, spent quota). |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated frontend addresses allowed to call the backend. |
| `CHROMA_PATH` | `backend/data/chroma` | Where the built Corpus is. |
| `CLERK_ISSUER` | none | Your Clerk instance's Frontend API URL (for example `https://example.clerk.accounts.dev`). The backend verifies session tokens against its JWKS and checks this issuer. Without it `/ask` and `/ask/stream` refuse every request. |
| `CLERK_AUTHORIZED_PARTIES` | `http://localhost:3000` | Comma-separated frontend origins whose tokens are accepted (the token's `azp` claim). |
| `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY` | 5 and 50 | Per signed-in user, on `/ask` and `/ask/stream`; over the limit gets HTTP 429 with `Retry-After`. Set both to 0 to turn it off, for example for local work. |
| `ANSWER_CACHE_SIZE`, `ANSWER_CACHE_TTL_SECONDS` | 500 and 86400 | Answers to repeated Queries are remembered in memory. Size 0 turns it off. An answer labelled `none` (such as a "cannot answer") is never remembered; a refusal is. |
| `DATABASE_URL` | none | Postgres (Neon) for users, Law conversations and Contracts. A secret. The web app needs it: without it `/ask/stream` and the Contract routes answer 503 (`/ask` still works). Run `python -m legallens.migrate` against it first, and again after pulling a new migration. |
| `CLERK_WEBHOOK_SECRET` | none | Clerk's Svix signing secret (`whsec_...`) for `POST /webhooks/clerk`. A `user.deleted` event deletes that user's row and, by cascade, their data. A secret. |
| `REQUIRE_CORPUS` | off | Set to `1` to fail, instead of seeding the 3-Provision sample Corpus, when the store is empty. |
| `WARM_START` | off | Set to `1` to load the Corpus and make one embedding request at startup instead of on the first question. |

Sign-in uses [Clerk](https://clerk.com). `/ask` and `/ask/stream` need a Clerk session token as a bearer token (the frontend sends it); `/health`, `/ready` and the `/law` data endpoints (`/acts`, `/provision`) need none. In the frontend (`frontend/.env.local`):

| Variable | What it does |
|---|---|
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Your Clerk instance's publishable key. |
| `CLERK_SECRET_KEY` | Your Clerk instance's secret key, used by the frontend server. A secret. |
| `NEXT_PUBLIC_API_URL` | The backend's address (default `http://localhost:8000`). |

Signed-out visitors to `/ask` are sent to Clerk's sign-in and come back to it; `/` and `/law` stay public.

`GET /health` says the process is up. `GET /ready` says the Corpus loads, how many Provisions it has,
and whether it is only the sample (`"fixture": true`). Use `/ready` as a deployment health probe.

### Database and tests

Users live in Postgres with the pgvector extension. Create a Neon project, copy its connection string into
`DATABASE_URL`, then create the tables (and enable `vector`):

```bash
cd backend && .venv/bin/python -m legallens.migrate   # needs DATABASE_URL in the environment
```

The database tests need a Postgres with pgvector, **and they drop and recreate its `public` schema**, so never
point them at a real database. Locally, use Docker (or a throwaway Neon branch via `TEST_DATABASE_URL`):

```bash
docker run -d --name legallens-test-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=legallens_test \
  -p 54329:5432 pgvector/pgvector:pg17
cd backend && .venv/bin/python -m pytest   # default TEST_DATABASE_URL points at that container
```

Without a reachable test database, those tests are skipped.

Contracts: `POST /contracts/stream` takes a PDF, a DOCX or pasted text and streams the Stages (`reading`,
`contract_check`, `splitting`, `indexing`), ending in `answer` (the new Contract), `refusal` (not a Contract, not
English, over about 30 pages, unreadable) or `error`. Only the extracted text and its Clauses (with 1024-dimension
vectors) are stored; the file never is. `GET /contracts` and `GET /contracts/{id}` return the signed-in user's own
Contracts, and 404 for anyone else's. Scanned PDFs are read by Gemini, so they need `GOOGLE_API_KEY`.
An upload that is refused or ends in `error` does not count towards the daily Contract cap; one the
client disconnects from does.

### Logs

Each question writes one JSON line to the server's log (Render's Logs page shows it), for seeing where
time and Gemini quota go:

```json
{"event": "request", "endpoint": "ask_stream", "outcome": "answer", "language": "en", "query_chars": 38,
 "cache_hit": false, "total_ms": 6120, "stages_ms": {"scope_check": 900, "retrieval": 410, "grading": 1100,
 "generation": 3300, "citation_check": 2}, "grader_score": 0.82, "verdict": "correct",
 "response_type": "answer", "trust_label": "corpus"}
```

It also records the Fallback's source count, `citation_recheck`, `unshown_recheck` and `citation_blocked` when they
happen, and `error_stage` when a request fails. The Grader's score and Verdict are there to tune the 0.7 and 0.3
thresholds against real questions. A line never holds the Query or the answer, only the Query's length and
language, because Queries can describe people's personal situations.

## Deploy

The frontend goes on Vercel and the backend on Render, as a Docker image. Render does not build the image from
this repository: the built Corpus is gitignored, so a build from a clone fails. You build the image on your
machine, push it to GitHub's container registry (`ghcr.io`) and have Render run it. Secrets live in the hosts'
settings and are never committed or put in the image.

You need Docker running, the backend virtualenv, a built Corpus, and accounts on GitHub, Render, Vercel, Clerk
and Neon.

```bash
./scripts/deploy-wizard.sh
```

The wizard walks through the steps only you can do (registry token, Clerk keys and webhook, the Neon database,
the Render service, the Vercel project, the allowed frontend address), runs the migrations and builds and pushes
the image for you after asking, and finishes by checking the live `/ready`, CORS and the webhook. It stores its
values, including the database connection string, in `.deploy.env`, which is gitignored, and can be re-run.

Use a Clerk **development** instance while the site is on a `*.vercel.app` address: Clerk's
[production instance](https://clerk.com/docs/guides/development/deployment/production) needs a domain you own.

What it does, if you would rather do it by hand:

1. **Build the Corpus** locally (`python -m legallens.build_corpus`).
2. **Run the migrations** (`DATABASE_URL=... python -m legallens.migrate`, from your machine), and again before
   any release that adds one.
3. **Build and push the image**, with a new tag each time:

   ```bash
   docker login ghcr.io -u YOUR_GITHUB_USER   # a classic token with write:packages
   cd backend && .venv/bin/python scripts/deploy_image.py ghcr.io/your-github-user/legallens-api:v1 --push
   ```

   It builds for `linux/amd64` and refuses to ship an empty Corpus or the sample. The image installs the versions
   pinned in `backend/constraints.txt`, because a Chroma store is only guaranteed to load under the version that
   wrote it. It contains no embedding model. A new package on `ghcr.io` is private: make it public, or give
   Render a registry credential.
4. **Create the Render service** as a Web Service from an **Existing Image**, with the health check path `/ready`.
   Set `GOOGLE_API_KEY`, `VOYAGE_API_KEY`, `WEB_SEARCH_API_KEY`, `DATABASE_URL`, `CLERK_ISSUER` and, if you use
   them, `GEMINI_MODEL` and `GEMINI_FALLBACK_MODEL`. No port setting is needed. In Clerk, add a webhook endpoint
   `https://<service>.onrender.com/webhooks/clerk` subscribed to `user.deleted`, and set its signing secret as
   `CLERK_WEBHOOK_SECRET`.
5. **Deploy the frontend** on Vercel with root directory `frontend`, `NEXT_PUBLIC_API_URL` set to the Render
   address, and `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY` from Clerk. The `NEXT_PUBLIC_` ones
   are read at build time, so changing them needs a redeploy.
6. **Allow the frontend.** Set `CORS_ORIGINS` and `CLERK_AUTHORIZED_PARTIES` on Render to the Vercel address.
   Vercel preview addresses are not in the list, so previews cannot use the backend.

A push to GitHub redeploys the frontend but not the backend. To release the backend, push a new image (step 3,
or re-run the wizard) and set the service's Image URL to the new tag.

Limits of Render's [free instance](https://render.com/docs/free) (512 MB, 0.1 CPU):

- It sleeps after 15 idle minutes and takes a minute or more to wake. The `/law` pages give up after 15 seconds,
  so the first visit after a quiet spell can show an error until the backend is awake.
- The rate limit and answer cache are in memory, so they start empty after each wake.

The streaming endpoint sends `X-Accel-Buffering: no` so proxies do not hold back Stage updates.

To run the image locally (needs a built Corpus at `backend/data/chroma` and Docker running):

```bash
docker build -t legallens-api backend
docker run --rm -p 7860:7860 --env-file backend/.env legallens-api   # then: curl localhost:7860/ready
```

## Evaluation

Compares plain RAG (retrieve and generate, no Grader, no Fallback) with CRAG on a golden set of
41 Queries in `backend/evaluation/golden_set.json`: English (15, across every Act in the Corpus),
Hindi (5), repealed-code (6), remedies (4, "What can I do?" in English and Hindi, which must be
answered), out-of-scope (6) and poor-retrieval (5, topics the Corpus does not cover). Every case goes through the real `/ask` endpoint against the built Corpus.

```bash
cd backend && python -m legallens.evaluate   # needs GOOGLE_API_KEY, WEB_SEARCH_API_KEY and a built Corpus
```

It writes its results into `backend/evaluation/report.md`. Requests are throttled to 15 per minute (`--per-minute`)
for the Gemini free tier, so a full run takes about 30 to 40 minutes and uses roughly 330 to 400 requests, retries included.

- **Retrieval hit-rate**: the response cites at least one of the case's expected Provisions (cases with expected Provisions only).
- **Answer accuracy**: a Gemini judge compares the answer with the case's reference points. Out-of-scope cases are correct only when refused, and Hindi cases only when answered in Hindi.
- **Citation validity (guard: 100% by construction)**: no Citation in the response fails the Hallucinated-citation check against the Corpus. This is a guard, not a measurement: the Answerer drops or blocks a Citation it cannot verify.
- **Hallucinated citations before blocking**: the share of generated answers whose first generation cited a Provision missing from the Corpus. It counts only generations that had Provisions to cite, so CRAG answers from web sources alone are not in it.
- **Faithfulness**: a Gemini judge checks each claim against the Provisions its own Point names. The judge has not been checked against human labels.

[docs/guides/evaluation.md](docs/guides/evaluation.md) defines every figure and says how to label claims by hand to check the judge.

The report shows case counts per mode, because a mode that hit Gemini errors on different cases is scored on different cases.

### Results

**Latest two-mode runs (2026-12-23 and 2026-12-24), all 41 Queries, Corpus embedded with `voyage-4-large`.** They compare the app before and after answers were written as Points with their own sources; `report.md` holds the second.

| Model and run | Mode | Retrieval hit-rate | Answer accuracy | Hallucinated citations before blocking |
|---|---|---|---|---|
| `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`), 2026-12-24, after answers were written as Points | Plain RAG | 97% | 83% (34 of 41) | 0% |
| | CRAG | 100% | 93% (38 of 41) | 0% |
| The same model, 2026-12-23, just before that change | Plain RAG | 97% | 71% (29 of 41) | 0% |
| | CRAG | 97% | 78% (32 of 41) | 0% |

No case was excluded and no answer was blocked in either run. **The change did not make answers worse, but this does not show that it made them better:** each is a single run, and CRAG on this model has scored 68% to 93% on the same 41 Queries. [docs/guides/evaluation.md](docs/guides/evaluation.md) has every case.

**Two-mode runs of 2026-12-02, all 41 Queries, Corpus embedded with `voyage-4-large`** (the first two-mode runs on the 41-Query set and on Voyage retrieval). Both models were run once, with the Tavily Fallback. The 36-Query runs below are not directly comparable, because the set has grown by 5 Queries and the retrieval model changed.

| Model | Mode | Retrieval hit-rate | Answer accuracy | Hallucinated citations before blocking |
|---|---|---|---|---|
| `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`) | Plain RAG | 93% | 73% (30 of 41) | 0% |
| | CRAG | 90% | 73% (30 of 41) | 3% |
| `gemini-3.1-flash-lite` (no fallback model) | Plain RAG | 93% | 83% (34 of 41) | 0% |
| | CRAG | 97% | 95% (39 of 41) | 0% |

Citation validity was 100% in all four, as it is by construction. No case was excluded in either run.

- **The two models disagree by 9 cases for CRAG** (73% against 95%). Single-case flips between runs are common here (the 3.5 run's CRAG got six English, Hindi and repealed-code Queries wrong that the 3.1 run's got right: `en-bns-theft`, `en-bsa-electronic`, `en-mta-deposit`, `hi-const-arrest`, `rep-ipc-420`, `rep-iea-65b`), so this is one run per model and does not show that 3.1 is the better model.
- **CRAG's advantage is on poor-retrieval Queries,** as before: 40% (3.5) and 100% (3.1) for CRAG, 0% for plain RAG in both runs.
- **3.1 Flash Lite was unreliable:** about 50 Gemini 503 and 504 errors in the run, all recovered by the retry, which stretched it from about 30 to about 68 minutes.
- **The 3.5 run's one hallucinated citation before blocking** was a Hindi CRAG case; the Citation check blocked it.
- The 3.5 run's model fallback is `gemini-3.1-flash-lite`, so some of its calls may have run on 3.1; the 3.1 run had no fallback model.
- The Voyage switch did not change `/ask` accuracy overall: the 3.1 run's CRAG 95% compares with 94% before (Qwen3, 36 Queries). Its effect is on retrieval (ADR 0007).

CRAG only, all 41 Queries, after the scope check began answering "What can I do?" (2026-11-26,
`gemini-3.1-flash-lite`, run by a one-off script to fit the daily quota, so `report.md` is not from it):
answer accuracy 93% (38 of 41), retrieval hit-rate 90%, citation validity 100%, hallucinated citations
before blocking 0%. All 6 out-of-scope Queries were refused. All 4 remedies Queries were answered, 3
accurately: the Hindi unpaid-wages one cited neither expected Provision. On the 36 earlier Queries it is
34 of 36, the same count as below; the two wrong cases are `en-ir-strike` and `en-wages-overtime`.

The tables below are the 2026-11-18 two-mode run, on the 36 earlier Queries, the earlier scope check and
Qwen3 retrieval. `report.md` now holds the 2026-12-24 run above.

Latest run (2026-11-18, `gemini-3.1-flash-lite`, Tavily Fallback searching official domains first, full Corpus of 3,501 Chunks embedded with `Qwen/Qwen3-Embedding-0.6B`, retrieval top 10).
This is the same model as the previous run (2026-11-17), so it is the like-for-like comparison with the Fallback change.
All 72 case runs completed: both modes are scored on all 36 cases. Two Gemini errors (one 429, one 503) were recovered by the retry, so nothing is excluded.
The 2026-11-17 run scored CRAG on 33 cases (three failed on Gemini 503s), so the case sets differ slightly. With so few cases per category, one case moves a figure by 7 to 25 points.

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 96% | 92% |
| Answer accuracy | 86% | 94% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |

| Category (answer accuracy) | Cases (plain / CRAG) | Plain RAG | CRAG |
|---|---|---|---|
| English | 15 / 15 | 100% | 93% |
| Hindi | 5 / 5 | 100% | 100% |
| Repealed-code | 6 / 6 | 100% | 100% |
| Out-of-scope | 5 / 5 | 100% | 100% |
| Poor-retrieval | 5 / 5 | 0% | 80% |

Does CRAG beat plain RAG?

- **Ahead:** poor-retrieval Queries (0% to 80%, 4 of 5), where the Fallback to web sources answers what the Corpus cannot. This is the only clear difference.
- **Behind on English (100% to 93%, one case):** `en-ir-strike`. Its Grader sent it to the web Fallback (a Corpus hit for plain RAG) and the web answer was scored wrong. In the previous run the same case went to the Fallback and was correct. This is the one place the official-sources-first change may have hurt, but it is a single case and the judge's reason is not in the report, so it is not established.
- **Effect of the Fallback change on poor-retrieval:** 80%, as before, but the wrong case moved: `poor-rti` is now correct (it was the one wrong case) and `poor-drunk-driving` is now wrong (it was correct in the previous run on this model; its Verdict is now `corpus_and_fallback`, so ambiguous, rather than Fallback alone). One case each way, so no net change, but both flips are on the Fallback path.
- **Expectation not fully met:** the other categories were expected to stay at 100% and English CRAG is 93%, because of `en-ir-strike`. Hindi, repealed-code and out-of-scope stayed at 100%.
- Overall CRAG accuracy is 94% (34 of 36), against 97% (32 of 33) before. The two wrong cases are `en-ir-strike` and `poor-drunk-driving`, both on the Fallback path; the earlier run's `en-wages-overtime` and `rep-ipc-302` and `en-mta-deposit` were excluded then and are correct now.
- Retrieval hit-rate CRAG 92% against 96%: the same `en-ir-strike` (the Grader sent it to the Fallback, so the answer cited no expected Provision).

Also run on `gemini-3.5-flash-lite` the same day (commit `8e2e665` has its report): plain RAG 92% hit-rate and 81% accuracy, CRAG 92% and 92%; poor-retrieval CRAG 80%; English and Hindi CRAG 93% and 80%, on `en-wages-overtime` and `hi-mta-deposit`. Model choice moves single cases both ways, so differences of one case between the two models are noise at this size.

Other notes:

- Retrieval with Qwen3-Embedding-0.6B puts the expected Provision in the top 10 for 23 of the 26 retrieval cases (20 with `multilingual-e5-small`; ADR 0003). The report's hit-rate counts what the response cites, so it can differ from this retrieval count.
- Hallucinated-citation rate before blocking is 0% in both modes: nothing was blocked in this run. CRAG answers that rely on web sources alone are not in this rate.

Per-case detail is in `backend/evaluation/report.md`.

### Retrieval evaluation

Measures the app's retrieval on its own: where it ranks each golden case's expected Provisions. No
scope check, Grader, generation or Fallback runs, so it needs a built Corpus but no Gemini or web search
key, uses no quota, and can be rerun after any change to retrieval or embeddings. An option adds the
Grader (see Grader evaluation below).

```bash
cd backend && python -m legallens.evaluate --retrieval   # --category limits the cases
```

It measures the cases that have expected Provisions and don't expect a refusal (30 of the 41: English,
Hindi, repealed-code and remedies) and replaces the "Retrieval evaluation" section of
`backend/evaluation/report.md`, which lists the rank of every expected Provision. A case that expects a
Provision the Corpus does not hold is reported as a golden-set error and left out of every figure.

A rank is a position in the list the app retrieves: Provisions the Query names, then semantic matches from a
top-10 search with superseded ones behind, then any Superseding provisions pulled in, so the list can be
longer than 10.

- **Recall@k**: the share of a case's expected Provisions in the first k retrieved.
- **Recall over all retrieved**: the same share over the whole list, which is what the Grader and the generator are given.
- **Hit@k**: whether at least one expected Provision is in the first k.
- **MRR**: 1 divided by the rank of the first expected Provision, or 0 if none is retrieved.

Each is averaged over cases, so a case with three expected Provisions weighs the same as a case with one.

Run of 2026-12-01 (`Qwen/Qwen3-Embedding-0.6B`, built Corpus of 3,693 Provisions); a second run the same
day gave the same figures:

| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|
| Overall | 30 | 79% | 84% | 91% | 87% | 93% | 0.75 |
| English | 15 | 100% | 100% | 100% | 100% | 100% | 0.86 |
| Hindi | 5 | 67% | 67% | 73% | 80% | 80% | 0.47 |
| Repealed-code | 6 | 75% | 75% | 100% | 100% | 100% | 1.00 |
| Remedies | 4 | 25% | 62% | 62% | 25% | 75% | 0.31 |

- Every English case has all its expected Provisions in the first five.
- Hindi and remedies Queries retrieve worse. Two cases retrieve none of their expected Provisions: `hi-mta-deposit` and `rem-wages-hi`. The English `rem-wages` finds Code on Wages 17 only at rank 10 and misses 45.
- Repealed-code recall rises from 75% at 10 to 100% over all retrieved because in three cases the Superseding provision is pulled in after the tenth place (rank 11 or 12).

Limits:

- The set is small. One case moves the overall hit figures by about 3 points, and the Hindi or remedies ones by 20 to 25.
- Every listed expected Provision counts as wanted. Where a case lists alternatives, recall reads lower than hit@k.
- All six repealed-code Queries name a section, which is found by direct lookup (hence MRR 1.00), so that category says little about the embeddings.
- These figures are not comparable with the retrieval hit-rate above (which counts what the answer cites) or with the embedding comparison's 23 of 26 (which ranks Provisions in its own way, on 26 cases).

### Grader evaluation

Measures the Grader on its own: how often the Verdict on the retrieved Provisions is the one the golden
case calls for. The Provisions are the ones the retrieval evaluation measures, and the score becomes a
Verdict through the app's own thresholds (correct at 0.7 or more, incorrect at 0.3 or less, otherwise
ambiguous). The scope check, query rewriter, Fallback, generation and Citation check don't run.

```bash
cd backend && python -m legallens.evaluate --retrieval --grader   # needs GOOGLE_API_KEY and a built Corpus
```

It grades the retrieval cases and the 5 poor-retrieval ones (35 of the 41; out-of-scope cases are never
graded), one Gemini call each, throttled by `--per-minute`. It replaces the "Grader evaluation" section of
`backend/evaluation/report.md`, which lists each case's label, score and Verdict. A failed call is
retried, then reported and left out of the Grader figures. A run without `--grader` leaves that section as
it is, as does a run in which no case could be graded.

Each case gets a label from the golden set and what was retrieved, with no hand labelling:

| Label | Cases | A right Verdict |
|---|---|---|
| answerable | at least one expected Provision retrieved | correct |
| uncovered | poor-retrieval (topics the Corpus doesn't cover) | ambiguous or incorrect (either triggers the Fallback) |
| retrieval miss | expected Provisions, none retrieved | not scored; listed with its Verdict |

- **Grader accuracy**: the share of answerable and uncovered cases with a right Verdict.
- **False Fallback rate**: answerable cases whose Verdict is not correct, split into ambiguous (the Provisions are kept and web results added) and incorrect (the Provisions are set aside).
- **False pass rate**: uncovered cases whose Verdict is correct.

Run of 2026-12-01 (`gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`,
`Qwen/Qwen3-Embedding-0.6B`, built Corpus of 3,693 Provisions). All 35 cases were graded: 28 answerable,
5 uncovered, 2 retrieval misses.

| Metric | Result |
|---|---|
| Grader accuracy | 94% (31 of 33) |
| False Fallback rate | 7% (2 of 28): ambiguous 2, incorrect 0 |
| False pass rate | 0% (0 of 5) |

| Label | Correct | Ambiguous | Incorrect |
|---|---|---|---|
| answerable | 26 | 2 | 0 |
| uncovered | 0 | 0 | 5 |
| retrieval miss | 1 | 0 | 1 |

Spot check (there were no false passes):

- Both false Fallbacks are "What can I do?" cases scored 0.50, and in both the label is doubtful: an ambiguous Verdict is defensible.
  - `rem-wages`: of the two expected Provisions only Code on Wages 17 (when wages are due) was retrieved, at rank 10. Section 45, which says where to claim and by when, was not.
  - `rem-deposit`: Model Tenancy Act 11 was retrieved first and says when the deposit is due back, but not where to complain, and it comes from a model Act.
- One retrieval miss looks too generous a pass, and no rate counts it. `hi-mta-deposit` scored 1.00 without Model Tenancy Act 11, which sets the deposit limit and the refund rule. The nearest retrieved text covers deductions from the deposit for repairs (section 15) and the refund of advance payments when a landlord recovers possession (section 24). The other miss, `rem-wages-hi`, scored 0.00.

Limits:

- "Answerable" is a proxy. A retrieved expected Provision may not be enough to answer, and where a case expects several, one may be only part.
- Only 5 cases are uncovered, so one moves the false pass rate by 20 points. One answerable case moves the false Fallback rate by about 4.
- A single run. A call the primary Gemini model cannot serve goes to the fallback model, so one run can mix the two, and the report doesn't say which served a call.
- The 0.7 and 0.3 thresholds are untuned, and this run cannot tune them: every score was 0.00, 0.50 or 1.00, so none came near either one.

### Contract evaluation

Three sample Contracts written for testing (no real personal data) in `backend/fixtures/contracts/`: a
rent agreement with a deposit over the Model Tenancy Act's limit, a job offer with a post-employment
non-compete, and an NDA with a penalty clause and a restriction on other work. Each lists its expected
Flagged clauses (Clause number and the Provision cited) and five cases: Clause-supported,
Contract-silent, a law question, a "should I sign?" refusal and a Hindi Query, each asked in a
conversation of its own. Each also has a `follow_up` case: a Follow-up asked after an earlier Query in the
same conversation. The harness uploads each Contract and asks them through `POST /contracts/stream` and
`POST /contracts/{id}/ask/stream`, then deletes it. A `follow_up` case's Clause references are counted and
checked across all its answers; it is scored on the last one.

```bash
cd backend && python -m legallens.evaluate --contracts --database-url <migrated Postgres it may write to>
```

It needs the same keys as the `/ask` evaluation and a migrated Postgres with pgvector. It does not read
`DATABASE_URL`, so it cannot be pointed at production by accident. It replaces the "Contract evaluation"
section of `backend/evaluation/report.md` only. Likewise, an `/ask`, retrieval or Grader run replaces only
its own results.

- **Flag recall / precision**: an expected flag is found when the brief flags that Clause (or a sub-Clause or parent of it) and cites one of the expected Provisions. Precision is the share of flags the brief returned that were expected, so a legitimate extra flag counts against it.
- **Hallucinated clause references (expected 0)**: Clause numbers or quoted Clause text in the brief or an answer that do not match the stored Clauses. Like citation validity this is a guard, since the app blocks them.
- **Follow-up accuracy**: a refusal for "should I sign?"; for Clause-supported and Hindi Queries, a quoted expected Clause (and Hindi text for Hindi) plus a Gemini judge; for law questions, an expected Provision cited plus the judge; for Contract-silent Queries, the judge; for `follow_up` cases, whichever expected Clause or Provision the case names, plus the judge.

Latest run (2026-11-25, `gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`, Tavily Fallback, full Corpus embedded with `Qwen/Qwen3-Embedding-0.6B`):

| Metric | Result |
|---|---|
| Flag recall | 25% (1 of 4 expected flags found) |
| Flag precision | 33% (1 of 3 returned flags expected) |
| Hallucinated clause references (expected 0) | 0 of 68 checked |
| Follow-up accuracy | 83% (15 of 18 scored) |

By kind: Clause-supported 100%, "should I sign?" refusal 100%, Hindi 100%, Contract-silent 67%, law 67%, `follow_up` 67%.
The three misses are all in the job offer. Its non-compete law case and the `follow_up` case that asks the
same thing were answered from the web Fallback without citing Indian Contract Act 27. Its "Can I work from
home?" case was refused as personal advice: the scope check is not consistent on that Query (3 of 6 repeat
calls refused it, with the reason written in Hindi although the Query is English).

The first-Query cases did not get worse than in the first run (before the Follow-up rewrite): the 12 scored
then are 10 correct in both runs, and the three that failed on rate limits then are now scored and
correct. One miss moved: the job offer's Hindi case is now correct and its work-from-home case is now wrong.

What it shows: the guards hold (no hallucinated clause references) and the conversation behaves, but **flag finding is weak**. Only the rent agreement's deposit flag (Clause 4.1, Model Tenancy Act 11) was found, along with one extra flag on 4.2. The job offer's non-compete (Clause 8.1, Indian Contract Act 27) was missed and the brief flagged a different Clause against an unrelated Labour Code Provision; the NDA's brief returned no flags at all, so both its expected flags were missed. With three Contracts, one flag moves recall by 25 points, and this is a single run. The next step is to look at why the candidate-flag retrieval does not surface Indian Contract Act 27 and 74.
