## Retrieval evaluation

Run on 2026-12-31 with the embedding model voyage-4-large. Categories: english, hindi, repealed_code, remedies. Cases measured: 40. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 11.

The app's own retrieval is run on each Query, with no LLM call. A rank is a position in the list it returns: Provisions named in the Query, then the semantic matches with superseded ones behind, then any Superseding provisions pulled in. Recall@k is the share of a case's expected Provisions in the first k, hit@k whether at least one is there, and MRR 1 divided by the rank of the first one (0 if none is retrieved). Each is averaged over cases. Every listed expected Provision counts as wanted, so where a case lists alternatives, recall reads lower than hit@k.

| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|
| Overall | 40 | 86% | 92% | 95% | 90% | 98% | 0.80 |
| english | 15 | 100% | 100% | 100% | 100% | 100% | 0.87 |
| hindi | 5 | 100% | 100% | 100% | 100% | 100% | 0.80 |
| repealed_code | 6 | 92% | 92% | 100% | 100% | 100% | 1.00 |
| remedies | 14 | 64% | 82% | 86% | 71% | 93% | 0.65 |

| Case | Retrieved | Expected Provisions: rank |
|---|---|---|
| en-const-arrest | 11 | Constitution of India 22: 1; Bharatiya Nagarik Suraksha Sanhita 47: 2; Bharatiya Nagarik Suraksha Sanhita 48: 4 |
| en-const-speech | 10 | Constitution of India 19: 1 |
| en-const-education | 10 | Constitution of India 21A: 1 |
| en-bns-murder | 10 | Bharatiya Nyaya Sanhita 103: 1 |
| en-bns-theft | 11 | Bharatiya Nyaya Sanhita 303: 2 |
| en-bnss-fir | 13 | Bharatiya Nagarik Suraksha Sanhita 173: 1 |
| en-bsa-electronic | 11 | Bharatiya Sakshya Adhiniyam 63: 1 |
| en-cpa-complaint | 10 | Consumer Protection Act 35: 2 |
| en-mta-deposit | 10 | Model Tenancy Act 11: 2 |
| en-tpa-lease | 10 | Transfer of Property Act 106: 2 |
| en-wages-payment | 10 | Code on Wages 17: 1 |
| en-wages-overtime | 10 | Code on Wages 14: 2; Occupational Safety, Health and Working Conditions Code 27: 1 |
| en-osh-hours | 10 | Occupational Safety, Health and Working Conditions Code 25: 1 |
| en-ss-gratuity | 10 | Code on Social Security 53: 1 |
| en-ir-strike | 10 | Industrial Relations Code 62: 1 |
| hi-const-arrest | 10 | Constitution of India 22: 1; Bharatiya Nagarik Suraksha Sanhita 47: 2; Bharatiya Nagarik Suraksha Sanhita 48: 4 |
| hi-mta-deposit | 10 | Model Tenancy Act 11: 1 |
| hi-cpa-complaint | 10 | Consumer Protection Act 35: 2 |
| hi-wages | 10 | Code on Wages 17: 2 |
| hi-bns-murder | 10 | Bharatiya Nyaya Sanhita 103: 1 |
| rep-ipc-302 | 16 | Indian Penal Code 302: 1; Bharatiya Nyaya Sanhita 103: 12 |
| rep-ipc-420 | 11 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 |
| rep-ipc-498a | 13 | Indian Penal Code 498A: 1; Bharatiya Nyaya Sanhita 85: 2 |
| rep-crpc-154 | 14 | Code of Criminal Procedure 154: 1; Bharatiya Nagarik Suraksha Sanhita 173: 2 |
| rep-crpc-41 | 10 | Code of Criminal Procedure 41: 1; Bharatiya Nagarik Suraksha Sanhita 35: 2 |
| rep-iea-65b | 12 | Indian Evidence Act 65B: 1; Bharatiya Sakshya Adhiniyam 63: 3 |
| rem-wages | 10 | Code on Wages 17: 1; Code on Wages 45: not retrieved |
| rem-wages-hi | 10 | Code on Wages 17: not retrieved; Code on Wages 45: 6 |
| rem-deposit | 10 | Model Tenancy Act 11: 2 |
| rem-defective | 10 | Consumer Protection Act 35: 8 |
| rem-fir | 12 | Bharatiya Nagarik Suraksha Sanhita 173: 1 |
| rem-gratuity | 10 | Code on Social Security 53: 4; Code on Social Security 56: 1 |
| rem-retrenched | 10 | Industrial Relations Code 70: 1 |
| rem-injury | 10 | Code on Social Security 74: 6 |
| rem-misleading-ad | 10 | Consumer Protection Act 17: 1 |
| rem-detained | 12 | Constitution of India 22: 5; Bharatiya Nagarik Suraksha Sanhita 58: 12 |
| rem-rights | 10 | Constitution of India 32: 1; Constitution of India 226: 2 |
| rem-consumer-appeal | 10 | Consumer Protection Act 41: not retrieved |
| rem-electricity-hi | 11 | Model Tenancy Act 20: 1 |
| rem-maternity-hi | 10 | Code on Social Security 72: 1 |

<!-- end retrieval evaluation -->

## Grader evaluation

Run on 2026-12-31 with the embedding model voyage-4-large and the Gemini model gemini-3.5-flash-lite, with no fallback model. Categories: english, hindi, repealed_code, remedies, poor_retrieval. Cases graded: 45 (39 answerable, 5 uncovered, 1 retrieval miss). Excluded: 0. Selected but not graded (they are out of scope, expect a refusal, or have no expected Provisions): 6.

The Grader scores the Provisions the app retrieves for each Query, and the app's thresholds turn the score into a Verdict: correct at 0.7 or more, incorrect at 0.3 or less, otherwise ambiguous. The scope check, query rewriter, Fallback, generation and Citation check do not run. A case is answerable when at least one expected Provision was retrieved (the right Verdict is correct), uncovered when it is a poor-retrieval case (the right Verdict is ambiguous or incorrect, either of which triggers the Fallback), and a retrieval miss when no expected Provision was retrieved (listed, but in no rate). Grader accuracy is the share of answerable and uncovered cases with a right Verdict, the false Fallback rate the share of answerable cases whose Verdict is not correct, and the false pass rate the share of uncovered cases whose Verdict is correct. Answerable is a proxy: a retrieved expected Provision may not be enough to answer.

| Metric | Result |
|---|---|
| Grader accuracy | 93% (41 of 44) |
| False Fallback rate | 8% (3 of 39) |
| False Fallback rate: ambiguous | 8% (3 of 39) |
| False Fallback rate: incorrect | 0% (0 of 39) |
| False pass rate | 0% (0 of 5) |

| Label | Correct | Ambiguous | Incorrect |
|---|---|---|---|
| answerable | 36 | 3 | 0 |
| uncovered | 0 | 1 | 4 |
| retrieval miss | 0 | 0 | 1 |

Scores are shown to two decimals; each Verdict comes from the unrounded score.

| Case | Label | Score | Verdict |
|---|---|---|---|
| en-const-arrest | answerable | 1.00 | correct |
| en-const-speech | answerable | 1.00 | correct |
| en-const-education | answerable | 1.00 | correct |
| en-bns-murder | answerable | 1.00 | correct |
| en-bns-theft | answerable | 1.00 | correct |
| en-bnss-fir | answerable | 1.00 | correct |
| en-bsa-electronic | answerable | 1.00 | correct |
| en-cpa-complaint | answerable | 1.00 | correct |
| en-mta-deposit | answerable | 1.00 | correct |
| en-tpa-lease | answerable | 1.00 | correct |
| en-wages-payment | answerable | 1.00 | correct |
| en-wages-overtime | answerable | 1.00 | correct |
| en-osh-hours | answerable | 1.00 | correct |
| en-ss-gratuity | answerable | 1.00 | correct |
| en-ir-strike | answerable | 1.00 | correct |
| hi-const-arrest | answerable | 1.00 | correct |
| hi-mta-deposit | answerable | 1.00 | correct |
| hi-cpa-complaint | answerable | 1.00 | correct |
| hi-wages | answerable | 1.00 | correct |
| hi-bns-murder | answerable | 1.00 | correct |
| rep-ipc-302 | answerable | 1.00 | correct |
| rep-ipc-420 | answerable | 1.00 | correct |
| rep-ipc-498a | answerable | 1.00 | correct |
| rep-crpc-154 | answerable | 1.00 | correct |
| rep-crpc-41 | answerable | 1.00 | correct |
| rep-iea-65b | answerable | 1.00 | correct |
| rem-wages | answerable | 0.50 | ambiguous |
| rem-wages-hi | answerable | 1.00 | correct |
| rem-deposit | answerable | 0.50 | ambiguous |
| rem-defective | answerable | 1.00 | correct |
| rem-fir | answerable | 1.00 | correct |
| rem-gratuity | answerable | 1.00 | correct |
| rem-retrenched | answerable | 1.00 | correct |
| rem-injury | answerable | 0.50 | ambiguous |
| rem-misleading-ad | answerable | 1.00 | correct |
| rem-detained | answerable | 1.00 | correct |
| rem-rights | answerable | 1.00 | correct |
| rem-consumer-appeal | retrieval miss | 0.00 | incorrect |
| rem-electricity-hi | answerable | 1.00 | correct |
| rem-maternity-hi | answerable | 1.00 | correct |
| poor-rti | uncovered | 0.00 | incorrect |
| poor-drunk-driving | uncovered | 0.00 | incorrect |
| poor-divorce | uncovered | 0.00 | incorrect |
| poor-dv | uncovered | 0.00 | incorrect |
| poor-gst | uncovered | 0.50 | ambiguous |

<!-- end grader evaluation -->
