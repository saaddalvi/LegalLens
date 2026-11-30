# 02: Grader accuracy

**What to build:** The maintainer adds a Grader option to the retrieval run and gets a "Grader evaluation" section in the report: how often the Verdict on the retrieved Provisions was right, how often good retrieval was sent to the Fallback, and how often an uncovered topic was passed as correct. It costs one Gemini call per graded case, about 35 today. The measured figures are published in the README and the interview guide. See the [spec](../spec.md) for the labels and metric definitions.

**Blocked by:** 01: Recall@k from one free command.

**Status:** ready-for-agent

The run

- [ ] `run_retrieval_evaluation()` accepts an optional Grader and grades the same retrieved Provisions it measures, using the app's own score-to-Verdict function
- [ ] Graded cases are those measured for retrieval plus the poor-retrieval ones; out-of-scope cases are never graded
- [ ] Cases are labelled answerable (at least one expected Provision retrieved; right Verdict is correct), uncovered (poor-retrieval; right Verdict is ambiguous or incorrect) or retrieval miss (expected Provisions, none retrieved; listed with its Verdict, not scored)
- [ ] The scope check, query rewriter, Fallback, generation and Citation check are not run
- [ ] Calls use the evaluation's existing retries and rate limiting; a case whose call still fails is reported and left out of the Grader metrics, and its retrieval figures are kept
- [ ] The Grader option adds to the retrieval option and needs the Gemini key; given without the retrieval option it is an error

The section

- [ ] It reports Grader accuracy, the false Fallback rate split into ambiguous and incorrect, the false pass rate, and a table of label against Verdict
- [ ] Rates show their counts, and a rate with no cases behind it shows as not available
- [ ] Each case shows its label, score to two decimals and Verdict
- [ ] It states the run date, embedding model, Gemini model and fallback model, categories, case counts and excluded cases with their reasons
- [ ] A retrieval run without the Grader makes no Grader calls and leaves the earlier Grader section in place

Tests

- [ ] Tests at `run_retrieval_evaluation()` and its report cover each label with each Verdict, scores of exactly 0.7 and 0.3, empty groups, a Grader that fails after retries, and a run with no Grader
- [ ] A drift test uses one recording LLM to answer a Query through the Answerer and to run the retrieval evaluation on it: the Grader receives the same Provisions in the same order, and both reach the same Verdict
- [ ] No test calls Gemini; the backend suite passes

Results

- [ ] One real run against the built Corpus, with its sections in the report
- [ ] Every false Fallback and false pass is spot-checked, and any doubtful label is noted
- [ ] The README evaluation section and the interview guide give the figures, their definitions and their limits (answerable is a proxy label; 5 uncovered cases, so one moves the false pass rate by 20 points; a single run that may mix models; thresholds untuned)
