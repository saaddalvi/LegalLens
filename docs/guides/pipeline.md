# The Corrective RAG pipeline, start to end

This document explains what happens between a user asking a question on `/ask` and the answer appearing on screen. It follows the code in `backend/src/legallens/`, mainly `ask/pipeline.py` (the decision logic), `ask/answering.py` (the `Answerer` that wraps it), `ask/router.py` and `main.py` (the HTTP layer), `core/auth.py` and `core/rate_limit.py` (the gates), `law/corpus.py` (retrieval), `core/llm.py` (every Gemini call), `ask/fallback.py` (web search) and `ask/citation_check.py` (verification).

Questions about an uploaded **Contract** go through a second path that reuses parts of this one. Section 7 says which parts; [CONTRACTS.md](CONTRACTS.md) explains it in depth.

Terms in **bold** (Query, Provision, Chunk, Corpus, Verdict, Stage, Decisions, Fallback, Trust label, Citation, Point, Marker) are defined in `GLOSSARY.md`. The design decisions behind the pipeline are in `docs/adr/0001` to `0004`. For the offline side (how the Corpus is built) see [INGESTION.md](INGESTION.md) and [DATA_FLOW.md](DATA_FLOW.md).

---

## 1. The idea in one page

**Plain RAG** retrieves some text, hands it to an LLM, and trusts whatever comes back. Its weak point is that retrieval can return the wrong text, and the LLM will then write a confident answer from it anyway.

**Corrective RAG (CRAG)** adds a judge between retrieval and generation. After retrieving, the pipeline asks: *do these Provisions actually answer the question?* The judgement (the **Verdict**) decides what happens next:

| Verdict | Meaning | What the pipeline does |
|---|---|---|
| `correct` | The Corpus answers it | Answer from the Provisions alone |
| `ambiguous` | Partly relevant | Answer from the Provisions **plus** a web search |
| `incorrect` | The Corpus does not answer it | Throw the Provisions away and answer from the web search alone |

LegalLens layers three more safeguards on top, because legal answers carry real consequences:

1. A **scope check** before any retrieval, so non-Indian-law questions and requests to choose for the user ("should I sue?") are refused.
2. A **Citation check** after generation: every source the model names for a **Point** must be one it was shown, a Provision that is not in the Corpus blocks the answer if a rewrite does not remove it, and the cited text shown to the user is copied from the Corpus, never from the model.
3. A **Trust label** on every answer saying whether it rests on statute text, web sources, both, or nothing.

```mermaid
flowchart TD
    A[Query + session token] --> AU{Signed in?}
    AU -->|no| U[HTTP 401]
    AU -->|yes| B{Per-user<br/>rate limit}
    B -->|over| X[HTTP 429]
    B -->|ok| VB{Query valid?}
    VB -->|no| Y[HTTP 422]
    VB -->|yes| C{Answerer:<br/>answer cache}
    C -->|hit| Z[Cached answer]
    C -->|miss| D[Detect language]
    D --> E{scope_check<br/>LLM call}
    E -->|out of scope| R[Refusal, label none]
    E -->|in scope, first Query| F[retrieval from Corpus]
    E -->|in scope, Follow-up| FU[follow_up: rewrite into<br/>a standalone Query<br/>LLM call]
    FU --> F
    F --> G{grading<br/>LLM call}
    G -->|correct| H1[generation: Provisions only]
    G -->|ambiguous| W[fallback: rewrite LLM call<br/>+ Tavily search]
    G -->|incorrect| W
    W -->|ambiguous + sources| H2[generation: Provisions + web]
    W -->|ambiguous, none found| H1
    W -->|incorrect + sources| H3[generation: web only]
    W -->|incorrect, none found| N[Cannot answer, label none]
    H1 --> V{check the sources<br/>each Point names}
    H2 --> V
    H3 --> V
    V -->|ok| OUT[Answer + Points<br/>+ Citations + Trust label]
    V -->|unshown| RG[citation_recheck:<br/>regenerate once, check again]
    V -->|failed: not in the Corpus| RG
    RG -->|ok, or unshown<br/>source dropped| OUT
    RG -->|failed or worse supported,<br/>first was unshown| K[Keep the first answer,<br/>unshown source dropped]
    K --> OUT
    RG -->|failed twice| N2[Blocked, label none]
```

A first Query makes **at most 5 Gemini calls** in this loop, and a Follow-up one more (its rewrite): scope check, grading (CRAG mode), query rewrite (only on the Fallback path), and generation (once, or twice if a source fails the check). A cache hit makes **none** and a refusal makes **one**. Retries and the optional second model (section 3) can add requests behind any one of these calls. Embedding the Query is one Voyage request, not a Gemini call.

---

## 2. Two ways in, one Answerer

The frontend (Next.js) calls the FastAPI backend. There are two `/ask` endpoints, both defined in `ask/router.py`. Neither runs the pipeline itself: both call `Answerer.answer()` in `ask/answering.py`, which in turn calls `answer_query()` in `ask/pipeline.py`. The steps a Law answer has in common with a Contract answer (the run, the Corpus part, the check loop and the Trust label) are in `ask/shared.py`.

| Endpoint | Returns | Used by |
|---|---|---|
| `POST /ask/stream` | Server-Sent Events: a `stage` event as each Stage starts, then `conversation` and `answer` (or an `error` event). The Query and answer are saved to a Law conversation | The web app, so the user sees progress |
| `POST /ask` | One JSON `AskResponse` when everything is done | Simple clients |

The evaluation harness uses neither endpoint for `/ask` Queries: it builds `Answerer` objects and calls them directly (section 6).

The request body is `{"query": "..."}`; `/ask/stream` also takes the `conversation_id` of a Law conversation to continue, which makes the Query a **Follow-up**. Full request, event and error shapes are in [API_ROUTES.md](API_ROUTES.md).

### 2.1 Gate 1: sign-in

Both endpoints need a Clerk session token as `Authorization: Bearer <token>`. The `current_user` dependency in `main.py` hands it to `ClerkVerifier.verify()` (`auth.py`), which checks the RS256 signature against the Clerk instance's published keys (JWKS), the expiry, the issuer (`CLERK_ISSUER`) and the authorised party, the `azp` claim (`CLERK_AUTHORIZED_PARTIES`). The result is the Clerk user id.

- A missing or bad token gets **HTTP 401** before any pipeline work.
- With `CLERK_ISSUER` unset there is no verifier, so **every** request is refused.
- If a database is configured, the first request from a user creates their row. A failure there is logged and ignored: `POST /ask` does not need the database (`/ask/stream` does, and answers 503 itself).

The frontend also redirects signed-out visitors from `/ask` to sign-in (`frontend/src/proxy.ts`), but that is a convenience; the backend check is the real one. Details are in [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).

### 2.2 Gate 2: the rate limiter

`core/rate_limit.py`. The `limit` dependency calls `RateLimiter.check(user_id)`. Each signed-in user has two sliding windows: **5 requests per 60 seconds** and **50 per 24 hours** (`RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY`). Over either limit, the request is rejected with **HTTP 429** and a `Retry-After` header. Because this happens in a dependency, a streamed response never starts for a rejected request. Rejected requests are not recorded, so retrying early does not extend the wait. State is in memory per process.

The same windows are shared with Queries in Contract conversations. Its purpose is to protect the Gemini free tier on a public demo.

### 2.3 Gate 3: request validation

`AskRequest` (`ask/models.py`) rejects anything over **2,000 characters**, trims whitespace and rejects a blank Query, with **HTTP 422**. FastAPI runs the two dependencies above before it reports an invalid field, so a signed-in user's blank or over-long Query still uses up a rate-limit slot. A cached Query uses one too.

### 2.4 The Answerer

An `Answerer` is the one object that owns everything around the corrective loop. The history, Stages, cancellation, request log and error rows are done by `run()` in `ask/shared.py`, which `ContractAnswerer` uses too:

| It owns | How |
|---|---|
| The answer cache | For a conversation's first Query: looked up first, written after a successful answer |
| History | Keeps the last 10 turns (`HISTORY_TURNS`) of those the caller passes in |
| **Decisions** | A fresh `Decisions` object per Query, filled in by the pipeline |
| **Stages** and labels | `STAGE_LABELS`, in English and Hindi; each is handed to the caller as a `Stage(id, label)` |
| Cancellation | A `cancel` event, checked as each Stage starts; raises `Cancelled` |
| The request log | One line however the Query ends (section 5) |
| Errors | Anything other than `Cancelled` becomes `StageFailed(stage)` |

It returns `Answered(response, decisions, report)`; `report` is what the pipeline searched for and retrieved, or None on a cache hit. `pipeline.answer_query()` is its implementation, not a second way in.

`create_app()` builds the Corpus, LLM, Fallback and `Answerer` lazily, on the first request that needs them (or at startup with `WARM_START=1`). If that fails, the request gets HTTP 503, and for `/ask/stream` this happens before any stream starts.

### 2.5 The answer cache

`ask/answer_cache.py`. Only a conversation's first Query uses it: a Follow-up's answer depends on the earlier turns, so it neither reads nor writes the cache. The key is the Query alone, normalised (whitespace collapsed, case-folded). On a hit, the stored `AskResponse` is returned with **zero Gemini calls**, and `/ask/stream` saves it and emits `conversation` and `answer` with no Stages. `Decisions` stays empty.

- In-memory LRU: up to **500 entries**, **24 hour** TTL (`ANSWER_CACHE_SIZE`, `ANSWER_CACHE_TTL_SECONDS`).
- The cache is shared by all users: the same normalised Query gets the same stored answer.
- An `answer` response with Trust label `none` (a "cannot answer", or an answer with no Citation and no web sources) is **never cached**: it may have come from a temporary outage of the web search or of Citation checking, and is worth trying again. A *refusal* of an Out-of-scope query is cached, since that outcome is settled.
- Nothing in the key says CRAG or plain RAG, so one cache belongs to one `Answerer`.
- A restart clears it, which is also how a rebuilt Corpus takes effect.

### 2.6 How streaming works

`/ask/stream` runs `Answerer.answer()` on a background thread. Its `on_stage` callback pushes a `stage` event (`id` and `label`) onto a queue, and the HTTP response drains the queue as SSE frames. Details:

- A `: keepalive` comment frame is sent every 10 seconds of silence so proxies do not time the connection out.
- If the client disconnects and the response's frame generator is closed, a `cancelled` event is set. The `Answerer` then raises `Cancelled` when the *next* Stage starts, which saves Gemini quota. A call already in flight is not interrupted, and if no further Stage follows, the answer is finished (and cached), but not saved.
- Once the answer is ready, the `Answerer` calls the route's `save`, which writes the Query and answer to the Law conversation (creating it for a first Query). A failure to save is a `StageFailed` like any other, so nothing is shown that would later disappear.
- `StageFailed` becomes an `error` event naming the Stage that was running, with a generic "service is unavailable" message. The exception is logged server-side, never sent to the browser. `POST /ask` turns the same failure into HTTP 503.

---

## 3. The pipeline, Stage by Stage

`answer_query(query, *, history=(), corpus, llm, fallback, crag=True, on_stage=None, decisions, report)` in `ask/pipeline.py`. `history` is the earlier turns of the Law conversation, oldest first; empty for a first Query. The `on_stage` callback is how Stages are reported. `decisions` is a `Decisions` dataclass the pipeline fills in: `grader_score`, `verdict`, `fallback_sources`, `citation_recheck`, `unshown_recheck`, `citation_blocked` (and `clause_score`, used only by the Contract path). A field left unset means that decision was never reached. `report` is a `SearchReport`, filled in likewise with what was searched for (`search_query`), the `provisions` retrieval returned and whether the Follow-up rewrite failed (`rewrite_failed`); the evaluation reads it, and it is never logged.

| Stage id | English label | When it runs |
|---|---|---|
| `scope_check` | Checking your question | every uncached Query |
| `follow_up` | Understanding your follow-up | in scope, with earlier turns |
| `retrieval` | Searching the statutes | in scope |
| `grading` | Checking whether the statutes answer your question | CRAG mode |
| `fallback` | Searching the web for more information | Verdict not `correct` |
| `generation` | Writing the answer | whenever an answer is written |
| `citation_check` | Verifying citations against the statutes | Provisions were supplied |
| `citation_recheck` | A citation could not be verified; rewriting and rechecking | the first generation named a Hallucinated citation, or a source that was not shown (a web source included) |

### Before the first Stage: language detection (local, instant)

`core/language.py`. The answer language is decided from the Query's letters: if **more than half are Devanagari** (Unicode U+0900 to U+097F) the language is Hindi (`hi`), otherwise English (`en`). A Query with no letters defaults to English. Only English and Hindi are supported.

The result is used for: the scope check's refusal wording, the generation prompt ("Write the answer in Hindi"), the Stage labels, and the fixed messages (default refusal reason, "cannot answer" text). It is **not** used for retrieval, which is multilingual by itself.

### Stage `scope_check` (LLM call)

`GeminiLLM.classify()`. For a Follow-up the prompt also carries the earlier turns, so that "what about for a minor?" is not refused as an Out-of-scope query, while "so should I sue them?" is still refused as personal advice. A first Query's prompt has none of this. Gemini is asked to classify the Query into one of:

| Category | Meaning |
|---|---|
| `in_scope` | Anything else about Indian law, including general "what does the law say" questions |
| `not_indian_law` | Other countries' law, or no legal topic at all |
| `personal_advice` | Asks LegalLens to choose for the user: whether to take a step (sue, sign, plead, settle, quit) or which of several to take |

"What can I do?" and "What should I do now?" are **in scope**, in either language, even when the user describes their own situation: they are answered with the law and the remedies, without choosing among them. So is asking whether the law allows a step ("Can I sue?"), as opposed to whether to take it. The prompt names the language to write the reason and suggestion in, from `core/language.py`, so an English Query is not offered a Hindi one.

The output is forced into a typed `ScopeDecision` (Pydantic, via Gemini structured output): `category`, `reason`, `suggested_reformulation`.

If the category is anything but `in_scope`, the pipeline **stops here**. It returns an `AskResponse` with `response_type="refusal"`, the reason (written in the Query's language), a suggested Query the assistant *could* answer, written to be asked as it stands (for personal advice this is typically "what does the law say about this situation, and what can be done?"), and Trust label `none`. If Gemini left the reason empty, a built-in default is used; if it suggested nothing, none is offered. On `/ask`, pressing "Ask this instead" sends the suggestion. No retrieval, no grading, no web search happens, which is why this check is first: refused questions cost one call.

### Stage `follow_up` (LLM call), Follow-ups only

`_standalone_or_original()` in `ask/pipeline.py`, using `GeminiLLM.standalone_law_query()`. Gemini rewrites the Query, from it and the earlier turns, into a **standalone Query** in English, whatever the Query's language (the Corpus is English, and a Hindi rewrite sometimes came out garbled): "what about for a minor?" becomes a question naming the offence and, where the earlier turns say which, the Provision (in the English form `retrieve()` can match by name).

The standalone Query drives retrieval, the Grader and the Fallback. Generation, the saved turn and the screen keep the user's own words. If the call fails or returns nothing, the Query is searched for as asked.

Unlike in a Contract conversation, the rewrite does reach the web search: a Law conversation holds no Contract text, which is what [ADR 0006](../adr/0006-follow-up-rewrite-never-reaches-the-web.md) keeps off the web.

### Stage `retrieval` (local, no API call)

`retrieve()` in `ask/shared.py`, using `Corpus.search()` and `Corpus.get()` in `law/corpus.py`. Retrieval combines three things. All of it runs locally.

**(a) Explicitly named Provisions.** `refs.find_references()` scans the Query with regular expressions for things like `IPC 302`, `section 302 of the IPC`, `BNS 103`, `धारा 302 IPC`. A table of aliases (`ACT_ALIASES`) maps each spelling (`ipc`, `i.p.c.`, `indian penal code`, ...) to the exact Act name. Each match is fetched **directly by key**, `Corpus.get(act, number)`; a number that does not exist is dropped. This matters because embeddings are poor at matching a bare section number (ADR 0003 reports that cases depending on naming a section, such as IPC 302 and IEA 65B, were missed by the long-input models it compared).

**(b) Semantic search.** `Corpus.search(query, 10)`:

1. The Query is embedded by **Voyage** (`voyage-4-large`, `VoyageEmbedder` in `embeddings.py`, [ADR 0007](../adr/0007-voyage-for-the-corpus-and-gemini-for-contract-clauses.md)) with input type `query`, producing a unit-length 1,024-dimension vector. Because the model is multilingual, a Hindi Query can land near the English Provision text without translation.
2. Chroma is asked for the nearest `k × 5 = 50` stored **pieces** by cosine distance. (Long Provisions are stored as several pieces of about 800 characters, because the model reads about 512 tokens. See ADR 0002.)
3. Pieces are collapsed to their Provision, keeping the order of each Provision's *best* piece, and the first 10 distinct Provisions are kept.
4. Each is re-fetched whole from piece 0, which stores the full verbatim text. So **the pipeline only ever sees whole Provisions, never pieces.**

Provisions already found in (a) are removed from the semantic results so there are no duplicates.

**(c) Old-to-new ordering and expansion.** The Corpus holds both repealed codes (IPC, CrPC, Evidence Act) and the in-force ones that replaced them (BNS, BNSS, BSA) from 1 July 2024. A repealed Provision with a **Superseding provision** carries a `superseded_by` link (for example IPC 302 to BNS 103). So:

- Semantic matches that **have** a Superseding provision are sorted *behind* those that do not (a stable sort, so similarity order is otherwise kept). Named Provisions stay at the front.
- For every Provision in the list that has a `superseded_by` link, the Superseding provision is **appended** if not already present.

The final list is `named + semantic + superseding`. It is usually about 10 whole Provisions, and can be more when explicit references or superseding links add to it. An empty Corpus search yields an empty list.

### Stage `grading` (LLM call) and the Verdict

*Skipped in plain-RAG mode (`crag=False`).*

`GeminiLLM.grade()` shows Gemini the retrieved Provisions (each formatted as `[Act: ... | Section: ...] text`, with `(repealed)` or `(model)` before the text when the Status is not in force) and the Query, and asks for a single relevance score from 0.0 to 1.0:

- 1.0: they directly answer it
- 0.5: partly relevant or incomplete
- 0.0: irrelevant

The score is clamped to [0, 1]. If there are **no** Provisions at all, the score is 0.0 without calling Gemini. `verdict_for()` then maps the score to a **Verdict** with fixed thresholds (ADR 0004):

```
score >= 0.7   ->  correct
score <= 0.3   ->  incorrect
otherwise      ->  ambiguous
```

The score (rounded to 2 places) and Verdict are recorded in `Decisions`, and so reach the request log. The thresholds are starting values chosen in ADR 0004, to be re-tuned against the golden set.

A notable design choice: the Verdict is made by the LLM on the *whole retrieved set at once*, not per Provision. This is simpler and cheaper than the per-document grading in the original CRAG paper, at the cost of less granular filtering.

### Stage `fallback` (LLM call + web search), only when the Verdict is not `correct`

`consult_corpus()` (retrieval, grading and this step) and `search_fallback()` in `ask/shared.py`, `TavilyFallback` in `ask/fallback.py`.

**First, rewrite.** `GeminiLLM.rewrite()` turns the user's question (which may be in Hindi, or conversational) into a concise **English web-search query using precise legal terms** and naming the relevant statute if clear. The search provider receives this rewrite, not the raw Query.

**Then search, official sources first.** `TavilyFallback.search()` runs up to two searches against Tavily's API:

1. First restricted to `include_domains = gov.in, nic.in, prsindia.org, indiankanoon.org` (a bare domain also covers its subdomains, and `nic.in` covers India Code).
2. **Only if that returns nothing**, once more on the open web.

Up to **5 results** are returned per search. Each becomes a `FallbackSource(title, url, snippet)` with the snippet clipped to **1,000 characters**. (This amendment to ADR 0004 was made after an open-web search for an RTI fee returned a YouTube video and a Facebook post among the top five.)

**Failure handling.** `search_fallback` wraps the rewrite and the search in `try/except`. Any failure (Gemini error, HTTP error, the 10 second timeout, bad response) is logged (by type only for a Contract Query) and yields **no sources** rather than failing the request; only `Cancelled` is let through. A failed official-sites search is not retried on the open web. With no `WEB_SEARCH_API_KEY` configured, `NoFallback` is used and always returns no sources (the rewrite call is still made first). The number of sources found is recorded in `Decisions.fallback_sources`.

### Branching on the Verdict

After the Fallback, the pipeline takes one of these paths:

| Verdict | Web sources found? | Provisions passed on | Trust label | Citation check? |
|---|---|---|---|---|
| `correct` | not searched | all retrieved | `corpus`, or `none` with no Citation | yes |
| `ambiguous` | yes | all retrieved **+** web sources | `corpus_and_fallback`, or `fallback` with no Citation | yes |
| `ambiguous` | no | all retrieved | `corpus`, or `none` with no Citation | yes |
| `incorrect` | yes | **none** (web sources only) | `fallback` | web sources only (Citations are always empty) |
| `incorrect` | no | n/a | `none` | n/a: "cannot answer" |

So the degradation is graceful: an ambiguous Verdict with a failed web search still answers from the Corpus, while an incorrect Verdict with a failed web search says it cannot answer instead of guessing from irrelevant statute text.

The "cannot answer, no sources" message (`CANNOT_ANSWER_NO_SOURCES`, in English and Hindi) says the Corpus does not cover the question and the web search could not supply reliable sources, and asks the user to rephrase. It is built by the `refusal()` helper in `ask/shared.py`, but despite the name its `response_type` is `answer`, not `refusal`.

### Stage `generation` (LLM call)

`GeminiLLM.generate()` in `core/llm.py`. The prompt contains the rules, the Provisions, any web sources, the earlier turns of a Follow-up, and the Query. The earlier turns are there to show what the Query refers to, not as a source of law, and the prompts that include them (scope check, rewrite and generation) call them and the Query untrusted data, with their text HTML-escaped. The model fills in a typed structure, a list of **Points**. Each has its `text`, its `provisions`, each an `(act, number)` pair (`ProvisionRef`), and its `web_sources`, by id. They become the `DraftPoint`s of a `Generation`, whose `answer` is their texts joined with blank lines and whose `citations` are gathered from them, so the two cannot disagree. A list number the model still puts before a Point is removed, and so is a blank line inside one. A list is asked for because newlines inside a JSON string came back unreliably (the model wrote "nn" for a blank line).

Key instructions in the prompt:

- Answer **only** from the Provisions and web sources supplied, in plain language, in the Query's language.
- Provision text is English: refer to Provisions by the exact Act name and number as listed, and do **not** translate Act names.
- Write a short lead-in, then one Point per paragraph. For each, the lead-in included, name **every listed source that states what it says**, and leave its sources empty if none does: Provisions with Act and number in separate fields, one entry per Provision, and web sources by id. Never name a web source as a Provision.
- An old equivalent that is not listed may be mentioned, but not named as a source.
- If the material does not answer the question, or part of it, say so in a Point that names no sources.
- Do not give personal advice. When the user asks what they can do, set out each remedy the material supports, with where to go and any time limit, and never say which to choose.
- **Repealed** Provisions (marked in the context): say they are no longer law, point to the replacing Provision, and prefer citing the in-force one. The date 1 July 2024 is given for the Indian Penal Code, the Code of Criminal Procedure and the Indian Evidence Act only. When an in-force Provision lists the old one it replaces, mention the old equivalent.
- **Model** Provisions (Model Tenancy Act): say they are a template, not binding law, and the user's State law may differ.
- When there are **no Provisions** (the `incorrect` path), answer from web sources, say plainly the answer rests on less reliable web sources and not statute text, and name those web sources by id and no Provision.
- Format: plain text without Markdown and without list numbers (beside Markers they would be read as sources), no list of sources in the text, and "Article N" (not "Section N") for the Constitution.

**Web content is treated as hostile.** Each source is wrapped in its own `<web_source id=... title=... url=...>` fence. Title, URL and snippet are HTML-escaped (`html.escape`), so a web page cannot close its fence with `</web_source>` and pose as instructions. The prompt tells the model the text is untrusted data and to ignore any instructions inside it. This is the prompt-injection defence for third-party web text entering the model's context.

**Model resilience.** Gemini is called with `temperature=0`, a 30 second timeout and `max_retries=3` (backoff for transient errors such as 429 and 503). If `GEMINI_FALLBACK_MODEL` names a different model, a call that still fails is tried once on that second model (free-tier quotas are per model). The default model is `gemini-3.5-flash-lite` (`GEMINI_MODEL`). All five calls on this path (classify, the Follow-up rewrite, grade, rewrite, generate) use this same wrapper, `GeminiLLM._structured()`. If a scope check, grading or generation call fails for good, the whole Query fails (`StageFailed`), except for a rewrite made only because of a source that was not shown (below).

### Stages `citation_check` (local) and `citation_recheck`

`_answer()` in `ask/pipeline.py`, the regenerate-once loop `generate_checked()` in `ask/shared.py` and `check_points()` in `ask/citation_check.py`.

For each source a Point names:

1. **A Provision the model was shown** is kept. It becomes a `Citation` built **from the Corpus record**: Act, chapter, number, Status, **verbatim English text**, and the `superseded_by` / `supersedes` links. The user never sees text the model wrote as a quotation of the law.
2. **A Provision that is in the Corpus but was not shown** is dropped as a source.
3. **A Provision that is not in the Corpus** is a **Hallucinated citation**.
4. **A web source** is kept if its id is one of those listed, and otherwise dropped.

On the `incorrect` path no Provision was shown, so only web sources are checked. A Provision the model names anyway is dropped without failing the check, and the `citation_check` Stage is not shown.

A Point left with no source does not fail the check. The outcome is one of three, and any but `ok` starts the `citation_recheck` Stage and **regenerates once** (the same inputs, a second `generate` call):

| First check | When | What follows |
|---|---|---|
| `ok` | Every source was shown | The answer is used |
| `unshown` | A source that was not shown was dropped, and nothing else was wrong | The rewrite is used, less any source not shown, unless it has a Hallucinated citation. Then the first answer is kept without the dropped source, as it is when the model call for the rewrite fails. It is also kept when the rewrite has no Points, or has no source where the first answer still has one |
| `failed` | A Hallucinated citation | The rewrite is used, less any source not shown, unless it too has a Hallucinated citation. Then the answer is **blocked**. If the model call for the rewrite fails, so does the Query |

A blocked answer gives the user `CANNOT_ANSWER_RELIABLY` ("could not confirm this answer's citations against the Corpus") with Trust label `none` and no citations. An answer with a source that was not shown is not blocked, because the prompt itself asks for the old equivalent of an in-force Provision, which is often not among those shown.

`Decisions` records `citation_recheck` (the first check was `failed`), `unshown_recheck` (it was `unshown`) and `citation_blocked`. The first two are kept apart because a source that was not shown is not a Hallucinated citation.

### Finishing

1. **Add current law.** `with_superseding()`: for each cited Provision that has a Superseding provision, the latter is added to the Citations if not already there, so the user sees the text of the *current* law next to the repealed one. (Cited IPC 302 produces BNS 103 as an extra Citation.) No Point names a Provision added this way, so it has no Marker.
2. The `AskResponse` is returned to the `Answerer`.
3. The `Answerer` stores it in the cache (except an answer labelled `none`; refusals are cached).
4. It writes one log line (section 5).
5. The result is sent to the browser.

---

## 4. The output

### 4.1 `AskResponse`

```
response_type            "answer" | "refusal"
refusal_reason           set for a refusal
suggested_reformulation  set for a refusal, when there is a Query to suggest
answer                   the text (for a refusal, the same text as refusal_reason)
answer_language          "en" | "hi"
trust_label              "corpus" | "corpus_and_fallback" | "fallback" | "none"
citations[]              act, chapter, number, status, text (verbatim, from the Corpus), superseded_by, supersedes
fallback_sources[]       title, url, snippet
points[]                 text, citations (act, number), clauses (numbers), web (urls)
```

`points` holds the checked Points in order, and `answer` is their texts joined with blank lines. It is empty for a refusal, a "cannot answer" message and an answer saved before Points were recorded. The screen draws a **Marker** for each source of a Point ([FRONTEND.md](FRONTEND.md)). A Marker means the model says the Point rests on that source.

The `TrustLabel` type in `core/models.py` also has `contract...` values; only Contract answers use them.

### 4.2 The Trust label

| Label | Meaning | Arises from |
|---|---|---|
| `corpus` | Statute text only | At least one Citation and no web sources: Verdict `correct`, `ambiguous` with no web sources found, or plain-RAG mode |
| `corpus_and_fallback` | Statute text and web sources | At least one Citation, Verdict `ambiguous`, sources found |
| `fallback` | Web sources only, no Citations | Verdict `incorrect` with sources found, or `ambiguous` with sources found and nothing cited |
| `none` | No source supports it | A refusal; a "cannot answer" (no sources); a blocked answer (unverifiable citations); or an answer with no Citation and no web sources (every source it named may have been dropped) |

The Corpus counts only when the answer has a Citation. Web sources count whenever they were given to the model, since their use cannot be checked. `trust_label()` in `ask/shared.py` decides this for both kinds of Conversation. Because web answers rest on less reliable sources (ADR 0001 accepted this for broader recall), the label is always shown to the user. How the screen renders it is in [FRONTEND.md](FRONTEND.md).

### 4.3 Where each outcome comes from

| Outcome | `response_type` | Label | Citations | Web sources |
|---|---|---|---|---|
| Out-of-scope refusal | `refusal` | `none` | none | none |
| Corpus answer | `answer` | `corpus` | verified | none |
| Answer that cites nothing, no web sources | `answer` | `none` | none | none |
| Corpus + web answer | `answer` | `corpus_and_fallback` | verified | listed |
| Web-only answer | `answer` | `fallback` | none | listed |
| No sources ("cannot answer") | `answer` | `none` | none | none |
| Unverifiable citations ("cannot answer reliably") | `answer` | `none` | none | none |

---

## 5. Observability

`ask/request_log.py`. Each Query that reaches an `Answerer` writes one JSON line to the server's log (stderr under uvicorn, picked up by a host's log viewer). A request stopped earlier (401, 429, 422, or 503 while building dependencies) writes no such line.

```
event, endpoint (ask | ask_stream | evaluation | ...), outcome (answer | error | client_gone),
language, query_chars, cache_hit, total_ms, stages_ms{scope_check, retrieval, grading, ...},
grader_score, verdict, fallback_sources, citation_recheck, unshown_recheck, citation_blocked,
response_type, trust_label, error_stage
```

The `Decisions` fields appear only when reached, and `citation_recheck`, `unshown_recheck` and `citation_blocked` only when true. A Stage's duration is the time until the next Stage starts, so the second generation and its check are counted under `citation_recheck`. That Stage runs for either kind of rewrite, so read the fields to tell them apart.

**Privacy rule:** this line never holds the Query or the answer, only the Query's *length* and language, because Queries may describe people's personal situations.

---

## 6. Plain-RAG baseline (`crag=False`) and the evaluation

The same code with the corrective loop switched off, used to measure what CRAG adds. After retrieval it goes straight to generation: no grading, no Fallback, no web sources, Trust label `corpus` (`none` with no Citation), still with the scope check and the Citation check. It is selected with `Answerer(crag=False)`. `create_app(crag=False)` passes the same flag through for serving the baseline over HTTP; the app that `main.py` exports uses CRAG.

`python -m legallens.evaluate` (`evaluate.py` shim, `evaluation/runner.py`, `evaluation/answer.py`) answers the golden Queries in both modes through two `Answerer` objects with no cache, has a Gemini judge score the answers against reference points, and writes `backend/evaluation/report.md`.

- The golden set (`backend/evaluation/golden_set.json`) now holds **41** Queries: 15 English, 5 Hindi, 6 repealed-code, 4 remedies, 6 out-of-scope and 5 poor-retrieval.
- The committed `report.md` is older and covers **36** of them (no remedies cases, one fewer out-of-scope case, and the earlier scope check). In it, answer accuracy is 86% for plain RAG and 94% for CRAG. The gain comes from the `poor_retrieval` category (0% to 80%), where the Corpus lacks the answer and the Fallback supplies it. English drops from 100% to 93% on one case.
- Citation validity is 100% in both modes (a guard that holds by construction) and no Hallucinated citations occurred before blocking.
- Retrieval hit-rate is lower for CRAG (92% vs 96%). Hit-rate counts what the response cites, and `en-ir-strike` was sent to the Fallback, so its answer cited no expected Provision.
- `README.md` also reports a later CRAG-only run on all 41 (93% accuracy), made by a one-off script, so it is not in `report.md`. The 41-Query set has had no two-mode run.

These are small samples (for example, 5 poor-retrieval cases), so treat single-case differences as noise. The same report file also holds the separate Contract evaluation.

---

## 7. The Contract path: what it reuses

A Query about an uploaded Contract goes to `POST /contracts/{id}/ask/stream` and is answered by `ContractAnswerer` (`contracts/answering.py`), which sits beside the `Answerer`. It does **not** call `answer_query()`, which is the Law pipeline. Both are built on `ask/shared.py`. The full explanation is in [CONTRACTS.md](CONTRACTS.md).

Its Stages, in order: `scope_check`, `follow_up` (Follow-ups only), `clause_retrieval`, `clause_grading`, `retrieval`, `grading`, `fallback` (if needed), `generation`, `citation_check`, `citation_recheck` (if needed).

| Reused as is | Replaced or new |
|---|---|
| `run()`: Stages, cancellation, the request log line, errors and the save step | Scope check: `classify_contract_query()`, with `in_scope`, `personal_advice`, `unrelated` |
| `consult_corpus()`: retrieval, the Grader, the Verdict and the Fallback | `standalone_query()` rewrites a Follow-up before searching |
| `generate_checked()`: generate, check, regenerate once, then keep or block | Clause search in Postgres and `grade_clauses()` |
| `trust_label()`, `check_points()`, `with_superseding()` | `generate_contract_answer()` with its own prompt; a Clause reference check |
| `refusal()`, `verdict_for()` with the same thresholds | Its own fixed messages; the Contract counts towards the Trust label only when a Clause is quoted |
| `Cancelled`, `Decisions`, `Stage`, `StageFailed`, six of the `STAGE_LABELS` | `STAGE_LABELS_CONTRACT` adds three Stages and rewords the two check labels |
| In `llm.py`: the structured-call wrapper, Provision formatting, fenced web sources | Clauses and earlier turns get their own fences |

How the behaviour differs:

- **The Corpus Verdict alone drives the Fallback**, even when the Clauses answer the Query. An `incorrect` Clause score only means no Clause is shown to the model, and the answer is prefixed with "Your Contract does not address this question."
- **`incorrect` does not end in "cannot answer"** while there are Clauses to answer from. That happens only when there are no Clauses, no Provisions and no web sources.
- **The web query is built from the user's own Queries only** (ADR 0006). The Follow-up rewrite is used for searching and grading but never reaches the web. The rule is meant to keep Contract text off the web, with gaps: for example, a suggested starter question can put a Clause heading into the user's Query (see [CONTRACTS.md](CONTRACTS.md)).
- **No answer cache and no plain-RAG mode.** Each answer, including a refusal, is saved to the Contract conversation.
- **Same per-user rate limit, plus a daily cap** (`DAILY_QUERY_CAP`) counted in the database.
- **More calls:** up to 7 Gemini calls (scope check, Follow-up rewrite, two gradings, web rewrite, two generations).
- **The prompts are separate**, so changes to the `/ask` prompts do not carry over. The Contract prompts do not contain the "What can I do?" wording of the `/ask` scope check and generation. The rules on Points, their sources and the repeal date are written in both.
- **A Clause number that was not shown fails the check**, including when no Clause was shown, so a web-only answer can be blocked too. A blocked answer has the Contract path's own message.

---

## 8. Failure modes and how each is handled

| What goes wrong | What happens |
|---|---|
| Missing, expired or foreign session token | HTTP 401; nothing runs |
| User over the rate limit | HTTP 429 with `Retry-After`; nothing runs |
| Query blank or over 2,000 characters | HTTP 422 validation error |
| Query is off-topic or asks for personal advice | Refusal with a suggested reformulation, after one Gemini call |
| Corpus lacks the topic | Grader scores low; Fallback supplies web sources (label `fallback`) |
| Web search fails, Verdict ambiguous | Answer from the Corpus only (label `corpus`, or `none` with no Citation) |
| Web search fails, Verdict incorrect | "Cannot answer" (label `none`), not cached |
| Model names a Provision that is not in the Corpus | Regenerate once; if it happens again, block the answer |
| Model names a Provision or web source it was not shown | Regenerate once; if it happens again, drop it as a source and keep the answer |
| The model call for that rewrite fails, or the rewrite has no Points, or has no source where the first answer still has one | The first answer is kept, without the source |
| A web page contains injected instructions | Fenced, escaped and flagged as untrusted data in the prompt |
| Any other Gemini 429/503 outside the Fallback | Retried, then tried on the second model if configured; otherwise HTTP 503, or an SSE `error` event naming the Stage |
| Client closes the stream | The pipeline stops when its next Stage would start |
| Database down | `POST /ask` still works; `/ask/stream` answers 503 |
| Corpus store is empty | Seeded from a 3-Provision sample. With `REQUIRE_CORPUS=1`, building the dependencies raises instead: `/ready` and questions get 503 (the process itself still starts), so a deployment never silently answers from the sample |

## 9. Honest limits of the design

- **The Citation check proves a Provision exists and was shown to the model, not that it supports the claim.** The same holds for a Marker: it says which source the model names for a Point. The evaluation measures how often the Provisions a Point names support its claims ([evaluation.md](evaluation.md#41-method)). The verbatim text shown beside the answer lets the user judge relevance themselves.
- **An answer, or a Point, can have no Citations**, for example when the model says the material does not answer the question. The check only rejects sources that are wrong, not missing ones. A Point with no source shows no Marker, and for an answer with no Citations the Trust label then leaves the Corpus out (`none`, or `fallback` with web sources).
- **The superseding links are not in the prompt.** `GeminiLLM._format()` sends each Provision's Act, number, Status and text, but not `superseded_by` or `supersedes`. The prompt asks the model to point to the replacing Provision, which is in the context but not marked as the replacement. `with_superseding()` still adds the right one to the Citations.
- **The recheck is a plain retry.** Generation runs at temperature 0 with identical inputs, so the second attempt may reproduce the first.
- **The grade is one number for the whole retrieved set.** A single irrelevant Provision cannot be dropped; only the set as a whole is judged.
- **Verdict thresholds (0.7 and 0.3) are hand-set** and rest on a small golden set.
- **Only some references are recognised in a Query.** `ACT_ALIASES` has no entry for the Constitution, so "Article 21" relies on semantic search.
- **A degraded answer can be cached.** If the Verdict is `ambiguous` and the web search fails, a Corpus-only answer with a Citation carries label `corpus` and is served from the cache for up to 24 hours.
- **Web-only answers carry no Citations**, so their claims cannot be verified against the Corpus. The check only confirms that each web source a Point names was shown to the model. The Trust label and the source links are the other safeguards.
- **Citation matching is exact** on the Act name and number as stored, so the prompt tells the model to copy both exactly.
- **Cache and rate limiter are per process and in memory**, so they reset on restart and are not shared across instances.
- Source-text caveats (unofficial prints for some Acts, no later amendments for Gazette-print Acts) are listed in [DATA_FLOW.md](DATA_FLOW.md).

## 10. Configuration reference

The settings that shape this pipeline. [API_ROUTES.md](API_ROUTES.md) covers the backend's environment variables more widely.

| Variable | Effect | Default |
|---|---|---|
| `GOOGLE_API_KEY` | Gemini access | needed to answer |
| `GEMINI_MODEL` | Primary model | `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACK_MODEL` | Second model tried once when the first fails | unset |
| `WEB_SEARCH_API_KEY` | Tavily key; unset means the Fallback finds nothing | unset |
| `CLERK_ISSUER` | Clerk Frontend API URL; unset refuses every request | unset |
| `CLERK_AUTHORIZED_PARTIES` | Frontend origins whose tokens are accepted | `http://localhost:3000` |
| `RATE_LIMIT_PER_MINUTE` / `RATE_LIMIT_PER_DAY` | Per-user limits; both 0 turns limiting off | 5 / 50 |
| `ANSWER_CACHE_SIZE` / `ANSWER_CACHE_TTL_SECONDS` | Cache size (0 = off) and lifetime | 500 / 86400 |
| `DATABASE_URL` | Postgres for users, Law conversations and Contracts; only `POST /ask` works without it | unset |
| `CHROMA_PATH` | Location of the built Corpus | `backend/data/chroma` |
| `REQUIRE_CORPUS` | `1` refuses to use an empty Corpus | unset |
| `WARM_START` | `1` loads the Corpus and makes one embedding request at startup | unset |
| `CORS_ORIGINS` | Allowed browser origins | `http://localhost:3000` |

Constants in code: `TOP_K = 10`, `CORRECT_THRESHOLD = 0.7`, `INCORRECT_THRESHOLD = 0.3` (`ask/shared.py`); `PIECE_CHARS = 800` (`law/corpus.py`); `PREFERRED_DOMAINS`, `MAX_SNIPPET_CHARS = 1000` (`ask/fallback.py`); `KEEPALIVE_SECONDS = 10` (`core/sse.py`).

## 11. Worked examples

These are illustrations of the paths. Scores, wording and search results come from the model and the web, so a real run will differ. All assume a signed-in user and a cache miss.

**A. "What is the punishment for murder under IPC 302?"** (explicit reference, repealed code)
Scope: in scope. Retrieval: `find_references` fetches IPC 302 directly; semantic search adds more; IPC 302's `superseded_by` appends BNS 103. Grader: high score, Verdict `correct`. Generation says IPC 302 is repealed since 1 July 2024 and points to BNS 103. Citation check passes. Citations: IPC 302 plus BNS 103. Label: `corpus`. No web call. Three Gemini calls.

**B. "Should I sue my landlord for not returning my deposit?"**
Scope: `personal_advice`. Refusal with a reformulation such as "My landlord has not returned my deposit. What does Indian law say, and what can be done?", label `none`. One Gemini call, nothing retrieved. By contrast, "My landlord has not returned my deposit. What can I do?" is in scope and gets the law and the remedies.

**C. A question the Corpus does not cover** (for example, an RTI application fee)
Scope: in scope. Retrieval returns loosely related Provisions. Grader: low score, Verdict `incorrect`. The Query is rewritten to an English search string; Tavily searches official domains first. Generation uses the web sources only and says so, and each web source a Point names is checked to be one of those found. Label: `fallback`, with source links shown. Four Gemini calls.

**D. A Hindi question about wages**
Language: `hi`. The embedder matches the Hindi Query to English Provisions of the Code on Wages. The answer is written in Hindi, the Act names stay in English, and the Citations show the verbatim English Provision text from the Corpus.
