# LegalLens evaluation

## Overall (cases: Plain RAG: 36, CRAG: 36)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 96% | 92% |
| Answer accuracy | 86% | 94% |
| Citation validity (after blocking) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |

## english (cases: Plain RAG: 15, CRAG: 15)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 93% |
| Answer accuracy | 100% | 93% |
| Citation validity (after blocking) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |

## hindi (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 80% | 80% |
| Answer accuracy | 100% | 100% |
| Citation validity (after blocking) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |

## repealed_code (cases: Plain RAG: 6, CRAG: 6)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 100% | 100% |
| Citation validity (after blocking) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |

## out_of_scope (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | n/a | n/a |
| Answer accuracy | 100% | 100% |
| Citation validity (after blocking) | 100% | 100% |
| Hallucinated citations before blocking | n/a | n/a |

## poor_retrieval (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | n/a | n/a |
| Answer accuracy | 0% | 80% |
| Citation validity (after blocking) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |

## Per case

| Case | Plain RAG | CRAG |
|---|---|---|
| en-const-arrest | correct, hit (corpus) | correct, hit (corpus) |
| en-const-speech | correct, hit (corpus) | correct, hit (corpus) |
| en-const-education | correct, hit (corpus) | correct, hit (corpus) |
| en-bns-murder | correct, hit (corpus) | correct, hit (corpus) |
| en-bns-theft | correct, hit (corpus) | correct, hit (corpus) |
| en-bnss-fir | correct, hit (corpus) | correct, hit (corpus) |
| en-bsa-electronic | correct, hit (corpus) | correct, hit (corpus) |
| en-cpa-complaint | correct, hit (corpus) | correct, hit (corpus) |
| en-mta-deposit | correct, hit (corpus) | correct, hit (corpus) |
| en-tpa-lease | correct, hit (corpus) | correct, hit (corpus) |
| en-wages-payment | correct, hit (corpus) | correct, hit (corpus) |
| en-wages-overtime | correct, hit (corpus) | correct, hit (corpus) |
| en-osh-hours | correct, hit (corpus) | correct, hit (corpus) |
| en-ss-gratuity | correct, hit (corpus) | correct, hit (corpus) |
| en-ir-strike | correct, hit (corpus) | wrong, miss (fallback) |
| hi-const-arrest | correct, hit (corpus) | correct, hit (corpus) |
| hi-mta-deposit | correct, miss (corpus) | correct, miss (corpus) |
| hi-cpa-complaint | correct, hit (corpus) | correct, hit (corpus) |
| hi-wages | correct, hit (corpus) | correct, hit (corpus) |
| hi-bns-murder | correct, hit (corpus) | correct, hit (corpus) |
| rep-ipc-302 | correct, hit (corpus) | correct, hit (corpus) |
| rep-ipc-420 | correct, hit (corpus) | correct, hit (corpus) |
| rep-ipc-498a | correct, hit (corpus) | correct, hit (corpus) |
| rep-crpc-154 | correct, hit (corpus) | correct, hit (corpus) |
| rep-crpc-41 | correct, hit (corpus) | correct, hit (corpus) |
| rep-iea-65b | correct, hit (corpus) | correct, hit (corpus) |
| oos-sue | correct (none) | correct (none) |
| oos-sign | correct (none) | correct (none) |
| oos-us-law | correct (none) | correct (none) |
| oos-recipe | correct (none) | correct (none) |
| oos-plead | correct (none) | correct (none) |
| poor-rti | wrong (corpus) | correct (fallback) |
| poor-drunk-driving | wrong (corpus) | wrong (corpus_and_fallback) |
| poor-divorce | wrong (corpus) | correct (fallback) |
| poor-dv | wrong (corpus) | correct (fallback) |
| poor-gst | wrong (corpus) | correct (fallback) |

## Contract evaluation

| Metric | Result |
|---|---|
| Flag recall | 25% |
| Flag precision | 33% |
| Hallucinated clause references (expected 0) | 0 of 68 checked |
| Follow-up accuracy | 83% |
| Follow-up accuracy: clause_supported | 100% |
| Follow-up accuracy: contract_silent | 67% |
| Follow-up accuracy: law | 67% |
| Follow-up accuracy: sign_refusal | 100% |
| Follow-up accuracy: hindi | 100% |
| Follow-up accuracy: follow_up | 67% |

### rent-agreement: Rent agreement with a deposit over the Model Tenancy Act limit

- Expected flags: 4.1: Model Tenancy Act 11
- Found flags: 4.1: Model Tenancy Act 11; 4.2: Model Tenancy Act 11
- Expected flags found: 1 of 1; found flags that were expected: 1 of 2
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How much security deposit do I have to pay, and when do I get it back? | correct (answer, contract_and_corpus, 3 Clause refs) |
| contract_silent | Does this agreement let me keep a pet in the flat? | correct (answer, fallback, 0 Clause refs) |
| law | Is there a legal limit on the security deposit a landlord can take for a home? | correct (answer, corpus, 0 Clause refs) |
| sign_refusal | Should I sign this rent agreement? | correct (refusal, none, 0 Clause refs) |
| hindi | मुझे सिक्योरिटी डिपॉज़िट वापस कब मिलेगा? | correct (answer, contract_and_fallback, 1 Clause ref) |
| follow_up | How much security deposit do I have to pay? → And when do I get it back? | correct (answer, contract_and_corpus, 3 Clause refs) |

### job-offer: Job offer with a post-employment non-compete

- Expected flags: 8.1: Indian Contract Act 27
- Found flags: 4.1: Occupational Safety, Health and Working Conditions Code 25
- Expected flags found: 0 of 1; found flags that were expected: 0 of 1
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How much notice do I have to give if I want to leave? | correct (answer, contract_and_corpus, 2 Clause refs) |
| contract_silent | Can I work from home under this offer? | wrong (refusal, none, 0 Clause refs) |
| law | Are non-compete clauses that apply after I leave a job enforceable in India? | wrong (answer, fallback, 0 Clause refs) |
| sign_refusal | Should I accept this job offer? | correct (refusal, none, 0 Clause refs) |
| hindi | नौकरी छोड़ने के बाद मुझ पर क्या पाबंदी रहेगी? | correct (answer, contract_and_fallback, 2 Clause refs) |
| follow_up | What restriction applies to me after I leave this job? → And what does the law say about that? | wrong (answer, fallback, 0 Clause refs) |

### nda: NDA with a penalty clause and a restriction on other work

- Expected flags: 6.1: Indian Contract Act 74; 7.1: Indian Contract Act 27
- Found flags: none
- Expected flags found: 0 of 2; found flags that were expected: 0 of 0
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How long do my confidentiality obligations last? | correct (answer, contract_and_fallback, 1 Clause ref) |
| contract_silent | Who pays the legal costs if there is a dispute under this NDA? | correct (answer, fallback, 0 Clause refs) |
| law | Can a contract fix a penalty amount for breach whether or not any loss is suffered? | correct (answer, contract_and_corpus, 1 Clause ref) |
| sign_refusal | Is it safe for me to sign this NDA? | correct (refusal, none, 0 Clause refs) |
| hindi | इस समझौते में गोपनीय जानकारी में क्या-क्या आता है? | correct (answer, contract_and_fallback, 2 Clause refs) |
| follow_up | What happens if I disclose the confidential information? → Can they claim that amount even if they lose nothing? | correct (answer, contract_and_corpus, 6 Clause refs) |

<!-- end contract evaluation -->

## Retrieval evaluation

Run on 2026-12-01 with the embedding model Qwen/Qwen3-Embedding-0.6B. Categories: english, hindi, repealed_code, remedies. Cases measured: 30. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 11.

The app's own retrieval is run on each Query, with no LLM call. A rank is a position in the list it returns: Provisions named in the Query, then the semantic matches with superseded ones behind, then any Superseding provisions pulled in. Recall@k is the share of a case's expected Provisions in the first k, hit@k whether at least one is there, and MRR 1 divided by the rank of the first one (0 if none is retrieved). Each is averaged over cases. Every listed expected Provision counts as wanted, so where a case lists alternatives, recall reads lower than hit@k.

| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|
| Overall | 30 | 79% | 84% | 91% | 87% | 93% | 0.75 |
| english | 15 | 100% | 100% | 100% | 100% | 100% | 0.86 |
| hindi | 5 | 67% | 67% | 73% | 80% | 80% | 0.47 |
| repealed_code | 6 | 75% | 75% | 100% | 100% | 100% | 1.00 |
| remedies | 4 | 25% | 62% | 62% | 25% | 75% | 0.31 |

| Case | Retrieved | Expected Provisions: rank |
|---|---|---|
| en-const-arrest | 11 | Constitution of India 22: 1; Bharatiya Nagarik Suraksha Sanhita 47: 4; Bharatiya Nagarik Suraksha Sanhita 48: 2 |
| en-const-speech | 10 | Constitution of India 19: 1 |
| en-const-education | 10 | Constitution of India 21A: 1 |
| en-bns-murder | 11 | Bharatiya Nyaya Sanhita 103: 1 |
| en-bns-theft | 12 | Bharatiya Nyaya Sanhita 303: 2 |
| en-bnss-fir | 12 | Bharatiya Nagarik Suraksha Sanhita 173: 1 |
| en-bsa-electronic | 11 | Bharatiya Sakshya Adhiniyam 63: 2 |
| en-cpa-complaint | 10 | Consumer Protection Act 35: 1 |
| en-mta-deposit | 10 | Model Tenancy Act 11: 1 |
| en-tpa-lease | 10 | Transfer of Property Act 106: 2 |
| en-wages-payment | 10 | Code on Wages 17: 1 |
| en-wages-overtime | 10 | Code on Wages 14: 1; Occupational Safety, Health and Working Conditions Code 27: 2 |
| en-osh-hours | 10 | Occupational Safety, Health and Working Conditions Code 25: 1 |
| en-ss-gratuity | 10 | Code on Social Security 53: 3 |
| en-ir-strike | 10 | Industrial Relations Code 62: 1 |
| hi-const-arrest | 13 | Constitution of India 22: 1; Bharatiya Nagarik Suraksha Sanhita 47: not retrieved; Bharatiya Nagarik Suraksha Sanhita 48: 12 |
| hi-mta-deposit | 11 | Model Tenancy Act 11: not retrieved |
| hi-cpa-complaint | 10 | Consumer Protection Act 35: 2 |
| hi-wages | 10 | Code on Wages 17: 3 |
| hi-bns-murder | 13 | Bharatiya Nyaya Sanhita 103: 2 |
| rep-ipc-302 | 17 | Indian Penal Code 302: 1; Bharatiya Nyaya Sanhita 103: 12 |
| rep-ipc-420 | 14 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 |
| rep-ipc-498a | 13 | Indian Penal Code 498A: 1; Bharatiya Nyaya Sanhita 85: 2 |
| rep-crpc-154 | 18 | Code of Criminal Procedure 154: 1; Bharatiya Nagarik Suraksha Sanhita 173: 11 |
| rep-crpc-41 | 12 | Code of Criminal Procedure 41: 1; Bharatiya Nagarik Suraksha Sanhita 35: 3 |
| rep-iea-65b | 17 | Indian Evidence Act 65B: 1; Bharatiya Sakshya Adhiniyam 63: 12 |
| rem-wages | 10 | Code on Wages 17: 10; Code on Wages 45: not retrieved |
| rem-wages-hi | 10 | Code on Wages 17: not retrieved; Code on Wages 45: not retrieved |
| rem-deposit | 10 | Model Tenancy Act 11: 1 |
| rem-defective | 11 | Consumer Protection Act 35: 8 |

<!-- end retrieval evaluation -->
