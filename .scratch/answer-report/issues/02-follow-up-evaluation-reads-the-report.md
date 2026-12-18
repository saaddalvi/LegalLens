# 02: The Follow-up evaluation reads the report

**What to build:** the Follow-up evaluation takes the rewrite and its retrieved Provisions from the answer it judges. See `../spec.md`.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] A case is rewritten once per try, by the `Answerer`. Recall, rewrite text and language check describe the judged answer.
- [ ] A failed rewrite is retried by answering again, within the shared 4 tries. If none succeeds, the case is excluded.
- [ ] A case whose answer fails on every try keeps the Recall of its last try that rewrote and retrieved.
- [ ] A wrongly refused case has no Recall and still counts in the scope check. The "not measured" sentence says so.
- [ ] `_RetryingRewrites` is gone and the pipeline no longer exports the rewrite step.
- [ ] Docstrings and section 11 of `docs/guides/evaluation.md` describe the new method. That file had uncommitted changes on 2026-12-18: keep them.
- [ ] The backend suite passes with a test Postgres running.
- [ ] Run the live evaluation once (`python -m legallens.evaluate --follow-ups`) and record the result in section 11.4. The user approved this run on 2026-12-18: about 40 to 60 Gemini calls plus Voyage.
