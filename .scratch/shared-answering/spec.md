# One shared module behind Law and Contract answering

**Status:** ready-for-agent

From the architecture review of 2026-12-18 (candidate 1) and the grilling session that followed. Terms are defined in `GLOSSARY.md`.

## Problem Statement

A Query in a Law conversation and one in a Contract conversation are answered by two modules that repeat the same work: `Answerer` with the pipeline in the ask package, and `ContractAnswerer` in the contracts package. Three things are written twice:

- **The run:** Stages with labels, cancellation, the request log line, and turning a failure into `StageFailed`.
- **The Corpus part:** retrieval, the Grader, the Verdict and the Fallback.
- **The check loop:** generate, check, regenerate once, then block.

The Law pipeline also calls `_answer` from five places with a hand-written Trust label each time. The copies have drifted:

- A Clause counts towards the Trust label only when quoted, but Provisions count as soon as the model is shown them. The label's on-screen text says the answer rests on those Provisions.
- When no Clause was shown, a Clause number the model names anyway is dropped while the prose still mentions it. The comment in the code says this fails the check; `docs/guides/CONTRACTS.md` says it is dropped.

## Solution

One synchronous module in the ask package owns all three parts and the Trust label rule. `Answerer` and `ContractAnswerer` stay as two modules with the same interface shape, and supply only what differs. The move comes first with no change to answers. Two visible changes follow, each on its own.

## Decisions

**The shared module**

- It lives in ask. Contracts may already import ask (ADR 0008). It must know nothing about Clauses or Contracts: whatever is particular to a Contract is passed in.
- It is internal. Only the two answerers use it. Routes and the evaluation keep going through the answerers, and nothing outside the answering modules calls `answer_query`.
- It is synchronous. The LLM, Corpus, Fallback and embedder are all blocking calls.

**What each answerer keeps**

- `Answerer`: the Law scope check, the Follow-up rewrite, the answer cache, plain-RAG mode, and the rewrite as the Fallback's web Query.
- `ContractAnswerer`: the Contract scope check, its own Follow-up rewrite, Clause retrieval and grading, the Contract prompt, the Clause reference check, its Stage labels, and a web Query built only from the user's own Queries (ADR 0006).

**The same inputs for both**

- Earlier turns and a save step are passed in. The shared module keeps only the last `HISTORY_TURNS` turns.
- The Contract store shrinks to reading all Clauses and searching them.
- Contract answering runs in a worker thread and reaches the async database through a small adapter that hands each call to the event loop, as saving a Law answer already does.

**Error logs**

- Each answerer says whether its errors are private. Contract errors are logged by type only. Law errors keep their traceback, except a failed save, which stays type only.
- The rule covers the Follow-up rewrite and the web search step too. Today a failed web search logs a full traceback even for a Contract Query.

**The Trust label rule**

- The Corpus counts only when the answer has a Citation, and the Contract only when it has a Clause reference. The Fallback counts whenever its sources were given to the model, since their use cannot be checked.
- The rule is the same for both kinds of Conversation and is decided in one place.

**The Clause check**

- A Clause number that was not shown to the model always fails the check, including when no Clause was shown.

No ADR: these choices are easy to reverse. `GLOSSARY.md` already states the new Trust label rule.

## Testing Decisions

- Law answering is tested at the `Answerer` interface (existing), and Contract answering over HTTP through the app factory (existing).
- The shared module has no tests of its own. It is covered through the two answerers, so it can be reshaped freely.
- Contract conversation tests skip when there is no test Postgres. Run them with one: a skipped run proves nothing here.

## Out of Scope

- Having an answer report its rewrite, retrieved Chunks and failed steps for the evaluation (candidate 3). The shared module gives that work one place to go.
- The missing 503s on the other Contract routes (candidate 2).
- The Contract chat's missing length limit and sign-in link (candidate 4).
- Merging the two Conversation stores (candidate 5), and splitting the LLM client (ADR 0008).
- Changing Trust labels on answers already saved. They keep the label they were given.

## Comments
