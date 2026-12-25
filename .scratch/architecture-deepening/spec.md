# Five architecture changes

**Status:** approved 2026-12-25, to be built natively in the order below

From the architecture review of 2026-12-25. Its five candidates are independent, so each has its own plan and its own branch. Terms are defined in `GLOSSARY.md`; "module", "interface", "seam" and "adapter" are used as in the review.

## Problem Statement

Removing the Contract features (ADR 0009) left interfaces built for two features that now serve one, and some rules are written in several places that have drifted. A maintainer has to hold several files in mind to follow one Query, and the app cannot look up an Article by its number, not even from its own "ask about this Provision" link.

## Goals

- One Query can be read top to bottom.
- Each of these rules has one home: how a Provision is named, how a refused token is handled, how sources are numbered, how Gemini is called.
- "Article 21" is looked up directly, as "IPC 302" already is.

**Must not happen:** a changed prompt or structured-output schema; a changed answer, apart from Queries that name an Article; a saved Law conversation that no longer opens; a paid evaluation run without the user's go-ahead.

**Not goals:** moving files for tidiness, new features, any database change, and the fixed text props of `ConversationList`.

## Order

| # | Change | Review | What a user could notice |
|---|---|---|---|
| 1 | Law answering without `shared.py` | 1 | Nothing |
| 2 | One module names Provisions | 2 | Queries that name an Article find it |
| 3 | One reading of an answer | 5 | Nothing, for answers the backend can write |
| 4 | One module for Law conversation requests | 4 | A refused token is replaced and the request sent again, without a press of Try again |
| 5 | One module calls Gemini | 3 | Nothing in the app; the evaluation spaces every request |

Change 1 comes first because it touches the most-changed code. Change 3 uses a file from change 2, and change 4 edits a file that change 3 has edited. Change 5 is last because only a paid run can check it fully.

---

## Change 1: Law answering without `shared.py`

`shared.py` was built for two answerers. One is left, so its generic check loop, its `run(work=...)` and its rewrite callback vary for nobody.

**Decisions**

- `ask/retrieval.py` (new) holds `retrieve`, `TOP_K`, the Verdict thresholds, `Verdict` and `verdict_for`. It has two real callers: the pipeline and the evaluation.
- `ask/pipeline.py` holds one class per Query, whose steps are plain methods in the order they run. It also holds what those steps fill in or raise: `Decisions`, `SearchReport`, `Cancelled`.
- `ask/answering.py` holds the `Answerer`: cache, Stage labels, cancellation, the log line, saving, and turning a failure into `StageFailed`.
- `ask/shared.py` is deleted. Imports go one way: answering → pipeline → retrieval.
- One callback stays: the pipeline names each Stage as it starts, which is also where cancellation is noticed.
- `Answerer`'s interface does not change.

**Must stay true:** an answer is cached before it is saved; a cache hit is saved and logged, with no Stages and no report; a failed save is logged by type only.

**Approaches:** (a) *the above, chosen*; (b) join the three files, which moves the callbacks without removing them; (c) leave the pipeline and only rename `shared.py`, which fixes nothing.

## Change 2: One module names Provisions

The backend finds nothing for "Article 21". The evaluation, the label file and the frontend each carry their own Article rule.

**Decisions**

- `law/refs.py` stays the module, and gains the Constitution, Articles, and `provision_name` ("Constitution of India, Article 21").
- What a Query can now name:

| Written | Found |
|---|---|
| "Article 21", "Art. 21", "अनुच्छेद 21" | Constitution of India 21 |
| "Article 19(1)(a) of the Constitution" | Constitution of India 19 |
| "Constitution of India, Article 21A" and "BNS, section 103" (as the app writes names) | the Provision |
| "section 302 IPC, section 103 BNS" | those two, and not also IPC 103 |
| "Article 137 of the Limitation Act", "Article 5 of my rent agreement" | nothing |

- Known limits, to be documented: "Articles 14 and 21" finds only 14 (Sections have the same limit), and "Limitation Act Article 65" is read as the Constitution's.
- `ProvisionRef` becomes a subclass of `ProvisionKey`. The review suggested one type, but `ProvisionRef`'s field descriptions are part of what Gemini is sent. As a subclass its schema stays identical (checked) and the evaluation can use `ProvisionKey` throughout.
- Bare `(act, number)` pairs stay as dictionary keys and return values. Replacing them would touch about 20 places and hide nothing from a caller.
- The frontend's copy of the Acts and aliases becomes one JSON file, `frontend/src/lib/act-names.json`. A backend test fails when it differs from `ACT_ALIASES`. The two apps deploy separately, so neither imports from the other at run time.

**Measured with a prototype of these patterns:** of the 61 golden and Follow-up Queries, one reads differently: "And what does Article 19 say?". The other 60 name the same Provisions as before, so their retrieval cannot change. The case's rewrite, "What does Article 19 of the Constitution of India say?", changes too. With a small test Corpus, today's retrieval misses Article 21 for the app's own link when twelve other Provisions repeat the question's words. How often the real Corpus misses it has not been measured.

**Approaches:** (a) *the above, chosen*; (b) serve the names from the backend, which makes the frontend wait on a request for a constant; (c) one shared file imported by both, which neither deployment's build folder contains.

## Change 3: One reading of an answer

The screen splits the answer at blank lines and matches Points by position. The copied text uses the Points' own text. They agree only because the backend strips blank lines from Points.

**Decisions**

- `frontend/src/lib/answer-reading.ts` (new) works out the paragraphs, each one's sources, the source numbers and the order of the lists, once. The screen and the copied text only present it. It replaces `lib/markers.ts`.
- **Points win.** With Points, the paragraphs are the Points' own text. Without any (a refusal, or an answer saved before Points were recorded), they are the whole answer split at blank lines, with no numbers.
- A source that a Point names but that is not on the answer's lists gets no number, on screen or copied. Today it uses up a number, and the copied text prints one that leads nowhere.
- The last two rules differ from today only for answers the backend cannot write. Two existing test expectations change with them.
- Which Provisions a paragraph mentions, and where each repealed one is first named, moves to the same module.
- The display options nobody uses go: `foldSources`, `level` and the card's `heading`. The look stays as it is.

**Approaches:** (a) *the above, chosen*; (b) keep matching by position and make the copy do it too, which keeps the hidden dependence on blank lines; (c) have the backend send numbers, which old saved answers would lack.

## Change 4: One module for Law conversation requests

Four places build the token header, the address and the reading of status codes. They have drifted: deleting asks for a fresh token after a refusal, asking does not.

**Decisions**

- `frontend/src/lib/law-conversation-requests.ts` (new) lists, loads, asks and deletes. It turns every response into a named outcome: session, gone, busy, invalid, unavailable, unreachable, other, aborted.
- **One token rule.** On a 401 it asks Clerk for a fresh token. If that is a different token, it sends the request once more. If not, the outcome is "session". This is safe for asking: the backend checks the token before it counts the request or does any work.
- A conversation that is already gone counts as deleted.
- `Conversation` drops its eight fixed props and keeps the seven that vary. As it now belongs to Ask, it moves from `app/chat/` to `app/ask/`.
- No injected adapter. The review suggested an in-memory one, but `fake-backend.ts` already stands in at `fetch`, so the screen tests also cover the real reading of responses.

**Approaches:** (a) *the above, chosen*; (b) a port with HTTP and in-memory adapters, a second seam beside the one the tests use; (c) only share a `fetch` helper, which leaves the status codes in four places.

## Change 5: One module calls Gemini

The judge builds its own model three times, and its tests patch LangChain. The evaluation's pacing wraps each call from outside, so it does not count retries or calls to the backup model.

**Decisions**

- `core/gemini.py` (new) owns the model names, retries, the backup model, timeouts and pacing, behind `ask(schema, prompt)`. `GeminiLLM` and `GeminiJudge` keep only their prompts.
- It stays in `core` and is not split by feature, as ADR 0008 decided.
- **Pacing counts real requests**, through a hook on the HTTP client. Checked against a local fake server: the hook sees each retry, and waiting in it does not use up the timeout. The app passes no pacing, so nothing changes there.
- **The judge keeps its settings:** one try, 30 seconds (60 for faithfulness), and no backup model, so that one model does all the judging.
- `ThrottledLLM` and `ThrottledJudge` go.
- `standalone_law_query` loses its `language` argument. Its docstring promises that language, but the prompt always asks for English, which is right. The prompt text does not change.
- Backup-model requests share the pace although their quota is separate. That is slower than it need be, never too fast.

**Approaches:** (a) *the above, chosen*; (b) write our own retry loop to count tries, which replaces working code; (c) LangChain's own rate limiter, which counts calls and not retries.

---

## Testing

- Every change ends with all tests of the side it touches passing. For the backend that means none skipped, so the test Postgres must be running (`docker start legallens-test-pg`).
- Tests go through the interface that stays: `Answerer`, `find_references`, `readAnswer`, the requests module, `Gemini`.
- **Paid runs, each only after the user agrees:** the "Article 19" Follow-up case after change 2, and `--retrieval --grader` (35 Gemini calls, plus Voyage tokens) after change 5.
