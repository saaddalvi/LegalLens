# Let a Law answer report its rewrite and retrieved Provisions

**Status:** ready-for-agent

From the architecture review of 2026-12-18 and the grilling session that followed. It was out of scope in `../shared-answering/spec.md`. Terms are defined in `GLOSSARY.md`.

## Problem Statement

The Follow-up evaluation rewrites each Follow-up itself (`standalone_or_original`) and retrieves for that rewrite to measure Recall@10. It then calls the `Answerer`, which rewrites and retrieves again. The reported rewrite and Recall need not be the ones behind the judged answer.

To notice a failed rewrite, which the app swallows, the evaluation also wraps the LLM (`_RetryingRewrites`, passed with a `type: ignore`). The rewrite step is public in the pipeline only for this.

## Solution

A Law answer reports what it searched for and what it found. The evaluation reads that report and no longer rewrites or retrieves on the answer's behalf.

## Decisions

**The report**

- It holds the search Query, the Provisions retrieved for it, and whether the Follow-up rewrite failed.
- It is a separate record on `Answered`, not part of `Decisions`. `Decisions` feeds the request log, which must never hold Query text.
- "Retrieved" means everything retrieval returned, before the Verdict drops any.
- It is filled as answering goes, so a later failure keeps what was already known. `StageFailed` carries it too.
- There is none for a cache hit. A refusal by the scope check has no search Query or Provisions.
- Without history the search Query is the Query and the rewrite has not failed.
- Only a rewrite call that errors counts as failed. An empty rewrite still falls back to the Query as asked and is scored as today.
- Law answers only. Contract answers report nothing new: nothing reads it, and a Contract rewrite can carry Contract text. The shared module still learns nothing about Contracts.

**The Follow-up evaluation**

- Recall with the rewrite, the rewrite text and its language check come from the report of the same attempt that produced the judged answer.
- If every try fails, they come from the last try that had a successful rewrite and retrieved Provisions.
- A failed rewrite means answering the case again. Failed answers and failed rewrites share the same 4 tries, with today's waits. If no try rewrites successfully, the case is excluded from every figure, as today.
- A wrongly refused case has no Recall, in either column. It still counts as a scope-check failure. The report's "not measured" sentence says so.
- The raw-Query baseline still calls retrieval directly.
- `_RetryingRewrites` is removed and the rewrite step becomes private to the pipeline.

## Testing Decisions

- The report is tested at the `Answerer` interface (`tests/ask/test_answering.py`).
- The evaluation is tested at `run_followup_evaluation` (`tests/evaluation/test_followup_evaluation.py`).
- The shared module changes, and Contract answering uses it, so run the whole backend suite with a test Postgres.

## Out of Scope

- Reports for Contract answers.
- The other Law evaluations' own retrieval calls (`evaluation/retrieval.py`), which measure retrieval alone.
- The other candidates from the review.

## Comments
