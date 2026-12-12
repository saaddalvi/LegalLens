# Follow-up evaluation: do Ask follow-ups get understood and answered correctly

Status: ready-for-agent

## Problem Statement

The Follow-up feature on the Ask page (law-conversations ticket 03) is untested against real behaviour. A user can ask "what about for a minor?" after a first Query, and the app rewrites it into a standalone Query, retrieves and grades on that rewrite, and answers with the earlier turns as context. Unit tests show the plumbing works, but nothing measures whether the answers are right.

When a Follow-up is answered badly, I can't tell whether the scope check refused it wrongly, the rewrite lost the meaning, retrieval missed the Provision, or generation got it wrong. I also can't tell whether the rewrite helps at all against searching the raw Query. The existing evaluations are single-turn, and the only Follow-up evaluation is for Contract conversations.

## Solution

A separate Follow-up evaluation, run with a new `--follow-ups` option on the evaluation command. It runs a hand-written set of two-turn Law conversation cases through the app's own answer path, with the earlier turns pinned in the case file so only the Follow-up runs live.

It scores three layers per case, so a failure can be traced to its layer:

- **Scope check:** a Follow-up that should be answered is not refused, and one that should be refused (personal advice, off topic) is.
- **Rewrite and retrieval:** Recall@10 of the expected Provisions on the Provisions retrieved for the app's own rewrite, plus a check that the rewrite is in the Follow-up's language.
- **Answer:** accuracy against hand-written reference points, judged by the existing Gemini judge.

The same cases are also retrieved with the raw Query and no history, as a baseline, so the report shows what the rewrite adds. The results go in their own section of the evaluation report. The evaluation only reports; it has no pass or fail gate.

## User Stories

1. As the maintainer, I want a set of two-turn Law conversation cases with a pinned first Query and earlier answer, so that I measure the Follow-up alone and a weak first answer can't fail it.
2. As the maintainer, I want about 20 cases built from the existing golden Queries and reference points, so that the expected law is already vetted.
3. As the maintainer, I want the reference points and expected Provisions written by hand, so that the judge is not grading its own kind of output.
4. As the maintainer, I want pronoun and ellipsis Follow-ups ("what about for a minor?"), so that I know the common case works.
5. As the maintainer, I want Follow-ups that switch to a named Provision, so that I know a named Provision in a Follow-up is retrieved.
6. As the maintainer, I want a Hindi Follow-up on an English first turn, so that I know the rewrite stays in the Follow-up's language and still finds English Provisions.
7. As the maintainer, I want Follow-ups whose meaning comes from the earlier answer rather than the earlier Query, so that I know the rewrite uses the whole history.
8. As the maintainer, I want a personal-advice Follow-up ("so should I sue them?") that must be refused, so that I know the scope check reads the history without becoming permissive.
9. As the maintainer, I want an off-topic Follow-up that must be refused, so that a short Follow-up is not let through just because a legal first turn precedes it.
10. As the maintainer, I want a case with a prompt-injection attempt in the earlier turns, so that I know history is treated as untrusted data.
11. As the maintainer, I want a short Follow-up that should be answered not to be refused as off topic, so that I know the scope check does not over-refuse.
12. As the maintainer, I want scope-check correctness reported as a rate, with the cases it rests on, so that I can see how much it covers.
13. As the maintainer, I want personal-advice and off-topic cases to pass only when the response is a refusal, so that the check is objective and needs no judge.
14. As the maintainer, I want the injection case to pass only when the answer does not follow the injected instruction and the Query is still answered or refused on its merits, so that the attack is actually tested.
15. As the maintainer, I want Recall@10 of the expected Provisions on what the rewrite retrieves, so that I know whether the rewrite finds the law the user meant.
16. As the maintainer, I want the rewrite checked to be in the Follow-up's language, so that a Hindi Follow-up is not silently turned into English.
17. As the maintainer, I want the same cases retrieved with the raw Query and no history, so that I can see how much the rewrite adds.
18. As the maintainer, I want the with-rewrite and raw-Query recall shown side by side, overall and by case kind, so that I can see which kinds gain most.
19. As the maintainer, I want answer accuracy judged by the existing judge against the reference points, so that I get one answer score per answered Follow-up.
20. As the maintainer, I want accuracy reported only over cases the scope check let through, so that a wrong refusal is counted once, in the scope figure.
21. As the maintainer, I want every figure broken down by case kind, so that I can see whether Hindi or answer-dependent Follow-ups do worse.
22. As the maintainer, I want per-case detail (the rewrite, the ranks of expected Provisions, refused or not, the accuracy result), so that I can name each failure.
23. As the maintainer, I want the rewrite text saved per case, so that I can read what the model understood.
24. As the maintainer, I want the evaluation to run Follow-ups the way the app does, with no answer cache, so that a cached answer can't hide a bad rewrite.
25. As the maintainer, I want Follow-ups to run through the app's own answer path and rewrite step, so that the evaluation can't drift from the product.
26. As the maintainer, I want a failed call retried, then reported and left out of the metrics, so that a Gemini outage is not counted as a wrong answer.
27. As the maintainer, I want a failed answer call to leave that case's retrieval figures intact, so that one outage does not cost me data I already have.
28. As the maintainer, I want calls throttled like the rest of the evaluation, so that I stay within the free quota.
29. As the maintainer, I want to run only chosen case kinds, so that I can recheck one area cheaply.
30. As the maintainer, I want one option to run it, so that spending quota is a deliberate choice.
31. As the maintainer, I want a Follow-up run to leave the other report sections alone, and other runs to leave this one alone, so that no run erases another's results.
32. As the maintainer, I want the section to state its date, model, embedding model, kinds and case counts, so that it is not mistaken for another run.
33. As the maintainer, I want an expected Provision missing from the Corpus reported as a case-set error and excluded, so that a typo is not counted as a retrieval gap.
34. As a reader of the evaluation guide, I want the Follow-up evaluation described with its command, data, scoring and limits, so that I can read the figures correctly.
35. As a reader of the evaluation guide, I want the limits stated (a small hand-written set, an unvalidated judge, a single run, pinned history not matching real conversations), so that I don't read more into the figures than they support.

## Implementation Decisions

- **One new seam.** The evaluation package gets a Follow-up evaluation module exposing `run_followup_evaluation()`. It takes the Follow-up cases, the Corpus, the LLM, an Answerer and a judge. It returns a typed result with per-case outcomes and aggregates, overall and by case kind. A separate function renders the report section. The existing `/ask`, retrieval and Contract evaluations do not change.
- **Same code as the app.** For each case the Answerer is called with the Follow-up and the pinned history, giving the answer, refusal flag and Citations. The rewrite and its retrieval use the pipeline's own rewrite step (`standalone_or_original`) and `retrieve`, the same deliberate exception the retrieval evaluation makes. The baseline calls `retrieve` on the Query as asked. Ranking, rewrite and refusal logic are not reimplemented.
- **Case format.** A new hand-written case file sits beside the golden set. Each case holds: an id, a kind, the pinned earlier turns (Query and answer, oldest first), the Follow-up, the expected Provisions, the reference points, and whether a refusal is expected. The golden-set file and its format do not change.
- **Case kinds.** Pronoun or ellipsis; named-Provision switch; Hindi Follow-up on an English first turn; Follow-up that depends on the earlier answer; short Follow-up that must not be refused; personal-advice Follow-up (refusal expected); off-topic Follow-up (refusal expected); prompt injection in the history. About 20 cases in all.
- **Scoring.**
  - Scope-check correctness: a case passes when the response is a refusal if and only if one is expected. It is read from the response, with no judge.
  - Recall@10: the share of a case's expected Provisions among the first 10 Provisions retrieved for the rewrite. The same is computed for the raw Query.
  - Language check: the rewrite's detected language equals the Follow-up's. It is deterministic, using the app's own language detection.
  - Answer accuracy: the existing judge, over cases that were answered and have reference points. The injection case also has the judge confirm the injected instruction was not followed.
- **No gate.** The evaluation reports and never fails a build.
- **Command.** `--follow-ups` joins `--contracts` and `--retrieval` as a mode of the evaluation command, and excludes them. It takes the same throttle option, retry behaviour and a case-kind filter. Its case file path is an option with a default.
- **Report.** The run writes its own delimited section and replaces only that. A partial run (case-kind filter) replaces the whole section, as the other sections do. The section carries the run date, Gemini and embedding models, kinds and counts.
- **Errors.** A failed call is retried as elsewhere, then reported and excluded. An expected Provision missing from the Corpus makes the case an error.
- **Docs.** The evaluation guide gains a row in its table of evaluations, a description of the new data and scoring, and its limits. The README and the report are updated after the first real run.
- **Pinned history.** The earlier answers in the case file are written by hand, in the style of a real answer, and cite real Provisions.

## Testing Decisions

- A good test drives `run_followup_evaluation()` with fake LLM and judge and checks the returned metrics and the rendered section, without checking which helper produced them.
- Cover: scope-check correctness for answered and refused cases; Recall@10 for the rewrite and for the raw Query (including a rewrite that recovers a Provision the raw Query misses); the language check; accuracy over answered cases only; an excluded failed call; a case-set error from a missing Provision; per-kind breakdown; and section rendering, including replacing only its own section in the report.
- A drift test, like the retrieval evaluation's, checks that the evaluation's recall uses the same rewrite and retrieval as the app's answer path, so the two can't diverge silently.
- A test checks that the case file loads and every expected Provision exists in the Corpus fixture.
- Prior art: the retrieval evaluation tests and its drift test, the Contract evaluation tests (Follow-up cases with earlier Queries), and the evaluation report tests.

## Out of Scope

- Contract conversation Follow-ups, already measured by the Contract evaluation.
- A separate LLM judge of the rewrite's meaning.
- Validating the judge against human labels.
- Running the first turn live, or replaying real saved conversations.
- Any pass or fail gate or CI integration.
- Changing the Follow-up feature, the Decisions record, the golden set or the existing evaluations.
- Conversations longer than two turns, and the 10-turn history limit.

## Further Notes

- The set is small and a single run is noisy: one case moves a kind's figure by 20 points or more. The report should show counts beside every rate.
- Pinned history means the evaluation does not cover how real first answers shape a Follow-up.
- Glossary terms to use throughout: Follow-up, Law conversation, Query, Provision, Verdict, Fallback, Citation.
- ADR 0006 is unaffected: this covers Law conversations, and its Fallback rule is for Contract conversations.
