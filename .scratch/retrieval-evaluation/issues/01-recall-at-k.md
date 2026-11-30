# 01: Recall@k from one free command

**What to build:** The maintainer runs the evaluation command with a new retrieval option and gets a "Retrieval evaluation" section in the report: how much of the expected law the app's retrieval step finds for each golden Query, and at what rank. It needs only a built Corpus, with no Gemini or web search key. The measured figures are published in the README and the interview guide.

This also makes the report able to hold several sections that are replaced independently, which ticket 02 relies on. Do that first. See the [spec](../spec.md) for the metric definitions.

**Blocked by:** None (can start immediately).

**Status:** done

Report sections

- [x] The report can hold several delimited sections, and any run replaces only the sections it measured
- [x] An `/ask` run keeps the Contract and retrieval sections; a Contract run keeps the `/ask` and retrieval sections; a retrieval run keeps the `/ask` and Contract sections
- [x] The existing report file still updates correctly

The run

- [x] A new `run_retrieval_evaluation()` takes the golden cases and the Corpus and returns per-case outcomes and aggregates, overall and by category
- [x] It calls the app's own retrieval step, so Provisions named in the Query, the ordering that puts superseded ones behind and the pulled-in Superseding provisions all count as in the app
- [x] Only cases with expected Provisions that do not expect a refusal are measured (30 today)
- [x] It reports recall@5, recall@10, recall over all retrieved, hit@5, hit@10 and MRR, each averaged over cases
- [x] Each case shows the rank of every expected Provision, or that it was not retrieved
- [x] A case with an expected Provision missing from the Corpus is reported as a golden-set error and left out of every metric
- [x] The category option limits which cases run
- [x] The retrieval option together with the Contract option is an error
- [x] The section states the run date, embedding model, categories, case counts, excluded cases with their reasons, and that every listed expected Provision counts as wanted
- [x] `run_evaluation()`, its metrics, the Decisions, the request log line and the HTTP API are unchanged

Tests

- [x] Tests at `run_retrieval_evaluation()` and its report use a real Corpus in a temporary directory and the shared fake embedder
- [x] They cover cases finding all, some and none of their expected Provisions, one found beyond a cut-off, named and Superseding provisions, a Provision missing from the Corpus, and section replacement in every direction
- [x] No test calls Gemini or loads the real embedding model; the backend suite passes

Results

- [x] One real run against the built Corpus, with its section in the report
- [x] The README evaluation section and the interview guide give the figures, their definitions and their limits (small set; recall reads low where a case lists alternatives; repealed-code Queries naming a section are found by direct lookup; not comparable with the embedding comparison's 23 of 26)
