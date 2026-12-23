# The Contract feature, start to end

This document explains the backend of the Contract feature: what happens between a user uploading a **Contract** and reading its **Contract brief**, and between asking a **Query** about it and getting a checked answer. It follows the code in `backend/src/legallens/`, mainly `contracts/intake.py` (upload), `contracts/clauses.py` (splitting), `contracts/brief.py` (the brief and its checks), `contracts/answering.py` (Queries), `core/llm.py` (every Gemini call), `contracts/database.py` (storage) and `contracts/router.py` (the HTTP layer).

Terms in **bold** (Contract, Clause, Clause reference, Contract brief, Flagged clause, Contract conversation, Follow-up, Stage, Verdict, Trust label, Citation, Provision, Corpus, Fallback, Point, Marker) are defined in `GLOSSARY.md`. The design decisions behind the feature are in `docs/adr/0005` and `0006` and in the specs under `.scratch/contract-explainer/` and `.scratch/contract-conversations/`. Where a spec and the code differ, this document follows the code.

Related documents: [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md) (sign-in, schema, migrations, deletion, caps), [API_ROUTES.md](API_ROUTES.md) (HTTP details), [FRONTEND.md](FRONTEND.md) (screens), [pipeline.md](pipeline.md) (the Corrective RAG loop the Contract path reuses), [DATA_FLOW.md](DATA_FLOW.md) (where data lives).

---

## 1. The idea in one page

`/ask` answers general questions about Indian law from the **Corpus**. The Contract feature adds a second source of text, the user's own Contract, which is private, belongs to one user and is quoted back to them. It has two flows:

1. **Upload.** A PDF, DOCX or pasted text is read, checked, split into Clauses, embedded, explained in a Contract brief, and stored.
2. **Query.** A question about one stored Contract is answered from its Clauses and from the Corpus (with the web **Fallback**), saved in a **Contract conversation**.

One rule runs through both: **the model's references are never trusted**. A Clause number must exist in the Contract, a Citation must exist in the Corpus, and the Clause text and Provision text the user sees are copied from storage, not from the model's output. Section 7 says exactly what this rule covers and what it does not.

### Upload to brief

```mermaid
flowchart TD
    U[PDF, DOCX or pasted text] --> C{Daily Contract cap}
    C -->|over| X[HTTP 429]
    C -->|ok| P{Precheck: type, length}
    P -->|fails| R[refusal, nothing stored]
    P -->|ok| RD[reading<br/>PDF: Gemini transcribes<br/>DOCX and text: local]
    RD -->|no text| R
    RD --> CC{contract_check<br/>LLM: Contract? English?}
    CC -->|no| R
    CC -->|yes| SP[splitting<br/>deterministic code]
    SP --> IX[indexing<br/>Gemini embeddings]
    IX --> BR[brief<br/>Corpus search + LLM]
    BR --> CK{citation_check}
    CK -->|something made up| RE[citation_recheck<br/>LLM writes the brief again, check again]
    CK -->|clean| DB[(One transaction:<br/>Contract, brief, Clauses, vectors)]
    RE --> DB
    DB --> A[answer event]
```

### Query to answer

```mermaid
flowchart TD
    Q[Query] --> L{Ownership, rate limit,<br/>daily Query cap}
    L --> S{scope_check<br/>LLM}
    S -->|personal advice or unrelated| RF[Refusal, saved]
    S -->|in scope| FU{Earlier turns?}
    FU -->|yes| RW[follow_up<br/>LLM rewrites to a standalone Query]
    FU -->|no| CR
    RW --> CR[clause_retrieval<br/>pgvector, this Contract only]
    CR --> CG[clause_grading<br/>LLM]
    CG --> RT[retrieval<br/>Corpus]
    RT --> GR[grading<br/>LLM gives the Verdict]
    GR -->|not correct| FB[fallback<br/>web Query from the user's<br/>own Queries only]
    GR -->|correct| M
    FB --> M{Any Clauses, Provisions<br/>or web sources?}
    M -->|none| N[Cannot answer, saved]
    M -->|some| G[generation<br/>LLM]
    G --> V{citation_check}
    V -->|ok| SV[(Save Query and answer)]
    V -->|unshown or failed| RC[citation_recheck<br/>regenerate once]
    RC -->|usable| SV
    RC -->|failed or worse supported,<br/>first was unshown| K[Keep the first answer]
    K --> SV
    RC -->|failed twice| BL[Blocked message, saved]
    BL --> SV
```

### Routes

All need a signed-in user and a database. Request and response bodies, status codes and SSE events are in [API_ROUTES.md](API_ROUTES.md).

| Route | Purpose |
|---|---|
| `POST /contracts/stream` | Upload, streaming Stages |
| `POST /contracts/{id}/ask/stream` | Ask a Query, streaming Stages |
| `GET /contracts`, `GET /contracts/{id}` | List; one Contract with brief, Clauses and conversation list |
| `GET`, `DELETE /contracts/{id}/conversations/{cid}` | Read or delete one Contract conversation |
| `DELETE /contracts/{id}` | Delete a Contract and everything under it |

---

## 2. Upload: from file to stored Contract

`ContractIntake.process` (`contracts/intake.py`) is the single entry point. It returns a `Stored` result or raises `Refused`, and its only database write is its last step, so a refusal or failure stores nothing.

### 2.1 Before the pipeline (`upload_contract` in `contracts/router.py`)

In order:

1. No database configured: 503.
2. Exactly one of `file` or non-blank `text` must be sent, else 422.
3. A file is read up to `MAX_UPLOAD_BYTES` (20 MiB) plus one byte; larger is 413.
4. One Contract is counted against the user's daily cap (`reserve`), else 429.
5. `Source.from_bytes` tells the file type by its first bytes, not its name: `%PDF` is a PDF, `PK` (a zip) is treated as DOCX, anything else is refused as `unsupported_file`.
6. `ContractIntake.process` runs in an asyncio task that feeds the SSE stream.

`contracts/router.py` raises Starlette's `spool_max_size` above the upload limit so an accepted file stays in memory and is never written to disk. A file *over* the limit does pass that threshold, so Starlette spools it to a temporary file while parsing the request, before the 413.

### 2.2 Precheck (no Stage, no model call)

`ContractIntake._precheck`:

| Source | What happens | Page count |
|---|---|---|
| PDF | `pypdf` counts pages; more than 30 is refused. The bytes go on to Gemini | real page count |
| DOCX | `_docx_text` reads `word/document.xml` from the zip (paragraphs, tabs, line breaks), then `_clean` | characters / 3,500, rounded up |
| Pasted text | `_clean` | same |

`_clean` normalises line ends, removes NUL characters, collapses three or more newlines into two and trims the ends. DOCX and pasted text over 30 × 3,500 = 105,000 characters are refused. So is a DOCX whose `document.xml` is over 20 MiB uncompressed.

### 2.3 The Stages

Upload Stage labels are English only (`STAGE_LABELS`, `BRIEF_STAGE_LABELS`).

| Stage id | What runs | LLM call |
|---|---|---|
| `reading` | PDF only: `read_document` sends the whole file to Gemini, which transcribes it (scans included), keeping Clause numbering. DOCX and text are already text | PDF: 1 |
| `contract_check` | `check_contract` on the first 6,000 characters returns `is_contract`, `is_english`, `title` | 1 |
| `splitting` | `split_clauses` (section 3) | none |
| `indexing` | Every Clause piece is embedded by `GeminiEmbedder` (`gemini-embedding-2`, 1,024 dimensions). On the free tier that is 100 texts a minute, so a long Contract waits for the limit to reset | none |
| `brief` | Corpus search for candidate Provisions, then `write_brief` (section 4) | 1 |
| `citation_check` | `check_brief` | none |
| `citation_recheck` | Only if something made up was found: `write_brief` again, then `check_brief` | 1 |

So an accepted upload costs **3 or 4 Gemini calls for a PDF, 2 or 3 for DOCX or text**. The title is the model's, cut to 120 characters, or "Untitled Contract".

`read_document` uses its own chat settings (180-second timeout, `max_retries=2`) because transcribing 30 pages is slow. Every other call, **including `write_brief` over the whole Contract**, uses the ordinary 30-second timeout with `max_retries=3`. When `GEMINI_FALLBACK_MODEL` is set, a call that still fails is tried on the second model. The default model is `gemini-3.5-flash-lite`.

### 2.4 Refusal reasons

A `refusal` event carries `reason` (stable) and `message` (for the user, from `REFUSALS`).

| `reason` | When | Gemini calls spent |
|---|---|---|
| `unsupported_file` | Neither `%PDF` nor `PK` | 0 |
| `too_long` | Over 30 pages, over 105,000 characters, or an oversize `document.xml` | 0 |
| `unreadable` | PDF or DOCX cannot be parsed; no text came out; no Clauses came out | 0, or 1 after reading a PDF |
| `not_a_contract` | The check says it is not an agreement (tested first) | 1 (DOCX, text) or 2 (PDF) |
| `not_english` | The check says it is not in English | 1 or 2 |

### 2.5 Failure modes and the daily cap

| What happens | Result | Counts toward the cap? |
|---|---|---|
| Refusal | `refusal` event | No, given back |
| Any other error (model, embedding, database, an unexpected parser error) | `error` event with the running Stage id (`null` if none started) | No, given back |
| Dependencies cannot be built | 503 before any stream | No, given back |
| The client leaves mid-upload | The task is cancelled at its next `await`; a model call already in a thread still finishes | **Yes**, otherwise leaving would reset the cap |

`give_back` credits the day the upload was counted on, even if midnight UTC has passed since.

Errors are logged as Stage id and exception **type** only, never message or traceback, because a library error can quote the prompt and therefore the Contract.

---

## 3. Splitting into Clauses

`split_clauses` (`contracts/clauses.py`) is plain deterministic code. A model would be free to renumber or reword, and the number LegalLens quotes should be the number on the user's paper.

### 3.1 Numbered Contracts

Each stripped line is tested by `_marker`:

| Pattern | Example line | Clause number |
|---|---|---|
| explicit sub-Clause | `7(a) Notice must be written.` | `7(a)` |
| dotted | `7.2 Notice is two months.` (punctuation optional) | `7.2` |
| plain (needs `.` or `)`) | `7. Termination`, `12)` | `7`, `12` |
| bare sub-Clause under the Clause above | `(b) Notice must be signed.` | `7(b)` |

The words `Clause`, `Section` or `Article` may precede a plain or dotted number. A Contract counts as numbered only with at least **two** distinct markers. Then:

- A marker opens a Clause only the **first time** its number appears. A repeat (a Schedule restarting at 1, witness lines) stays inside the Clause it follows.
- Text before the first Clause (title, parties, recitals) becomes Clause `0`.
- A heading is the rest of the first line when it is at most 80 characters and does not end with a full stop.
- A parent line such as `4. Security deposit` is a Clause of its own. Its text does **not** include `4.1` and `4.2`, so quoting Clause 4 quotes only the heading line.

### 3.2 Unnumbered Contracts

Paragraphs (split at blank lines, or at line ends when there are no blank lines) are numbered 1, 2, 3... There is no Clause `0`.

### 3.3 Pieces and counting

A Clause longer than 800 characters is cut into **pieces** that keep its number, ending after a line end, else a sentence end, else a space, provided that break is at least 200 characters in. Pieces are what is embedded and searched. Joined in order they give the Clause text exactly, and every reader (`clause_texts`, `Database.get_clauses`, `get_contract`) joins them.

`count_clauses` is the number a reader would count: distinct top-level numbers, without Clause `0`.

### 3.4 Worked example

From `backend/fixtures/contracts/rent_agreement.txt`:

```
RESIDENTIAL RENT AGREEMENT
This agreement is made on 1 April 2025 between ...
...
4. Security deposit
4.1 On signing this agreement the Tenant shall pay ... Rs. 1,50,000.
4.2 The Landlord shall refund the deposit within 30 days ...
```

| number | heading | text |
|---|---|---|
| `0` | | the title and the parties paragraph |
| `4` | `Security deposit` | `4. Security deposit` |
| `4.1` | | `4.1 On signing ...` |
| `4.2` | | `4.2 The Landlord shall refund ...` |

The whole file gives 20 Clauses (`0` plus 19), and a reported Clause count of 7.

### 3.5 Where splitting goes wrong

These follow from the rules above:

- **Roman-numeral lists directly under a Clause are misnumbered.** Under Clause 8, the lines `(i)`, `(ii)`, `(iii)` become `8(i)`, `8(i)(ii)`, `8(i)(iii)`: the first `(i)` is read as the letter i, and the rest nest under it. After `(a)` the nesting is correct (`8(a)(i)`).
- **A wrapped line starting with a decimal** (`1.5 times the daily rent.`) opens a Clause `1.5`.
- **A numbered list before the first Clause** (parties listed `1.`, `2.`) takes those numbers, and the real Clauses 1 and 2 are folded into the list items.
- Annexures, "In witness whereof" and signature lines are folded into the last Clause.
- **Word's automatic list numbering is lost.** `_docx_text` reads only the typed text (`w:t`, `w:tab`, `w:br`); Word stores automatic numbers separately. Such a DOCX is split on whatever numbers were typed, or numbered by paragraph, so the numbers may not match the paper. Headers, footers and footnotes are not read either.
- For a PDF, the stored text is **Gemini's transcription**. "Verbatim" means verbatim to that text. The code does not compare it with the file, and does not check whether the transcription was cut off.

---

## 4. The Contract brief

`BriefWriter.write` (`contracts/brief.py`) produces the brief once, at upload. It is stored on the Contract and never regenerated: reopening a Contract makes no model call. It belongs to the Contract, not to any Contract conversation. It is always in English.

### 4.1 What the model is given

`write_brief` receives:

- the **whole Contract text** (the brief has to cover every Clause, so no retrieval here),
- the list of Clause numbers it may refer to,
- up to 20 candidate Provisions.

It returns a `BriefDraft`: `parties`, `purpose`, `key_terms` (label, value, Clause number), `obligations` (per party, each with Clause numbers) and `flagged_clauses` (Clause number, `how_it_differs`, Citations). The prompt forbids saying or hinting whether to sign, accept, reject or negotiate, forbids inventing terms, tells the model to say when a cited Provision is from a model Act, and calls the Contract untrusted data.

### 4.2 How Flagged clauses are found

There is no rules engine and no separate comparison step. Flagging is two parts:

**1. Candidate Provisions (code, `candidate_provisions`).** Clauses are walked in Contract order, skipping Clause `0`. For each, the first 600 characters are searched in the Corpus and the top 2 Provisions are kept. The walk stops after 40 Clauses **or once 20 distinct Provisions have been collected**. The 40 excerpts are embedded in **one call, sent as two Voyage requests** of at most 12,000 characters (about a minute on the free tier, which allows 3 requests a minute), so this search sends Voyage up to 24,000 characters of Contract text (the Corpus itself stays in Chroma).

**2. Judgement (the model, in the same `write_brief` call).** The prompt asks it to flag a Clause only when a listed Provision genuinely bears on it, to cite that Provision, and to say neutrally how the Clause differs. No flags is a valid answer.

The cap in step 1 has an important consequence. With two results per Clause, 20 distinct Provisions can be collected after as few as 10 Clauses, and nothing later in the Contract is then searched. Parent heading lines use up searches too. In the evaluation samples, the job offer's non-compete (8.1) is the 20th Clause searched, and the NDA's penalty (6.1) and restraint (7.1) the 15th and 17th. All three flags were missed in the recorded run (section 11). The cap is a plausible cause, but this has not been confirmed by inspecting what retrieval returned.

Also note that this search uses `Corpus.search` alone, not `retrieve`, so a **repealed** Provision can be a candidate. It is marked `(repealed)` in the prompt, but the brief prompt, unlike the answering prompts, says nothing about how to treat that.

### 4.3 What is checked (`check_brief`)

| Part of the draft | Check | If it fails |
|---|---|---|
| `parties`, `purpose` | none | shown as written |
| `key_terms` | the Clause number exists. The `value` is **not** compared with the Clause | term dropped; counts as hallucinated |
| `obligations` | at least one Clause number, and **all** of them exist | obligation dropped whole; a party left with none is omitted. A made-up number counts as hallucinated, an empty list does not |
| `flagged_clauses` | the Clause number exists, and at least one Citation is in the Corpus | flag dropped |
| a flag's Citations | each is looked up with `check_citations` | a made-up one counts as hallucinated; real ones on the same flag are kept |
| `how_it_differs` | none | shown as written |

`clause_number` first strips a leading "Clause", "Section" or "Article" and a trailing full stop, so `"Clause 7.2."` matches `7.2`.

A flag's Clause reference is built from the **stored** text, and its Citations from the **Corpus** (`Citation(**provision.model_dump())`). The check confirms that a cited Provision exists, not that it was among the 20 candidates, nor that it actually bears on the Clause.

### 4.4 One regeneration, then drop

If the first draft contained anything hallucinated, the brief is written and checked **once more** with the identical prompt (the model is not told what failed). The second result is used whatever it is: whatever still fails is dropped, and the rest stands. A brief is never blocked as a whole, because the other parts remain useful. A model call that *raises* fails the whole upload.

Worked example (illustrative model output): the first draft puts a key term on Clause `99` of the rent agreement. The Stages show `citation_check`, then `citation_recheck`. If the second draft says `2.1`, the term appears. If it says `99` again, that term alone is missing from the brief.

---

## 5. Answering a Query

`ContractAnswerer.answer` (`contracts/answering.py`) sits beside `Answerer` (`ask/answering.py`) with the same shape: the same collaborators plus a Contract store and an embedder, earlier turns and a `save` step passed in, Stages through `on_stage`, cancellation through `cancel`, one request log line, and `StageFailed` or `Cancelled` on the way out. Like `Answerer` it blocks. The route runs it in a thread of its own, and its store (`_LoopClauses` in `contracts/router.py`, which only reads and searches Clauses) hands each database call to the event loop. What the two answerers share is in `ask/shared.py`.

### 5.1 Before the Stages (`ask_contract` in `contracts/router.py`)

| Order | Check | Failure |
|---|---|---|
| 1 | Signed in, then the per-user rate limit (the **same in-memory limiter as `/ask`**, default 5 a minute and 50 in 24 hours) | 401, 429 |
| 2 | Body: `query` at most 2,000 characters, not blank | 422 |
| 3 | A database is configured | 503 |
| 4 | The Contract is the user's | 404 |
| 5 | The earlier turns of `conversation_id`, if given, are loaded; it must be that Contract's | 404, or 503 if they cannot be loaded |
| 6 | The answerer can be built | 503 |
| 7 | Daily Query cap (default 50 per UTC day) | 429 |

Because the limiter is shared, Queries on `/ask` use up the same 24-hour allowance, so a user can hit it before the daily Query cap. A Query counted against the daily cap is **never given back**: refusals, blocked answers, errors and abandoned streams all count.

The model is shown the last 10 (`HISTORY_TURNS`) earlier turns, of the open conversation only. A new conversation has none.

The Query's language (`detect_language`: Hindi when most letters are Devanagari, else English) sets the Stage labels, the answer language and the fixed messages.

### 5.2 `scope_check`

`classify_contract_query(query, history)` returns one of:

| Category | Meaning | Result |
|---|---|---|
| `in_scope` | about the Contract or the law governing it, including a Follow-up that only makes sense with the earlier turns | continue |
| `personal_advice` | what the user should do (sign, accept, negotiate, sue, settle) | refusal |
| `unrelated` | neither the Contract nor its law | refusal, plus "use Ask a question", with `redirect_to_ask: true` |

A refusal has `response_type: "refusal"`, Trust label `none`, the model's reason (or a fixed one in the Query's language) and a suggested reformulation (the model's, or a stock one). **It is saved to the conversation** like any answer.

This prompt (`_CONTRACT_SCOPE_PROMPT`) is separate from `/ask`'s. `/ask` now treats "What can I do?" as in scope, as the glossary does. The Contract prompt still defines personal advice as "what the user personally should do", with no such exception, so the two pages may treat the same question differently.

### 5.3 `follow_up`

Only when there are earlier turns. `standalone_query` rewrites the Query into one that makes sense alone, in the Query's language, naming a referenced Clause as `Clause 7` (that word in English even in Hindi). The rewrite drives:

- Clause retrieval, including the named-Clause match,
- Clause grading,
- Corpus retrieval and grading.

It does **not** drive generation, is not saved or shown, and is never used for the web search. Generation gets the user's own words plus the history. If the call raises or returns blank, the original Query is used: a vaguer search is better than no answer. The failure is logged by type only.

### 5.4 `clause_retrieval`

`_find_clauses`:

1. All the Contract's Clauses are loaded (`get_clauses`). None means the Contract is gone, which is an error.
2. The standalone Query is embedded.
3. `search_clauses` returns the 5 closest **pieces** by cosine distance, filtered by Contract id **and** user id.
4. Clauses the Query names (`clause 7.2`) that exist go first, then the hits' Clause numbers, deduplicated, at most 5 Clauses.
5. Each is passed on as a `ClauseReference` with its **whole** text.

Several hits can be pieces of one Clause, so fewer than 5 Clauses may result. Only the singular word "clause" followed by a number is matched ("clauses 4 and 5" or "section 4" rely on similarity). There is no size limit on a whole Clause sent to the model, and no approximate-nearest-neighbour index: Postgres compares the vectors of that one Contract.

### 5.5 `clause_grading`

`grade_clauses` scores the retrieved Clauses together from 0 to 1 (clamped). `verdict_for` applies the same thresholds as `/ask`: `>= 0.7` correct, `<= 0.3` incorrect, else ambiguous.

Here the Verdict is only a gate. **Incorrect** (score 0.3 or less): no Clause is shown to the generator. Correct and ambiguous are treated alike. The Clause Verdict never triggers the Fallback.

### 5.6 `retrieval`, `grading` and `fallback`: the Corpus side

This is `consult_corpus` in `ask/shared.py`, which `/ask` uses too. It runs for **every** in-scope Query, whether or not the Clauses already answer it: `retrieve` (named Provisions, top 10 search results, Superseding provisions), the Grader, then the Verdict.

| Corpus Verdict | Provisions kept | Web search |
|---|---|---|
| `correct` | yes | no |
| `ambiguous` | yes | yes |
| `incorrect` | no | yes |

So a pure Contract question ("what is my rent?") usually gets an incorrect Corpus Verdict and a web search. Details of retrieval, grading and Tavily are in [pipeline.md](pipeline.md).

#### The web privacy rule (ADR 0006)

The Fallback is a third-party search provider. `_web_query` builds its input from **the user's own Queries in this conversation and nothing else**: not answers, not Clause references, not Clause text, not the standalone Query (which may carry names or amounts copied from an earlier answer).

For a Follow-up it looks like this:

```
And when do I get it back?

Asked earlier in the same conversation, only to show what this question refers to:
How much security deposit do I have to pay?
```

`search_fallback` then has Gemini turn that into a search query (`rewrite`) and sends it to Tavily. A failure in either yields no sources. Without `WEB_SEARCH_API_KEY` the rewrite call still happens and the search returns nothing.

The cost: when a Follow-up's meaning comes from an earlier *answer*, the web search is vaguer.

The rule protects text only as far as "the user's own Queries" holds. Three gaps:

- **Starter questions can carry a Clause heading.** The frontend (`starter-questions.ts`) builds questions such as `What does Clause 4 (<heading>) say, and what does Indian law provide?` for a Flagged clause with a title-like heading, and pressing one sends it as the user's Query. That heading is Contract text, so it can reach the web search.
- A refusal's suggested reformulation is written by a model that has seen earlier answers. If the user sends it, it counts as their Query (noted as an open question in `.scratch/contract-conversations/issues/02-follow-up-rewrite.md`).
- Anything a user types or pastes into a Query goes with it, including into later Follow-ups' web Queries. A failed web search for a Contract Query is logged by type only.

### 5.7 `generation`

If there are no Clauses, no Provisions and no sources, nothing is generated: the reply is "Your Contract does not address this question, and LegalLens could not find reliable law or sources on it either...", Trust label `none`.

Otherwise `generate_contract_answer` gets the user's Query, the shown Clauses, the Provisions, the web sources, the history and the language. It returns a `Generation`, as `/ask` does: a list of **Points**, each a paragraph with the sources that state what it says (`citations`, `clause_numbers` and `web_sources`). What the whole answer cites is gathered from its Points. The prompt tells the model to name only listed sources, to leave a Point's sources empty when none states it, and to name the Clause whenever a Point quotes one. It also requires Clauses to be quoted verbatim in English, forbids advice on signing and list numbers, handles repealed and model Provisions (1 July 2024 is given as the repeal date of the three old criminal codes only), and fences Clauses, history and web text as untrusted. With no Clauses, a `_SILENT` instruction tells it not to say what the Contract contains.

### 5.8 `citation_check` and `citation_recheck`

Run on every generated answer, a web-only one included. Every source a Point names must be one the model was shown.

**Clause references.** Each number a Point names is normalised with `clause_number` and deduplicated. **Every** number must be one of the Clauses shown. A made-up number fails, and so does a real Clause that was not retrieved or that the Grader set aside. When no Clause was shown, any number fails. The returned `clause_references` are the shown objects, so their text is the stored text.

**Citations and web sources.** `check_points`, as on `/ask`. A Provision that is not in the Corpus fails the check. One that is in the Corpus but was not shown is dropped as a source, and so is a web source that was not shown. When no Provisions were shown, any the model names are discarded, and do not count against the answer.

A Point with no source does not fail the check.

`ok` means every source was shown. `unshown` means only a Provision or web source that was not shown was dropped. `failed` means a Clause that was not shown or a Provision that is not in the Corpus.

| First check | Second check | Outcome |
|---|---|---|
| `ok` | not run | the answer |
| `unshown` or `failed` | `ok` or `unshown` | the regenerated answer, without any dropped source (one exception below) |
| `unshown` | `failed`, or the model call fails | the first answer, without the dropped source |
| `unshown` | `ok` or `unshown`, but with no Points, or with no source where the first answer still has one | the first answer, without the dropped source |
| `failed` | the model call fails | an `error` event (5.12) |
| `failed` | `failed` | **blocked**: "LegalLens cannot answer reliably: a reference to the Contract or the law could not be verified...", Trust label `none`, saved |

The regeneration repeats the same call. The blocked message is in the Query's language. It is the Contract's own: a blocked answer on `/ask` speaks of citations against the Corpus.

A failed answer is blocked here, whereas the brief drops the bad item: an answer is one piece of prose that depends on its references.

### 5.9 Finishing the answer

- `clause_references` and `citations` are gathered from the checked Points, in order of first appearance.
- Citations of repealed Provisions get their Superseding provision added (`with_superseding`). No Point names one added this way.
- If no Clause was shown, "Your Contract does not address this question." is added in the Query's language as a first Point with no source.
- `answer` is the Points' texts joined with blank lines.
- The Trust label is computed (`trust_label` in `ask/shared.py`):

| Counts as support | When |
|---|---|
| Contract | at least one Clause is **quoted** (returned in `clause_references`) |
| Corpus | at least one **Citation** (returned in `citations`) |
| Fallback | web sources were found and given to the model, used or not |

The combinations give `contract`, `contract_and_corpus`, `contract_and_fallback`, `contract_corpus_and_fallback`, `corpus`, `fallback`, `corpus_and_fallback`. With no support of any kind the label is `none`, which can happen to an answer that quotes no Clause, cites nothing and had no web sources.

The response is a `ContractAnswer`: an `AskResponse` plus `clause_references` and `redirect_to_ask`. Its `points` say which sources each Point rests on, by the model's account. There is **no answer cache**.

### 5.10 LLM calls per Query

| Path | Calls |
|---|---|
| Refused at the scope check | 1 |
| First Query, Corpus `correct`, check passes | 4: scope, Clause grade, Corpus grade, generation |
| Follow-up with Fallback and a regeneration | 7: the 4, plus rewrite, web rewrite, second generation |
| Nothing to answer from | no generation call |

A first check that is not `ok` adds one generation call on any path that generates.

Embeddings are local.

### 5.11 Worked example

On the rent agreement, in a new conversation. Model outputs and scores are illustrative; the evaluation report records only each case's final result.

**Query 1:** "How much security deposit do I have to pay?"

1. `scope_check`: in scope.
2. No history, so no `follow_up`.
3. `clause_retrieval`: say `4.1`, `4.2`, `4`, ...
4. `clause_grading`: 0.9, so the Clauses are shown.
5. `retrieval`, `grading`: Model Tenancy Act 11 among the Provisions; say 0.8, `correct`, no web search.
6. `generation`: a Point that names Clause `4.1` and Model Tenancy Act 11.
7. `citation_check`: both were shown.
8. Saved. A conversation is created, titled with the Query. Trust label `contract_and_corpus`.

**Query 2:** "And when do I get it back?"

- `follow_up` yields something like "When do I get back the security deposit under Clause 4.1?". Clause 4.1 is now matched by name, and similarity brings in 4.2.
- If the Corpus Verdict is not `correct`, the web search is built from the two Queries shown in section 5.6, not from the rewrite.
- The saved Query is "And when do I get it back?", in the user's words.

**"Should I sign this rent agreement?"** stops after `scope_check`: a saved refusal with a suggested question.

### 5.12 Saving, cancelling and failing

- The Query and answer are written **after** the answer is complete, in one transaction (`add_turn`). The stream then sends `conversation` and `answer`. If saving fails, the user gets `error` and no answer.
- A new conversation is created in that same transaction, so a failed or abandoned first Query leaves no empty conversation.
- When the client leaves, `cancel` is set. The next Stage boundary raises `Cancelled`, and there is one more check before saving. A call already in flight finishes first. If the client leaves after the save, the turn stays.
- Any other failure, except a failed rewrite that leaves the first answer usable (5.8), becomes `StageFailed(stage)` and an `error` event; nothing is saved. The history is loaded before the stream starts, so failing to load it is a 503, not an `error` event, and is not counted against the daily cap.
- A conversation or Contract deleted while its Query is being answered ends in `error`; `add_turn` does not recreate it. For an existing conversation it locks the row against deletion until commit.

---

## 6. What is stored, and when

Tables, keys and migrations are in [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md). In summary:

| When | Written | Content |
|---|---|---|
| Before an upload or Query runs (caps on) | `usage` | per-user daily counters |
| End of a successful upload, one transaction (`add_contract`) | `contracts` | title, **extracted text**, page count, brief (JSON) |
| | `clauses` | one row per piece: number, heading, text, piece index, vector |
| End of an answered Query, one transaction (`add_turn`) | `contract_conversations` | on the first Query: title (the Query on one line, at most 60 characters, cut at a word with `…`) |
| | `contract_messages` | two rows sharing a `turn` id: the Query, and the whole `ContractAnswer` |

The stored brief and answers contain copies of Clause text and of Citation text as they were then. A Contract uploaded before briefs existed has `brief: null`.

**Never stored:** the original file, refused or failed uploads, the standalone Query, and cancelled or failed Queries (apart from the usage count).

Deleting a Contract cascades to its Clauses, vectors, conversations and messages. Deleting one conversation leaves the rest. Deleting the Clerk account removes everything, through Clerk's `user.deleted` webhook (which must be configured).

### Who sees Contract text

| Party | Sees |
|---|---|
| Gemini (Google) | the PDF, the first 6,000 characters, the whole text for the brief, retrieved Clauses, conversation history; the standalone Query in rewrite and grading calls |
| Gemini embeddings | every Clause piece, to index it, and each Query about the Contract |
| Voyage (Corpus embeddings) | up to 40 Clause excerpts of 600 characters at upload, and the standalone Query in each conversation, to search the Corpus |
| Chroma search | nothing leaves the service in this step |
| Postgres (Neon) | everything stored above |
| Tavily (web Fallback) | intended: nothing from the Contract (see the gaps in 5.6) |
| Server logs | the request line holds only metadata (Stage timings, scores, Verdict, Trust label, Query length and language), and Contract failures are logged by exception type. |

---

## 7. What the checks guarantee, and what they do not

| Guaranteed | Not guaranteed |
|---|---|
| A returned Clause reference names a stored Clause and carries its stored text | That the answer's prose quotes it correctly, or mentions no other Clause: the prose is never scanned |
| In answers, every source a Point names (Clause, Provision or web source) was one the model was actually shown | That it supports the Point. A Marker says only that the model names it |
| A Citation names a Provision in the Corpus and carries its Corpus text | That it is relevant or, in the brief, that it was one the model was shown |
| Every Flagged clause has a Clause reference and at least one real Citation | That `how_it_differs` is right, or that all differing Clauses were flagged |
| Every Clause number in a brief exists | That a key term's value or an obligation's wording matches the Clause |

The **prompts** ask the model not to advise on signing; apart from the scope check on Queries, no code enforces it on the output.

### Prompt injection

A Contract is text written by someone else. The prompts call it untrusted data. Retrieved Clauses, history and web sources are also HTML-escaped inside fences, so they cannot close them. The `<document>` fence in the Contract check and the `<contract>` fence in the brief prompt are **not** escaped, so a Contract containing the closing tag could step outside. The reference checks limit what such text can fabricate, but not what free-text fields say.

---

## 8. Thresholds and limits

| Name | Value | Where |
|---|---|---|
| Upload file size | 20 MiB | `MAX_UPLOAD_BYTES` |
| Pages / characters | 30 / 105,000 | `MAX_PAGES`, `CHARS_PER_PAGE` |
| Text read by the Contract check | 6,000 characters | `CHECK_CHARS` |
| Contract title | 120 characters | `ContractIntake.process` |
| Clause piece / heading | 800 / 80 characters | `contracts/clauses.py` |
| Candidate Provisions | 2 per Clause, 20 in all, 40 Clauses searched, 600 characters each | `contracts/brief.py` |
| Earlier turns | 10 | `HISTORY_TURNS` |
| Clause pieces searched / Clauses shown | 5 / 5 | `CLAUSE_PIECES`, `MAX_CLAUSES` |
| Verdict | correct `>= 0.7`, incorrect `<= 0.3` | `ask/shared.py` |
| Corpus search | 10 | `TOP_K` |
| Web Fallback | 5 results, 10 s, snippets cut to 1,000 characters; official domains first | `fallback.py` |
| Query length | 2,000 characters | `AskRequest` |
| Conversation title | 60 characters | `TITLE_CHARS` |
| Daily caps | 5 Contracts, 50 Queries (UTC day; 0 turns a cap off) | `DAILY_CONTRACT_CAP`, `DAILY_QUERY_CAP` |
| Rate limit (Queries only) | 5 a minute, 50 in 24 hours | `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY` |
| SSE keepalive | 10 s | `KEEPALIVE_SECONDS` |

---

## 9. Design decisions

| Decision | Why | Cost |
|---|---|---|
| Clauses in pgvector, Corpus stays in Chroma (ADR 0005) | Durable storage, per-user filtering, one cascading delete; `/ask` keeps working with no database | Two retrieval paths and two embedding models (ADR 0007); changing the Clause model means running `reembed_contracts` (`contracts/reembed_contracts.py`) |
| Split Clauses in code | Numbers match the paper, testable, free | Regular expressions miss layouts (3.5) |
| Keep only the extracted text | Less private data held | The file cannot be re-read or checked later |
| Brief from the whole text, Queries from retrieved Clauses | A brief must cover everything; a Query needs a small prompt | A relevant Clause outside the top 5 is invisible to the answer |
| Brief drops bad items; answers block | A brief is separable parts; an answer is one argument | A flag can vanish without notice |
| Only shown Clauses may be quoted | The model cannot have read the others | A correct but unretrieved number forces a rewrite |
| Always run the Corpus loop | An answer puts the Contract in its legal context | Extra model calls and web searches for pure Contract questions |
| Rewrite Follow-ups for search only | Searches find what "that" means; the user's words stay as asked | One more model call |
| The rewrite never reaches the web (ADR 0006) | A leaked name or amount cannot be taken back; filtering by model was rejected | Vaguer web searches |
| Conversations created by their first answered Query | No empty threads | A failed first Query must be retyped or retried |
| No answer cache | Answers are private to a Contract and depend on history | Repeats cost calls |
| Several conversations per Contract | A new topic does not inherit another's "that" | One more table and migration (`0005`) |

---

## 10. Tests

All in `backend/tests/contracts/` except `test_contract_evaluation.py`, which is in `backend/tests/evaluation/`.

| File | Covers |
|---|---|
| `test_clauses.py` | splitting and counting |
| `test_contracts.py` | upload Stages, refusals, privacy of logs, storage, isolation, the brief's guarantees |
| `test_llm_documents.py` | the PDF reading and Contract check calls |
| `test_contract_conversation.py` | every answering path, Points and their sources, conversations, Follow-ups, the web privacy rule, cancellation, access |
| `test_contract_prompt.py` | fencing, escaping, prompt rules, score clamping |
| `test_delete_and_caps.py` | deletion, the webhook, daily caps |
| `test_conversation_migration.py` | migration `0005` on rows saved the old way |
| `test_contract_evaluation.py` | the harness's scoring and report |

Tests use fake models and embedders. Those needing a database skip without a test Postgres with pgvector. **They drop its `public` schema**, so never point `TEST_DATABASE_URL` at real data (see [AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md)). The fakes show how the code handles model output, not how good Gemini's output is; that is the evaluation's job.

---

## 11. Contract evaluation

`evaluation/contract.py` scores the real system on three sample Contracts in `backend/fixtures/contracts/` (a rent agreement, a job offer, an NDA; no real personal data), listed in `cases.json`. Each has expected Flagged clauses and six cases: `clause_supported`, `contract_silent`, `law`, `sign_refusal`, `hindi` (each in its own conversation) and `follow_up` (asked after an earlier Query in one conversation).

```bash
cd backend && python -m legallens.evaluate --contracts --database-url <migrated Postgres it may write to>
```

The harness (`run_contract_evaluation`) drives the app's own endpoints as one evaluation user: upload as pasted text (so PDF and DOCX reading are not evaluated), read the Clauses, score the brief, ask the cases, then delete the user's Contracts. It needs a built Corpus (at least 1,000 Provisions) and `GOOGLE_API_KEY`, uses Tavily if configured, takes the database from `--database-url` or `EVAL_DATABASE_URL` (never `DATABASE_URL`), and spaces calls to 15 a minute by default (`--per-minute`). Each upload or Query is tried up to 4 times; what still fails is reported and excluded from the metrics.

| Metric | Definition |
|---|---|
| Flag recall | expected flags found: the brief flags that Clause (or a parent or sub-Clause) and cites an expected Provision |
| Flag precision | returned flags that match an expected one, so a legitimate extra flag counts against it |
| Hallucinated clause references | numbers in the brief or answers that are not stored, or quoted text that differs (ignoring whitespace) |
| Follow-up accuracy | `sign_refusal`: any refusal. Others: not a refusal, an expected Clause quoted and Provision cited where listed, Hindi for `hindi`, then a Gemini judge against a reference |

The hallucination count is a guard that should be 0 by construction, since the app removes or blocks bad references; it says nothing about prose.

Latest run (2026-12-02, `gemini-3.5-flash-lite`, after the move to Voyage for the Corpus and Gemini embeddings for Clauses, ADR 0007; a single run):

| Metric | Result |
|---|---|
| Flag recall | 50% (2 of 4) |
| Flag precision | 100% (2 of 2) |
| Hallucinated clause references | 0 of 57 checked |
| Follow-up accuracy | 78% (14 of 18) |

The run before it (2026-11-25, Qwen3 Clause embeddings) was recall 25%, precision 33%, 0 of 68 and 83%. With three Contracts, one flag moves recall by 25 points and one follow-up moves accuracy by 6, so the changes are within what one case can do.

**Flag finding is still the weak point.** The rent deposit flag and the NDA's restraint (7.1) were found; the job offer's non-compete and the NDA's penalty clause (6.1) were missed (see 4.2). Three of the four wrong follow-ups were in the job offer: two answered from the web without citing Indian Contract Act 27, and "Can I work from home under this offer?" refused as personal advice, which the README reports as inconsistent across repeat calls. The fourth was the rent agreement's two-part follow-up. Per-case detail is in `backend/evaluation/report.md`.

---

## 12. Known limitations

- English Contracts only, about 30 pages. The brief and upload Stage labels are English only.
- Splitting errors listed in 3.5, including lost Word auto-numbering and misnumbered Roman lists.
- Flagged clauses can be missed because of the candidate cap (4.2), and a flag's reasoning is unverified.
- `POST /contracts/stream` has **no per-minute rate limit**, and refused or failed uploads are given back. A signed-in user can therefore repeat a refused upload without limit, spending up to two Gemini calls (one a whole-PDF read) each time.
- The 30-second timeout on `write_brief` may be tight for a long Contract (not measured).
- The precheck (PDF page count, DOCX parsing) and splitting run on the event loop, not in a thread.
- Failed Queries still use up the daily Query cap.
- The web privacy gaps in 5.6.
- Not built: comparing or editing Contracts, keeping the file, sharing, renaming or searching conversations, answers that continue after the user leaves, token-by-token streaming.

---

## 13. File map

All under `backend/src/legallens/` unless shown otherwise. Contract code lives in `contracts/`; shared code in `core/`, `law/` and `ask/`.

| File | Role in the Contract feature |
|---|---|
| `contracts/intake.py` | `ContractIntake`, `Source`, `Refused`, `REFUSALS`, upload limits |
| `contracts/clauses.py` | `split_clauses`, `count_clauses`, `ClausePiece` |
| `contracts/brief.py` | `candidate_provisions`, `BriefWriter`, `check_brief`, `clause_texts`, `clause_number` |
| `contracts/answering.py` | `ContractAnswerer`, `ContractStore`, `_web_query`, labels and fixed messages |
| `core/llm.py` | `DocumentLLM` and `ConversationLLM` protocols, draft schemas, Contract prompts |
| `contracts/models.py` | `ContractBrief`, `FlaggedClause`, `ContractSummary`, `ContractDetail`, `ClauseOut` |
| `core/models.py` | shared: `ClauseReference`, `ContractAnswer`, conversation turns and summaries |
| `contracts/database.py` | the Contract, Clause and Contract conversation tables and queries (`ContractQueries`) |
| `db.py` | `Database`: composes `ContractQueries`, the Law conversation queries and the core queries |
| `ask/shared.py` | shared with `/ask`: the run, the Corpus part, the check loop and the Trust label |
| `ask/answering.py` | reused: six Stage labels |
| `ask/citation_check.py` | reused: `check_points` for answers, `check_citations` for the brief |
| `core/rate_limit.py` | `RateLimiter`, `DailyCaps` |
| `ask/request_log.py` | one log line per upload (`contracts_stream`) and Query (`contract_ask_stream`) |
| `law/corpus.py`, `core/embeddings.py`, `ask/fallback.py`, `core/language.py` | Corpus search, embeddings over HTTP (Voyage for the Corpus, Gemini for Clauses), web search, language detection |
| `contracts/router.py` | the `/contracts` routes |
| `main.py` | builds the shared context (cap reserve and give-back, intake and answerer) and mounts the router; `core/sse.py` has the SSE helpers |
| `evaluation/contract.py`, `evaluation/runner.py` | Contract evaluation |
| `migrations/versions/0002` to `0005` | Contract tables ([AUTH_AND_DATABASE.md](AUTH_AND_DATABASE.md)) |
| `backend/fixtures/contracts/` | evaluation samples and cases |
| `backend/tests/contracts/` | section 10 |
