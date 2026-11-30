# Retrieval evaluation: Recall@k and Grader accuracy

Status: ready-for-agent

## Problem Statement

When a golden Query is answered badly, I can't tell whether retrieval or the Grader caused it.

The retrieval hit-rate in the report is not a retrieval measure. It passes a case when the *answer cites* any one expected Provision, so it also depends on the scope check, the Verdict, generation and the Citation check. A case with three expected Provisions passes on one. A miss in CRAG mode can mean the Grader sent a good retrieval to the Fallback, as with `en-ir-strike`.

The Grader is not measured at all. It decides when CRAG corrects retrieval, which is the whole difference from plain RAG, yet its Verdicts are never compared with what they should have been. The thresholds (ADR 0004) are untested starting values.

The only retrieval measure that exists comes from a one-off embedding comparison script. It ranks Provisions in its own way, not as the app retrieves them.

Measuring either thing today means a full evaluation run, which costs hundreds of Gemini requests from a small free quota.

## Solution

A separate retrieval evaluation that runs the app's own retrieval step, and optionally the Grader, over the golden set and nothing else.

- **Recall@k** is measured on the ordered Provisions the app retrieves for each Query, with no Gemini calls and no keys, so it can be rerun after any change to retrieval or embeddings.
- **Grader accuracy** compares the Verdict on those same Provisions with what the case calls for: a pass when an expected Provision was retrieved, and not a pass when the Corpus does not cover the topic. It costs one Gemini call per graded case, about 35 for the current golden set.

Each writes its own section of the evaluation report, with per-case detail, so a failure can be traced to retrieval or to the Grader.

## User Stories

1. As the maintainer, I want recall@5 and recall@10 over the golden set, so that I know how much of the expected law retrieval actually finds.
2. As the maintainer, I want recall measured over everything retrieved, including Superseding provisions added after the search, so that I know what the Grader and the generator are really given.
3. As the maintainer, I want hit@5 and hit@10 (at least one expected Provision) beside recall, so that I can separate "found nothing" from "found only part of it".
4. As the maintainer, I want the mean reciprocal rank, so that I can tell whether a change moves expected Provisions up even when recall stays the same.
5. As the maintainer, I want each figure broken down by category, so that I can see whether Hindi or repealed-code Queries retrieve worse than English ones.
6. As the maintainer, I want to see the rank of every expected Provision per case, or that it was not retrieved, so that I can name each gap.
7. As the maintainer, I want recall measured on exactly what the app retrieves, including Provisions named in the Query and the ordering that puts superseded ones behind, so that the figures describe the product.
8. As the maintainer, I want to measure recall with no Gemini or web search keys and no quota, so that I can run it freely.
9. As the maintainer, I want recall to be the same on every run against the same Corpus, so that any change in it comes from my change.
10. As the maintainer, I want an expected Provision that is missing from the Corpus reported as a golden-set error, so that a typo is not counted as a retrieval gap.
11. As the maintainer, I want out-of-scope cases left out of retrieval metrics, so that Queries that should be refused don't distort them.
12. As the maintainer, I want to run the Grader on the retrieved Provisions of each golden Query, so that I can judge the Grader apart from the scope check and generation.
13. As the maintainer, I want the false Fallback rate (an expected Provision was retrieved but the Verdict was not correct), so that I know how often CRAG distrusts good retrieval.
14. As the maintainer, I want false Fallbacks split into ambiguous and incorrect, so that I can tell the cases where the Chunks were set aside entirely from those where they were kept.
15. As the maintainer, I want the false pass rate (the Corpus does not cover the topic but the Verdict was correct), so that I know how often CRAG fails to correct.
16. As the maintainer, I want an overall Grader accuracy with the number of cases behind each rate, so that I have one headline figure and can see how little rests on the smaller group.
17. As the maintainer, I want a table of expected outcome against Verdict, so that I can see the whole pattern at a glance.
18. As the maintainer, I want cases where no expected Provision was retrieved listed with their Verdicts but left out of the rates, so that a retrieval failure is not blamed on the Grader or credited to it.
19. As the maintainer, I want the Grader's score and Verdict saved per case, so that I can later judge the thresholds without calling the Grader again.
20. As the maintainer, I want a failed Grader call retried, then reported and excluded, so that a Gemini outage is not counted as a wrong Verdict.
21. As the maintainer, I want a failed Grader call to leave that case's retrieval figures intact, so that one outage does not cost me data I already have.
22. As the maintainer, I want Grader calls throttled like the rest of the evaluation, so that I stay within the free quota.
23. As the maintainer, I want to run only chosen categories, so that I can recheck one area cheaply.
24. As the maintainer, I want one command for recall alone and one option that adds the Grader, so that spending quota is a deliberate choice.
25. As the maintainer, I want a recall-only run to leave the last Grader results in the report, so that a free rerun does not erase results that cost quota.
26. As the maintainer, I want a retrieval run to leave the `/ask` and Contract evaluation sections alone, and those runs to leave the new sections alone, so that no run erases another's results.
27. As the maintainer, I want each new section to state its date, embedding model, categories and case counts, and the Grader section its Gemini models, so that sections from different runs are not mistaken for one run.
28. As a reader of the README, I want the Recall@k and Grader accuracy results with their definitions, so that I can see how well retrieval and the correction step work.
29. As a reader of the README, I want the limits stated (small sets, proxy labels, a single run), so that I don't read more into the figures than they support.
30. As the maintainer, I want the retrieval evaluation to be tested against the app's answer path, so that it cannot silently drift from what the app retrieves and grades.

## Implementation Decisions

**One new seam.** A retrieval evaluation module exposes `run_retrieval_evaluation()`. It takes the golden cases, the Corpus and an optional Grader (anything with the LLM interface's grading method). With no Grader it computes retrieval metrics only. It returns a typed result with per-case outcomes and aggregates, overall and by category. A separate function renders that result as report sections. The existing `run_evaluation()` and its metrics do not change.

**Same code as the app.** The run calls the pipeline's own retrieval step and its own score-to-Verdict function; it does not reimplement ranking or thresholds. This is a deliberate exception to the earlier rule that only the Answerer module uses the corrective loop: these two functions are measured directly, and nothing else of the loop is used. The scope check, query rewriter, Fallback, generation and Citation check are not run. A drift test (below) holds the two paths together. The Decisions, the request log line and the HTTP API do not change.

**The ranked list.** "Retrieved Provisions" means the ordered list the retrieval step returns: Provisions named in the Query, then the top semantic matches with superseded ones behind, then any Superseding provisions pulled in. Ranks are positions in that list.

**Which cases.**
- Retrieval metrics: cases that have expected Provisions and do not expect a refusal (English, Hindi, repealed-code and remedies; 30 today).
- Grader: those cases plus the poor-retrieval ones (35 today).
- Out-of-scope cases are in neither.

**Retrieval metrics.** Each is averaged over cases, so a case with three expected Provisions weighs the same as a case with one.
- recall@k: the share of a case's expected Provisions in the first k retrieved, for k = 5 and 10.
- recall over all retrieved: the same share over the whole list.
- hit@k: whether at least one expected Provision is in the first k.
- MRR: 1 divided by the rank of the first expected Provision in the whole list, or 0 if none is there.

Every listed expected Provision counts as wanted. Where a golden case lists alternatives, recall reads lower than hit@k; the report says so. The golden set's format does not change.

An expected Provision that the Corpus does not hold makes the case an error: reported, and excluded from every metric.

**Grader labels.** Derived from the golden set and the retrieval result, with no new hand labelling:

| Label | Cases | A right Verdict |
|---|---|---|
| answerable | at least one expected Provision retrieved | correct |
| uncovered | poor-retrieval | ambiguous or incorrect (either one triggers the Fallback) |
| retrieval miss | expected Provisions, none retrieved | not scored; listed with its Verdict |

**Grader metrics.**
- Grader accuracy: the share of answerable and uncovered cases with a right Verdict.
- False Fallback rate: answerable cases whose Verdict is not correct, split into ambiguous and incorrect.
- False pass rate: uncovered cases whose Verdict is correct.
- A table of label against Verdict, with counts.

Rates are shown with their counts, and a rate with no cases behind it shows as not available. The score is saved per case and shown to two decimals; the Verdict comes from the unrounded score, as in the app. Calls use the evaluation's existing retry and rate limiting.

**Report.** Two new sections in the evaluation report, "Retrieval evaluation" and "Grader evaluation", each delimited so it can be replaced on its own. A run replaces only the sections it measured. The existing rule that `/ask` and Contract runs preserve each other's results is generalised to all the sections. Each new section states the run date, the embedding model, the categories run, the case counts and any excluded cases with the reason; the Grader section also names the configured Gemini model and its fallback model.

**Command line.** The existing evaluation command gains a retrieval option, which measures recall only and needs just a built Corpus, and a Grader option on top of it, which also needs the Gemini key. The existing category and requests-per-minute options apply. The Grader option without the retrieval option, or either together with the Contract option, is an error.

**Results.** One real run of both against the built Corpus. The figures, definitions and limits go into the README's evaluation section and the interview guide.

## Testing Decisions

A good test builds a small real Corpus, hands the seam golden cases and a stub Grader, and asserts on the returned metrics or the rendered report. It does not assert on private helpers or on the order of internal calls.

All behaviour is tested at `run_retrieval_evaluation()` and its report rendering and writing:

- recall@k, recall over all retrieved, hit@k and MRR on cases built to find all, some and none of their expected Provisions, including one found beyond a cut-off;
- Superseding provisions and Provisions named in the Query appearing where the app would put them;
- case selection, with out-of-scope cases in neither set and poor-retrieval cases only in the Grader's;
- an expected Provision missing from the Corpus;
- each label with each Verdict, including exactly 0.7 and 0.3;
- the rates when a group is empty;
- a Grader that fails after retries, with retrieval figures kept;
- no Grader: no Grader calls and no Grader section;
- section replacement in every direction, so no run erases another's results.

**Drift test.** With one recording LLM, answer a Query through the Answerer and run the retrieval evaluation on the same Query: the Grader must receive the same Provisions in the same order, and both must reach the same Verdict.

**Prior art:** the `/ask` evaluation tests (real Corpus in a temporary directory, the shared fake embedder and fake LLM, a stub Fallback) and the Contract evaluation tests for report section writing. No test calls Gemini or loads the real embedding model.

## Out of Scope

- Changing retrieval, the number of Provisions retrieved, the embedding model or the Grader prompt.
- Re-tuning the Verdict thresholds. It needs tuning cases kept apart from the reported ones; this work only saves the scores.
- The Grader for Contract Clauses, and retrieval of Clauses.
- Faithfulness, the Flagged-clause funnel, judge agreement and the other evaluations discussed.
- New golden cases or hand-written relevance labels, including splitting expected Provisions into required and alternative.
- Repeated runs to measure the Grader's variance.
- Changing the existing retrieval hit-rate or the embedding comparison script.

## Further Notes

- **The "answerable" label is a proxy.** A retrieved expected Provision may not be enough to answer, and for a case with several, one retrieved may be only part. Spot-check every false Fallback and false pass before drawing conclusions.
- **The uncovered group is small** (5 cases): one case moves the false pass rate by 20 points. Some of these topics may be partly covered by the Corpus (`poor-drunk-driving` has drawn an ambiguous Verdict).
- **The figures will not match older ones exactly.** The embedding comparison reported the expected Provision in the top 10 for 23 of 26 cases using its own ranking; this run uses the app's retrieval and more cases.
- **Repealed-code cases that name a section** are found by direct lookup, so their recall says little about the embeddings. Read the category figures with that in mind.
- A Grader call may be served by the fallback Gemini model when the primary fails, so one run can mix models.
