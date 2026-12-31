## Retrieval evaluation

Run on 2026-12-30 with the embedding model voyage-4-large. Categories: english, hindi, repealed_code, remedies. Cases measured: 40. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 11.

The app's own retrieval is run on each Query, with no LLM call. A rank is a position in the list made from the embedding's own closest Provisions, before any picks: Provisions named in the Query, then the 10 closest semantic matches with superseded ones behind, then any Superseding provisions pulled in. Recall@k is the share of a case's expected Provisions in the first k, hit@k whether at least one is there, and MRR 1 divided by the rank of the first one (0 if none is retrieved). Each is averaged over cases. Every listed expected Provision counts as wanted, so where a case lists alternatives, recall reads lower than hit@k. Recall (25 candidates) is the share among what the Grader reads: the Provisions named in the Query, their Superseding ones and the 25 closest semantic matches. Recall (all retrieved) can be above it, when a candidate's Superseding Provision is pulled in after the search.

| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) | Recall (25 candidates) | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|---|
| Overall | 40 | 86% | 92% | 95% | 100% | 90% | 98% | 0.81 |
| english | 15 | 100% | 100% | 100% | 100% | 100% | 100% | 0.87 |
| hindi | 5 | 100% | 100% | 100% | 100% | 100% | 100% | 0.80 |
| repealed_code | 6 | 92% | 92% | 100% | 100% | 100% | 100% | 1.00 |
| remedies | 14 | 64% | 82% | 86% | 100% | 71% | 93% | 0.66 |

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
| rem-detained | 12 | Constitution of India 22: 4; Bharatiya Nagarik Suraksha Sanhita 58: 12 |
| rem-rights | 10 | Constitution of India 32: 1; Constitution of India 226: 2 |
| rem-consumer-appeal | 10 | Consumer Protection Act 41: not retrieved |
| rem-electricity-hi | 11 | Model Tenancy Act 20: 1 |
| rem-maternity-hi | 10 | Code on Social Security 72: 1 |

<!-- end retrieval evaluation -->
