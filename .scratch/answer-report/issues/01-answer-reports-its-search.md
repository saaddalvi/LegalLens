# 01: A Law answer reports its search

**What to build:** `Answered`, and `StageFailed`, carry what a Law answer searched for and retrieved. No answer changes. See `../spec.md`.

**Blocked by:** nothing

**Status:** done

- [x] An answered Follow-up reports the rewritten search Query and the Provisions retrieved for it.
- [x] Provisions are reported even when the Verdict is incorrect and none reaches generation.
- [x] A rewrite call that errors is reported as failed, with the Query as the search Query.
- [x] A failure after retrieval (for example in generation) carries the report on `StageFailed`.
- [x] A scope-check refusal reports no search Query or Provisions, and a cache hit has no report.
- [x] The request log line is unchanged and holds no Query text.
- [x] Contract answers behave as before.
- [x] The backend suite passes with a test Postgres running.
