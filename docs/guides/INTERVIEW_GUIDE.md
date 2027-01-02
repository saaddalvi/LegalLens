# LegalLens — Project Guide for Interviews

A study guide so you can explain the project clearly. Read sections 1–3 first (the 2-minute pitch), then use the rest as depth when the interviewer drills down. Terms are the ones in [GLOSSARY.md](../../GLOSSARY.md).

Deeper reading, one topic each: [pipeline.md](pipeline.md) (the `/ask` loop), [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md), [FRONTEND.md](FRONTEND.md), [DATA_FLOW.md](DATA_FLOW.md), [API_ROUTES.md](API_ROUTES.md), [INGESTION.md](INGESTION.md).

**Say this correctly:** the app is **live** at <https://legal-lens-lake.vercel.app> since 25 December 2026, as a demo on small hosting plans (section 4). Do not claim real users or traffic.

---

## 1. The 30-second pitch

> "LegalLens is a web app that helps a layperson with Indian law. You can ask a question in English or Hindi and get a plain-language answer **grounded in real statute text**, with **Citations you can check**. You can ask Follow-ups, and your conversations are saved. It uses **Corrective RAG**: it retrieves legal text, has an LLM grade whether that text actually answers the question, and if not, searches the web and labels the answer as less trustworthy. Every Citation it shows is checked in code against the stored statute text."

Be precise about the last sentence. The check proves that a cited Provision **exists**, that the model was shown it that the quoted text is the stored text. It does not prove the explanation is legally right. The small number after each paragraph (a **Marker**) says which source the model names for it, not that the source proves it.

## 2. The problem it solves

- Statute text is dense, and every Act is structured differently.
- Indian criminal law changed in **July 2024**: the IPC, CrPC and Evidence Act were replaced by the BNS, BNSS and BSA. Search results mix repealed and current law.
- Generic chatbots answer confidently but **invent section numbers** (hallucinate). In law, that is dangerous.
- Many users would rather ask in **Hindi**.

**Goal:** answer in the user's language, ground claims in statute text, and let the user verify them. Explain, quote and cite; never say whether to sign or sue.

## 3. Key design decisions (what to emphasise)

| Decision | Why | Where |
|---|---|---|
| **Corrective RAG** instead of plain RAG | Plain RAG answers from bad retrieval anyway. CRAG grades retrieval and corrects it. | [ADR 0001](../../docs/adr/0001-corrective-rag-with-general-web-fallback.md) |
| **One Chunk per Provision** (not fixed-size token windows) | A Citation maps exactly to one retrievable unit, so the Hallucinated-citation check can be *exact*. | [ADR 0002](../../docs/adr/0002-one-chunk-per-provision.md) |
| Long Provisions split into ~800-character pieces for embedding; search scores a Provision by its best piece | The embedding model reads ~512 tokens; long sections were matched only on their opening. | ADR 0002 amendment |
| **Gemini for all LLM work**, **Voyage embeddings for the Corpus** | A local embedding model was too big for 512 MB hosts. Voyage scored best on the retrieval cases (95% Recall@10 against 84% for the local model). | [ADR 0007](../../docs/adr/0007-voyage-for-the-corpus-and-gemini-for-contract-clauses.md), earlier [ADR 0003](../../docs/adr/0003-gemini-only-with-local-multilingual-embeddings.md) |
| **LLM-scored Verdict** with thresholds (≥0.7 correct, ≤0.3 incorrect, between = ambiguous) | Simple and tunable; the score is logged for later tuning. | [ADR 0004](../../docs/adr/0004-llm-scored-verdict-and-tavily-fallback.md) |
| **Tavily web Fallback, official domains first** (gov.in, nic.in, prsindia.org, indiankanoon.org), open web only if those return nothing | Keeps broad recall but prefers government sources. | ADR 0004 amendment |
| **Citation check blocks Hallucinated citations** | Every source the model names must be one it was shown. A Provision that is not in the Corpus gets one regeneration, and the answer is blocked if that names one too. A source that is merely not shown also gets one, then is dropped and the answer kept. | `citation_check.py` |
| **The model names sources per paragraph (Point)**, shown as numbered Markers | A reader can get from any Point to the text behind it in one press, and a Point with no source is visibly without one. An AI judge on every live answer was put off: slower, one more call, and the judge is not validated. | `llm.py`, `citation_check.py`, `marker.tsx` |
| **Sign-in with Clerk**; the backend verifies the token itself | Saved conversations are private to a user, and limits protecting the Gemini quota are per user. No passwords to store. | `auth.py` |
| **Keep as little as possible** | The `users` table holds only an id. The request log line holds no Query or answer. A user can delete a conversation. | `core/database.py`, `ask/request_log.py` |
| **Contracts cut: one product, done well** | LegalLens could also explain an uploaded Contract. I removed it to keep only Ask (section 10). | [ADR 0009](../../docs/adr/0009-contracts-removed-ask-only.md) |

## 4. Architecture

```
Browser ──► Next.js frontend (Clerk sign-in) ──bearer token──► FastAPI backend
                                                                   │
                                                          POST /ask/stream
                                                                   │
   rate limit ─► cache (first Query only) ─► scope check ─► Follow-up rewrite (if history)
                                                                   │
            retrieve from the Corpus ─► grade ─► Verdict ─► web Fallback if needed
                                                                   │
                generate ─► Citation check ─► save the turn ─► answer + Trust label

Data:   Chroma (Corpus, local disk)   Postgres on Neon (users, Law conversations)
Models: Gemini (LLM), Voyage (embeddings)
Web:    Tavily
```

The stream sends each **Stage** to the browser as a server-sent event.

**Stack** (from `pyproject.toml`, `constraints.txt` and `package.json`)
- **Backend:** Python 3.14, FastAPI, ChromaDB, Voyage embeddings over HTTP, LangChain with Gemini (default `gemini-3.5-flash-lite`), Tavily, pydantic, pytest.
- **Accounts and data:** Clerk, PyJWT, Svix (webhook signatures), Postgres on Neon, SQLAlchemy 2 (async), psycopg 3, Alembic, pypdf.
- **Frontend:** Next.js 16, React 19, TypeScript, Tailwind 4, `@clerk/nextjs`, Vitest.
- **Deploy (live):** frontend on Vercel, backend on Railway as a Docker image, database on Neon.

**Deployment status, honestly:** live since 25 December 2026, with the full Corpus. The corrections to the statute text made in late December 2026 reach it only with a rebuild and a new image. The first plan was a Hugging Face Docker Space, but creating one returned HTTP 402 (it now needs a paid plan; [ticket notes](../../.scratch/launch-readiness/issues/07-deploy-to-vercel-and-hugging-face.md)). Render was next: on 20 December 2026 the image was run locally under its free memory limit. The backend went to Railway instead, whose Free plan allows about the same memory (0.5 GB) and more CPU (1 vCPU against 0.1). A push to GitHub redeploys the frontend but not the backend, which needs a new image.

## 5. How requests flow

### 5a. An `/ask` Query (logic in `pipeline.py`, run by the `Answerer` in `answering.py`)

`/ask`, `/ask/stream` and the evaluation answer through one `Answerer`, which owns the answer cache, the Stage labels, cancellation and the request log line; `pipeline.py` holds the steps in the order they run, and `retrieval.py` retrieval and the Verdict thresholds. The routes are thin adapters. Both routes first require a valid Clerk token and pass the per-user rate limit.

1. **Language detection** (Hindi if most letters are Devanagari, else English).
2. **Scope check:** Gemini classifies the Query as *in scope*, *not about Indian law*, or *personal advice* ("should I sue?"). The last two are politely refused with a suggested rephrasing. "What can I do?" is in scope: it gets the law and the remedies, never a choice among them.
3. **Retrieval** (`retrieve`): Provisions the user names directly (e.g. "IPC 302") first, then the top 15 semantic matches. Matches that have a replacement rank behind current ones, and each repealed Provision pulls in its **Superseding provision** (IPC 302 → BNS 103).
4. **Grading:** Gemini scores 0–1 how well the retrieved Provisions answer the Query → **Verdict**.
   - **Correct** → answer from the Corpus. Trust label `corpus`.
   - **Ambiguous** → Corpus Provisions *plus* web sources (`corpus_and_fallback`), or Corpus only if the search yields nothing.
   - **Incorrect** → web sources only, no Citations (`fallback`).
   - Incorrect and no web sources → honest "cannot answer" (`none`).
   - The label names the Corpus only if the answer has a Citation; an uncited answer is `none`, or `fallback` if it had web sources.
5. **Generation:** Gemini writes a plain-language answer in the user's language, as **Points** that each name their sources.
6. **Citation check:** every source a Point names must be one the model was shown. If not, regenerate once. If the first answer named a Provision that is not in the Corpus and the rewrite does too, block and say it cannot answer reliably. A Provision or web source that was merely not shown is dropped and the answer kept; the first answer is used if its rewrite has no Points, or has no source where the first still has one. Web-only answers are checked too.
7. The user sees a **Marker** at the end of each Point for each source, **Citations quoting the stored English text**, and a Trust label.

Stage detail: [pipeline.md](pipeline.md).

### 5b. A Follow-up in a Law conversation

1. The browser sends `conversation_id`; the backend loads that conversation's earlier turns, only if it is the user's.
2. The scope check reads the Query with the last 10 turns, and one Gemini call rewrites it into a standalone Query ("what about for a minor?"). If the rewrite fails, the original is used.
3. Retrieval, grading and the web search use the rewrite. Generation gets the user's own words and the history.
4. The Query and answer are saved together. The first one creates the conversation.

### 5c. Sign-in, limits and deletion

- The frontend's `proxy.ts` sends signed-out visitors on `/ask` to sign in. `/` and `/law` are public. That is a convenience; **the backend is the real guard**.
- `ClerkVerifier` checks the token's signature against Clerk's public keys (JWKS, cached), its expiry, issuer and authorised party (`azp`).
- **Isolation:** every conversation read and write filters by the signed-in user's id. Someone else's conversation is a **404**, so its existence is not revealed.
- **Limits:** 5 requests a minute and 50 a day per user, in memory.
- **Deletion:** a user can delete a conversation; deleting the Clerk account fires a signed webhook that deletes the user row. Foreign keys cascade.

Full detail: [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md).

## 6. The data

**The Corpus: 3,895 Provisions across 24 Acts**
- **Criminal:** IPC, CrPC, Indian Evidence Act (all repealed), BNS, BNSS, BSA (in force), with mapping tables linking old and new sections.
- **Constitution of India** (Articles).
- **Everyday law:** Indian Contract Act, Consumer Protection Act, Transfer of Property Act, Model Tenancy Act (Status `model`, a template States may adopt), Code on Wages, Industrial Relations Code, Code on Social Security, OSH Code.
- **Family law:** Hindu Marriage Act, Special Marriage Act, Protection of Women from Domestic Violence Act, Dowry Prohibition Act, Maintenance and Welfare of Parents and Senior Citizens Act, Muslim Personal Law (Shariat) Application Act, Dissolution of Muslim Marriages Act, Muslim Women (Protection of Rights on Divorce) Act, Muslim Women (Protection of Rights on Marriage) Act.

**Ingestion** (`law/ingestion/`): a parser per Act family, hash-checked pinned sources, manual patch files for known errors, and an **ingestion report** that makes the build exit non-zero if a count falls outside its expected range or a Provision's text looks wrong. Verification scripts check parts of the text against official PDFs and other copies; for some Acts, such as the Consumer Protection Act and the Labour Codes, they compare no second copy of the text. See [INGESTION.md](INGESTION.md).

**User data** (Postgres, 7 Alembic migrations): `users`, `law_conversations`, `law_messages`. Migrations 2 to 5 built the Contract tables and 7 drops them. See [DATA_FLOW.md](DATA_FLOW.md).

## 7. Evaluation (strong interview material — you measured it)

### 7a. `/ask`: plain RAG vs CRAG

The **golden set has 58 Queries** (41 until 2026-12-30, 51 until 2026-12-31): 18 English, 6 Hindi, 6 repealed-code, 17 remedies ("What can I do?"), 6 out-of-scope, 5 poor-retrieval. Each is answered by the same `Answerer` the endpoints use; a Gemini judge scores accuracy against reference points.

**Latest two-mode run on all 24 Acts: 2027-01-01 and 2027-01-02, all 58 Queries**: accuracy **93% (54 of 58) for CRAG against 88% (51 of 58) for plain RAG** ([evaluation.md](evaluation.md), section 4.12).

**Two-mode run before the nine family Acts: 2027-01-01, the 51 Queries of the time, corrected Corpus, searching 15** (in `report.md`), on `gemini-3.5-flash-lite`: accuracy **94% (48 of 51) for CRAG against 82% (42 of 51) for plain RAG**. On the 41 older Queries CRAG got 38 right, the same as on 2026-12-24, so say the changes since then made nothing worse, not that they made answers better.

**Two-mode runs of 2026-12-23 and 2026-12-24, on the 41 Queries of the time, Corpus embedded with Voyage**, before and after answers were written as Points:

| Model and run | Mode | Retrieval hit-rate | Answer accuracy |
|---|---|---|---|
| `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`), 2026-12-24, after answers were written as Points | Plain RAG | 97% | 83% |
| | CRAG | 100% | 93% |
| The same model, 2026-12-23, just before that change | Plain RAG | 97% | 71% |
| | CRAG | 97% | 78% |

- **Say "it did not get worse", not "it improved by 15 points".** Each is a single run, and CRAG on this model has scored 68% to 93% on the same 41 Queries.
- **CRAG's clear advantage is again on poor-retrieval Queries:** 80% against 0% for plain RAG, in both runs.

**Two-mode runs of 2026-12-02**, the first on the 41-Query set:

| Model | Mode | Retrieval hit-rate | Answer accuracy |
|---|---|---|---|
| `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`) | Plain RAG | 93% | 73% |
| | CRAG | 90% | 73% |
| `gemini-3.1-flash-lite` | Plain RAG | 93% | 83% |
| | CRAG | 97% | 95% |

- **CRAG's clear advantage is on poor-retrieval Queries in both runs** (40% and 100%, against 0% for plain RAG).
- **Do not say 3.1 is better than 3.5.** The two models differ by 9 cases for CRAG, but each was run once and single-case flips are large here: the 3.5 run's CRAG got six Queries wrong that the 3.1 run's got right. The 3.1 run also hit about 50 Gemini 503 and 504 errors, all recovered by the retry.
- The Voyage switch left `/ask` accuracy about where it was (3.1 run: CRAG 95%, against 94% on Qwen3). Its measured effect is on retrieval (7d).

**Earlier two-mode run: 2026-11-18, `gemini-3.1-flash-lite`, 36 Queries, Qwen3 retrieval** (the earlier set and earlier scope check):

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 96% | 92% |
| Answer accuracy | 86% | 94% |
| Citation validity (guard, 100% by construction) | 100% | 100% |

- **Where CRAG wins:** poor-retrieval Queries (topics the Corpus does not cover): **0% → 80%**. This is the only clear difference.
- **Where it is worse:** one English case (`en-ir-strike`) was sent to the Fallback and the web answer was scored wrong.

**Run of 2026-11-26, CRAG only, all 41 Queries**, same model, run by a one-off script to fit the daily quota (so not in `report.md`): accuracy **93% (38 of 41)**, retrieval hit-rate 90%, Citation validity 100%, Hallucinated citations before blocking 0%. All 6 out-of-scope Queries refused; all 4 remedies Queries answered, 3 accurately. These figures were CRAG only, with no plain-RAG comparison; the 2026-12-02 runs above are the two-mode ones. Do not mix figures from different sets.

### 7b. Contract evaluation (removed with the feature)

The last run (2026-12-19) found 1 of 4 expected Flagged clauses; the best found 2. It answered 17 of 18 questions about the Contracts correctly. You only need this for "what did you cut?" (section 10). History: [evaluation.md](evaluation.md#7-contracts).

### 7c. Embedding model experiment (ADR 0003)

Three models (e5-small, bge-m3, Qwen3-0.6B) compared on 26 retrieval cases with `compare_embeddings.py`; e5-base and e5-large were measured separately earlier. Qwen3-0.6B put the expected Provision in the top 10 for **23 of 26**, against 22 for bge-m3 and 20 for e5-small. It is smaller and faster than bge-m3 but about 8 times slower to embed than e5-small, and it regressed one Hindi case (rank 2 → 32).

**Superseded on 2026-12-02 (ADR 0007):** Qwen3 was too big for a 512 MB host (1.1 GB model and torch), so the Corpus moved to Voyage `voyage-4-large`, which scored 95% Recall@10 against 84% on the 30 retrieval cases (7d) and 100% against 67% on Hindi. The cost: a Voyage key, an HTTP call per Query, and about 80 minutes to build the Corpus on the free tier.

### 7d. Retrieval on its own (Recall@k)

`python -m legallens.evaluate --retrieval` runs the app's own retrieval over the golden set and nothing else: no Gemini or web search key and no Gemini quota (it needs `VOYAGE_API_KEY`, since Voyage embeds each Query). It covers the **40 cases that have expected Provisions** and don't expect a refusal (30 until ten remedies cases were added on 2026-12-30).

- **Recall@k:** the share of a case's expected Provisions in the first k retrieved. **Recall over all retrieved:** the same over the whole list, which is what the Grader and generator are given.
- **Hit@k:** at least one expected Provision in the first k. **MRR:** 1 / rank of the first expected Provision, 0 if none.
- Each is averaged over cases. A rank is a position in the app's list: named Provisions, then the closest matches with superseded ones behind (15 since 2026-12-31, 10 in the run below), then Superseding provisions pulled in.

**Run of 2026-12-02, Corpus embedded with `voyage-4-large` (Qwen3's figures of 2026-12-01 in brackets):**

| Category | Cases | Recall@5 | Recall@10 | Recall (all) | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|
| **Overall** | 30 | **90%** [79%] | **95%** [84%] | **97%** [91%] | 93% [87%] | 100% [93%] | 0.83 [0.75] |
| English | 15 | 100% [100%] | 100% [100%] | 100% [100%] | 100% | 100% | 0.87 [0.86] |
| Hindi | 5 | 100% [67%] | 100% [67%] | 100% [73%] | 100% [80%] | 100% [80%] | 0.80 [0.47] |
| Repealed-code | 6 | 92% [75%] | 92% [75%] | 100% | 100% | 100% | 1.00 |
| Remedies | 4 | 38% [25%] | 75% [62%] | 75% [62%] | 50% [25%] | 100% [75%] | 0.45 [0.31] |

What to say:
- English and Hindi retrieval find everything in the top five. The weak spot is "What can I do?" Queries: `rem-wages` finds Code on Wages 17 but not 45, `rem-wages-hi` finds 45 (rank 6) but not 17, and `rem-defective` finds its Provision only at rank 8. Searching 15 instead of 10 finds both missing ones: on the 40 cases Recall (all) went from 95% to 100% (evaluation guide, section 5.5).
- The Hindi and remedies gains are the reason for the switch. Repealed-code goes from 92% at 10 to 100% over all retrieved because the Superseding provision is pulled in at rank 12 in `rep-ipc-302`.
- It separates retrieval from the rest: the `/ask` hit-rate counts what the answer *cites*, so it also depends on the scope check, Verdict, generation and Citation check.

Limits to state:
- Small set: one case is about 3 points of an overall hit figure, 20 to 25 points of the Hindi or remedies ones.
- Every listed expected Provision counts as wanted, so where a case lists alternatives, recall reads low.
- All six repealed-code Queries name a section, found by direct lookup, so MRR 1.00 says little about the embeddings.
- **Not comparable** with the embedding comparison's 23 of 26 (7c), which ranks Provisions in its own way on fewer cases.

### 7e. The Grader on its own

`python -m legallens.evaluate --retrieval --grader` grades the same retrieved Provisions with the app's Grader and turns each score into a Verdict with the app's thresholds. No scope check, rewriter, Fallback, generation or Citation check. One Gemini call per case, **45 cases** (35 in the run below): the 40 retrieval ones and the 5 poor-retrieval ones (never out-of-scope).

- **Labels:** *answerable* (at least one expected Provision retrieved; right Verdict is correct), *uncovered* (poor-retrieval; right Verdict is ambiguous or incorrect, either triggers the Fallback), *retrieval miss* (none retrieved; listed, not scored).
- **Grader accuracy:** right Verdicts over answerable and uncovered cases. **False Fallback rate:** answerable cases not judged correct. **False pass rate:** uncovered cases judged correct.

**Run of 2026-12-02, `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`), Voyage retrieval (the 2026-12-01 Qwen3 run in brackets):**

| Metric | Result |
|---|---|
| Grader accuracy | **97%** (34 of 35) [94%] |
| False Fallback rate | **3%** (1 of 30): 1 ambiguous, 0 incorrect [7%] |
| False pass rate | **0%** (0 of 5) |

| Label | Correct | Ambiguous | Incorrect |
|---|---|---|---|
| answerable (30) | 29 | 1 | 0 |
| uncovered (5) | 0 | 1 | 4 |
| retrieval miss (0) | | | |

What to say:
- On this set the Grader rejected four of five uncovered topics outright and called the fifth (`poor-gst`) ambiguous; both trigger the Fallback, and no good retrieval was set aside entirely.
- The one false Fallback is `rem-wages`, a "What can I do?" case scored 0.50, and I would not call it clearly wrong: it retrieved when wages are due (Code on Wages 17, rank 1) but not where to claim (45).
- The most doubtful Verdict is `rem-wages-hi` (0.90, correct): it retrieved Code on Wages 45 but not 17, and the Grader accepted it. It was a retrieval miss on Qwen3, and I have not read it by hand. With Voyage no case is a retrieval miss, so none is left out of the rates.

Limits to state:
- "Answerable" is a proxy label: a retrieved expected Provision may not be enough to answer.
- 5 uncovered cases: one moves the false pass rate by 20 points. One answerable case moves the false Fallback rate by about 3.
- A single run, which may mix the two Gemini models.
- Thresholds are untuned, and every score but one was 0.00, 0.50 or 1.00 (`rem-wages-hi` scored 0.90), so this run says nothing about where 0.7 and 0.3 should sit.

**Be honest about sample sizes** everywhere: single cases move figures a lot. Saying this shows maturity.

## 8. Engineering quality (talking points)

- **Tests:** 59 backend test files (pytest, 680 test functions) plus 17 frontend test files (Vitest, Testing Library). The LLM, embedder, web search and token verifier are behind interfaces, so tests inject fakes. Database tests use a real Postgres with pgvector, **skip** without one, and drop its `public` schema. There is **no CI** configuration in the repo.
- **Rate limiting:** two sliding windows per user, HTTP 429 with `Retry-After`. A rejected request is not counted, so retrying early does not extend the wait.
- **Answer cache** (in-memory, TTL); answers labelled `none` (such as "cannot answer", but not refusals) are never cached, and Follow-ups skip it.
- **Streaming and cancellation:** if the reader leaves, work stops at the next Stage or await and no conversation turn is saved. Keepalive comments stop proxies timing out.
- **All-or-nothing writes:** each Query is saved with its answer in a single transaction.
- **Resilience:** Gemini retries transient errors, with an optional second model. A Fallback failure degrades to a Corpus-only answer or an explicit "cannot answer". A database outage does not stop `/ask`.
- **Prompt-injection defence:** web snippets are cut to 1,000 characters, fenced as untrusted data and escaped; conversation history is fenced and escaped too.
- **Observability:** one structured JSON log line per request with per-Stage timings, Grader scores, Verdict and Trust label, and no Query text.
- **Health endpoints:** `/health` (process up) and `/ready` (Corpus loaded, its size, flags the sample fixture).
- **Law browsing:** `/acts`, `/acts/{act}`, `/provision/{act}/{number}` plus `/law` pages so Citations link to the full text.
- **Domain docs:** `GLOSSARY.md` gives a shared vocabulary; 9 ADRs record decisions and trade-offs.
- **Deployment reproducibility:** pinned `constraints.txt`, because a Chroma store is only guaranteed to load under the version that wrote it; the deploy script refuses to ship an empty or sample Corpus.

## 9. Glossary (use these exact terms)

**Law and retrieval**
- **Act** — a statute or code. **Provision** — one numbered Section or Article.
- **Status** — in force, repealed, or `model`. **Superseding provision** — the in-force Provision that replaced a repealed one.
- **Corpus** — all Provisions it can answer from. **Chunk** — one Provision stored for retrieval.
- **Query** — the user's question.

**Corrective loop and answer**
- **Verdict** — the Grader's judgement of the retrieved Chunks: correct / ambiguous / incorrect.
- **Fallback** — web search when the Verdict says the Corpus did not answer.
- **Stage** — one step of answering, shown to the user while they wait.
- **Trust label** — where the support came from: Corpus, Fallback, both, or `none`.
- **Point** — one paragraph of an answer, with the sources it rests on. **Marker** — the number at the end of a Point that leads to one of its sources.
- **Citation** — a reference to a Provision with its verbatim English text. **Hallucinated citation** — names a Provision not in the Corpus.
- **Out-of-scope query** — not about Indian law, or asking for personal advice.

- **Law conversation** — one saved thread of Queries and answers. **Follow-up** — a Query that depends on earlier turns.

## 10. Likely interview questions and answers

### Retrieval and answering

**Q: What is RAG, and why Corrective RAG?**
RAG retrieves relevant documents and gives them to an LLM so it answers from them. Plain RAG trusts retrieval blindly; if the text is irrelevant the model answers wrongly or invents. CRAG adds a Grader that judges retrieval and triggers a correction, here a web search, when it is poor.

**Q: How do you prevent hallucinated citations?**
The model returns the answer as Points, each with structured Citations (Act and number). Each must be a Provision it was shown. If one is not in the Corpus, I regenerate once, then block the answer. If it is real but was not shown, I regenerate once, then drop it as a source. If that rewrite has no Points, or has no source where the first answer still has one, I keep the first answer. Because one Chunk is one Provision, it is an exact lookup. The user sees the stored statute text, not the model's paraphrase.

**Q: What does that check *not* guarantee?**
That the Provision supports the claim; and a section number written only in the answer's prose is not checked. It rules out one class of error. Accuracy is measured separately by the evaluation, and so is support: a Gemini judge checks each claim against the Provisions its own Point names. That judge has not been validated against human labels yet, so I would not lean on its figures.

**Q: Why one Chunk per Provision?**
So Citations map exactly to retrievable units. The cost is a parser per Act and very long Provisions. I handled long ones by embedding ~800-character pieces and scoring a Provision by its best piece, while still returning whole Provisions.

**Q: How do Hindi Queries work?**
The embedding model is multilingual, so a Hindi Query lands near the English statute text. The language is detected in code from the script, and Gemini answers in it. Quoted Provisions stay in English so the user can check them against the original.

**Q: How did you choose the embedding model?**
By measuring retrieval on the golden set, twice. First I compared local models on 26 cases (hits, embed time, size on disk): Qwen3-0.6B had the most hits (23 of 26) and was cheaper than bge-m3. Then the 1.1 GB model did not fit a 512 MB host, so I measured API models: Voyage `voyage-4-large` reached 95% Recall@10 against Qwen3's 84% (Hindi 100% against 67%) on 30 cases, and became the Corpus model (ADR 0007). The trade-off is a Voyage dependency, a network call per Query, and the Corpus build taking about 80 minutes on the free tier.

**Q: How do you handle repealed laws?**
A repealed Provision stores its Superseding provision (IPC 302 → BNS 103). Retrieval ranks current law first and pulls in the replacement; the answer's Citations add the current Provision's text and show Status.

**Q: How were the Verdict thresholds chosen?**
0.7 and 0.3 are starting values and have not been tuned. I log the Grader's score and Verdict on every request so they can be. The Grader evaluation (7e) saves each case's score too, but its one run only produced 0.00, 0.50 and 1.00, so tuning needs more cases, kept apart from the reported ones.

### Scope

**Q: What did you cut, and why?**
Contract uploads. You could upload a rent agreement or job offer, get a brief that flagged Clauses differing from the law, and ask about it. I removed it to focus on one thing, answering questions about the law. The facts behind that: its main promise was weak (the last evaluation found 1 of 4 expected flags, on a tiny set), it was the only part that held people's private documents and sent them to Gemini and Voyage, and it was about 11,000 lines, tests included, with a second vector store and a second set of prompts. Answering questions *about* a Contract did work well (17 of 18). *(Add your own reasons here; these are only what the repo shows.)*

**Q: Why delete it instead of hiding it?**
Hidden code still runs: the routes would accept uploads, and every change to the shared answering code would have to keep it working. The last version is tagged `with-contracts` in git, and ADR 0009 records the decision.

**Q: How did you remove it safely?**
From the outside in: screens, evaluation, backend, then a migration that drops the tables. I moved tests that only the Contract chat had (scrolling, focus, title shortening) over to Ask before deleting them, checked that no Ask prompt changed, and tested the migration on rows seeded at the revision before, to show that users and Law conversations survive.

**Q: How do Follow-ups work?**
With history, a Gemini call rewrites the Follow-up into a standalone Query, used for searching, grading and the web Fallback. The answer is written from the user's own words with the history. Follow-ups skip the shared answer cache, because their answer depends on one user's earlier turns.

**Q: Why won't it say whether I should sue or sign?**
LegalLens is for information, not legal advice. The scope check refuses and suggests a question about the law instead. "What can I do?" is answered with the law and the remedies, without choosing among them.

### Accounts, database and operations

**Q: How does authentication work end to end?**
Clerk signs the user in on the frontend. Each request carries a short-lived session token as a bearer token. The backend verifies the RS256 signature against Clerk's cached public keys, plus expiry, issuer and authorised party, and takes the user id from it. No call to Clerk per request. The frontend's route protection is only for user experience.

**Q: How do you stop one user reading another's conversations?**
The user id comes only from the verified token, and the database queries filter on it. A foreign id returns 404, not 403. This is enforced in application code, not Postgres row-level security; that would be a useful second layer.

**Q: What happens when a user deletes their account?**
Clerk sends a `user.deleted` webhook. I verify its Svix signature, delete the user row, and foreign keys cascade to conversations and messages.

**Q: Why server-sent events, and why not `EventSource`?**
The flow is one request with a one-way stream of Stages, so WebSockets add nothing. `EventSource` cannot send a POST body or an Authorization header, so the frontend reads the `fetch` response stream with a small parser (`lib/sse.ts`).

**Q: Can a web page inject instructions?**
It can try, since Fallback snippets are outside text. They are cut short, fenced as untrusted data and escaped, the output is structured, and every source a Point names is checked to be one the model was shown. That limits the damage; it does not prove a snippet cannot sway the wording, which is one reason web-based answers carry a weaker Trust label.

**Q: How do you protect privacy?**
Conversations are visible only to their owner and stay until the user deletes them or the account. The request log holds the Query's length and language, never its text. But be candid: Queries **are** sent to Google's Gemini and to Voyage, a rewrite may go to Tavily, and on the free tiers those services may use them. The text is stored unencrypted at the application level.

**Q: Is it deployed?**
Yes, at <https://legal-lens-lake.vercel.app>: the frontend on Vercel, the backend on Railway as a Docker image, and the database on Neon. Getting there took some changes: the first free host I planned on now needs a paid plan, and a 512 MB tier was too small for the local embedding model. Moving the embeddings to an API (ADR 0007) fixed the memory problem: the new image started and searched under a 512 MB limit (peak 422 MiB).

## 11. Limitations (be candid)

- LLM-as-judge evaluation, using the same model family, on small sample sets; each `/ask` figure is a single run, and the two models run on 2026-12-02 differed by 9 CRAG cases.
- The Grader is an LLM score: not calibrated, thresholds untuned, and measured in one run on a small set (7e).
- Checks prove references exist and, in answers, that the model was shown them, not that the reasoning is right or that a Marker's source supports its Point.
- Web Fallback answers are less reliable (hence the Trust label) and have no Citations when the Corpus is set aside.
- The scope check is a model call, so it is not perfectly consistent.
- No state laws or case law in the Corpus.
- Queries go to Gemini and Voyage, and a rewrite of them may go to Tavily, under those services' terms.
- In-memory cache and rate limit are per process and reset on restart.
- No CI, and the backend is released by hand. The hosting is small: the backend sleeps when idle, so the first request can be slow.

## 12. What would you do next?

1. Repeat the two-mode runs to see the spread; calibrate the Grader thresholds from logged scores.
2. Label claims by hand to check the faithfulness judge.
3. Add CI, and release the backend from it.
4. Later: Redis for shared limits and cache, hybrid search or a re-ranker, state laws and case law.

## 13. A suggested 3-minute walkthrough

Run it locally and sign in first (Clerk keys, database migrated, Corpus built; see the README).

1. **Problem** (20s): lay users, mixed repealed and current law, chatbot hallucinations, Hindi.
2. **Solution** (25s): CRAG, verified references, Trust labels.
3. **Ask demo** (40s): "My landlord has not returned my security deposit. What can I do?" → Stages stream → open a Model Tenancy Act Citation. Then ask about a topic the Corpus lacks (RTI application fee) to show the Fallback and a weaker Trust label, and "Should I sue my landlord?" to show a refusal. Output varies between runs.
5. **Engineering depth** (30s): one Chunk per Provision, the checks, saving a Query and its answer together, isolation between users.
6. **Results and honesty** (20s): 95% vs 83% (CRAG vs plain RAG) on the 41-Query run with `gemini-3.1-flash-lite`, and 73% vs 73% with 3.5, so say it is one run per model; 0 → 40–100% on poor retrieval; Recall@10 95% on Voyage against 84% on Qwen3.

## 14. Where to find things in the repo

Backend paths are under `backend/src/legallens/`.

| Topic | File |
|---|---|
| API endpoints, SSE streaming, auth dependency, webhook | `main.py` |
| Answering an `/ask` Query (cache, Stages, cancellation, log line) | `answering.py` |
| The Law pipeline | `pipeline.py` |
| Retrieval and the Verdict thresholds | `retrieval.py` |
| Gemini prompts and structured outputs | `llm.py` |
| Gemini model, retries, backup model, timeouts | `gemini.py` |
| Web Fallback / Citation check | `fallback.py`, `citation_check.py` |
| Vector store, search / embeddings | `law/corpus.py`, `embeddings.py` |
| Database models and queries / migrations | `core/database.py`, `ask/database.py`, `migrate.py`, `migrations/versions/` |
| Sign-in / rate limit | `auth.py`, `rate_limit.py` |
| Cache / request log | `answer_cache.py`, `request_log.py` |
| Ingestion per Act | `law/ingestion/`, `law/build_corpus.py` |
| Evaluation harnesses | `evaluation/runner.py`, `evaluation/answer.py`, `evaluation/retrieval.py`, `evaluation/followup.py`, `evaluation/labels.py`, `evaluation/report.py` (`evaluate.py` is a shim) |
| Golden set, report | `backend/evaluation/` |
| Frontend screens | `frontend/src/app/` (`ask/`, `chat/`, `law/`) |
| Frontend streaming, route protection | `frontend/src/lib/sse.ts`, `frontend/src/proxy.ts` |
| Deployment | `backend/Dockerfile`, `backend/scripts/deploy_image.py`, `scripts/deploy-wizard.sh` |
| Decisions / vocabulary | `docs/adr/0001`–`0009`, `GLOSSARY.md` |
