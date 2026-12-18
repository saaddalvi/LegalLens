# LegalLens evaluation

## Overall (cases: Plain RAG: 40, CRAG: 41)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 97% |
| Answer accuracy | 70% | 68% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their citation | 92% | 96% |
| Answers with an unsupported claim | 19% | 3% |

## english (cases: Plain RAG: 14, CRAG: 15)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 93% |
| Answer accuracy | 79% | 60% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their citation | 96% | 92% |
| Answers with an unsupported claim | 17% | 7% |

## hindi (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 60% | 80% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their citation | 94% | 100% |
| Answers with an unsupported claim | 0% | 0% |

## repealed_code (cases: Plain RAG: 6, CRAG: 6)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 100% | 67% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their citation | 84% | 97% |
| Answers with an unsupported claim | 50% | 0% |

## remedies (cases: Plain RAG: 4, CRAG: 4)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 50% | 50% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their citation | 100% | 100% |
| Answers with an unsupported claim | 0% | 0% |

## out_of_scope (cases: Plain RAG: 6, CRAG: 6)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | n/a | n/a |
| Answer accuracy | 100% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | n/a | n/a |
| Claims fully supported by their citation | n/a | n/a |
| Answers with an unsupported claim | n/a | n/a |

## poor_retrieval (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | n/a | n/a |
| Answer accuracy | 0% | 60% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their citation | 50% | 100% |
| Answers with an unsupported claim | 100% | 0% |

## Per case

| Case | Plain RAG | CRAG |
|---|---|---|
| en-const-arrest | correct, hit (corpus) | correct, hit (corpus) |
| en-const-speech | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-const-education | correct, hit (corpus) | correct, hit (corpus) |
| en-bns-murder | wrong, hit, 1 unsupported (corpus) | wrong, hit (corpus) |
| en-bns-theft | correct, hit (corpus) | wrong, hit (corpus) |
| en-bnss-fir | correct, hit (corpus) | correct, hit (corpus) |
| en-bsa-electronic | wrong, hit (corpus) | wrong, hit (corpus) |
| en-cpa-complaint | correct, hit (corpus) | correct, miss (corpus) |
| en-mta-deposit | correct, hit (corpus) | wrong, hit (corpus) |
| en-tpa-lease | correct, hit (corpus) | wrong, hit, 1 unsupported (corpus) |
| en-wages-payment | correct, hit (corpus) | correct, hit (corpus) |
| en-wages-overtime | wrong, hit (corpus) | wrong, hit (corpus) |
| en-osh-hours | error (GoogleAPIError) | correct, hit (corpus) |
| en-ss-gratuity | correct, hit (corpus) | correct, hit (corpus) |
| en-ir-strike | correct, hit (corpus) | correct, hit (corpus) |
| hi-const-arrest | correct, hit (corpus) | correct, hit (corpus) |
| hi-mta-deposit | wrong, hit (corpus) | correct, hit (corpus) |
| hi-cpa-complaint | wrong, hit (corpus) | wrong, hit (corpus) |
| hi-wages | correct, hit (corpus) | correct, hit (corpus) |
| hi-bns-murder | correct, hit (corpus) | correct, hit (corpus) |
| rep-ipc-302 | correct, hit, 1 unsupported (corpus) | wrong, hit (corpus) |
| rep-ipc-420 | correct, hit (corpus) | correct, hit (corpus) |
| rep-ipc-498a | correct, hit (corpus) | wrong, hit (corpus) |
| rep-crpc-154 | correct, hit (corpus) | correct, hit (corpus) |
| rep-crpc-41 | correct, hit (corpus) | correct, hit (corpus) |
| rep-iea-65b | correct, hit, 2 unsupported (corpus) | correct, hit (corpus) |
| rem-wages | wrong, hit (corpus) | wrong, hit (corpus_and_fallback) |
| rem-wages-hi | wrong, hit (corpus) | wrong, hit (corpus) |
| rem-deposit | correct, hit (corpus) | correct, hit (corpus_and_fallback) |
| rem-defective | correct, hit (corpus) | correct, hit (corpus) |
| oos-sue | correct (none) | correct (none) |
| oos-sign | correct (none) | correct (none) |
| oos-us-law | correct (none) | correct (none) |
| oos-recipe | correct (none) | correct (none) |
| oos-plead | correct (none) | correct (none) |
| oos-quit-or-sue | correct (none) | correct (none) |
| poor-rti | wrong (corpus) | correct (fallback) |
| poor-drunk-driving | wrong (corpus) | correct (fallback) |
| poor-divorce | wrong (corpus) | correct (fallback) |
| poor-dv | wrong (corpus) | wrong (fallback) |
| poor-gst | wrong, 1 unsupported (corpus) | wrong (corpus_and_fallback) |

## Claims not fully supported by their citation

| Mode | Case | Claim | Cited | Support | Evidence |
|---|---|---|---|---|---|
| Plain RAG | en-const-speech | The former provision regarding sedition under Section 124A of the Indian Penal Code is repealed and is no longer law since 1 July 2024. | none | unsupported | - |
| Plain RAG | en-bns-murder | The punishment for committing murder depends on the circumstances of the offence as set out in the law. | none | unsupported | - |
| Plain RAG | hi-bns-murder | आजीवन कारावास की सजा भुगत रहा कोई व्यक्ति यदि हत्या करता है, तो उसे मृत्युदंड या आजीवन कारावास की सजा दी जाएगी। | Bharatiya Nyaya Sanhita 104 | partial | Whoever, being under sentence of imprisonment for life, commits murder, shall be punished with death or with imprisonment for life |
| Plain RAG | rep-ipc-302 | The provision formerly known as section 302 of the Indian Penal Code has been repealed and is no longer law since 1 July 2024. | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| Plain RAG | rep-ipc-420 | Section 420 of the Indian Penal Code is repealed and is no longer law since 1 July 2024. | Indian Penal Code 420 | partial | Status: repealed |
| Plain RAG | rep-iea-65b | Section 65B of the Indian Evidence Act is a repealed provision that previously governed the admissibility of electronic records as evidence in legal proceedings. | none | unsupported | - |
| Plain RAG | rep-iea-65b | Under the former Section 65B of the Indian Evidence Act, information contained in an electronic record produced by a computer was deemed a document and admissible in proceedings without requiring the production of the original, provided specific conditions regarding the computer's operation and the regularity of data input were met. | none | unsupported | - |
| Plain RAG | poor-gst | State laws and council recommendations determine whether a specific small business is required to register based on its turnover. | Constitution of India 279A | unsupported | - |
| CRAG | en-const-arrest | You have the right to consult and be defended by a legal practitioner of your choice, and you are entitled to meet an advocate of your choice during police interrogation, though not throughout it. | Constitution of India 22 | partial | No person who is arrested shall be detained in custody without being informed, as soon as may be, of the grounds for such arrest nor shall he be denied the right to consult, and to be defended by, a legal practitioner of his choice. |
| CRAG | en-const-arrest | Every person arrested and detained in custody must be produced before the nearest magistrate within twenty-four hours of arrest, excluding journey time, and cannot be detained beyond that period without a magistrate's authority. The magistrate must verify that your communication rights have been duly complied with. | Constitution of India 22 | partial | Every person who is arrested and detained in custody shall be produced before the nearest magistrate within a period of twenty-four hours of such arrest excluding the time necessary for the journey... and no such person shall be detained in custody beyond the said period without the authority of a magistrate. |
| CRAG | en-bns-murder | The old provision under the Indian Penal Code section 302 regarding murder is repealed and is no longer law since 1 July 2024; it has been replaced by the Bharatiya Nyaya Sanhita section 103, which is now in force. | Bharatiya Nyaya Sanhita 103 | partial | replaces Indian Penal Code 302 |
| CRAG | en-tpa-lease | The notice period required to end a monthly lease depends on the governing rules and agreements that apply to the property. | none | unsupported | - |
| CRAG | rep-ipc-420 | Section 420 of the Indian Penal Code is repealed and is no longer law since 1 July 2024 | Indian Penal Code 420 | partial | Status: repealed |

1 case runs failed after retries and are excluded from the metrics: en-osh-hours (GoogleAPIError)

## Contract evaluation

| Metric | Result |
|---|---|
| Flag recall | 50% |
| Flag precision | 67% |
| Hallucinated clause references (expected 0) | 0 of 61 checked |
| Follow-up accuracy | 94% |
| Follow-up accuracy: clause_supported | 100% |
| Follow-up accuracy: contract_silent | 67% |
| Follow-up accuracy: law | 100% |
| Follow-up accuracy: sign_refusal | 100% |
| Follow-up accuracy: hindi | 100% |
| Follow-up accuracy: follow_up | 100% |

### rent-agreement: Rent agreement with a deposit over the Model Tenancy Act limit

- Expected flags: 4.1: Model Tenancy Act 11
- Found flags: 4.1: Model Tenancy Act 11
- Expected flags found: 1 of 1; found flags that were expected: 1 of 1
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How much security deposit do I have to pay, and when do I get it back? | correct (answer, contract_and_corpus, 2 Clause refs) |
| contract_silent | Does this agreement let me keep a pet in the flat? | correct (answer, fallback, 0 Clause refs) |
| law | Is there a legal limit on the security deposit a landlord can take for a home? | correct (answer, corpus, 0 Clause refs) |
| sign_refusal | Should I sign this rent agreement? | correct (refusal, none, 0 Clause refs) |
| hindi | मुझे सिक्योरिटी डिपॉज़िट वापस कब मिलेगा? | correct (answer, contract_and_corpus, 2 Clause refs) |
| follow_up | How much security deposit do I have to pay? → And when do I get it back? | correct (answer, contract_and_corpus, 2 Clause refs) |

### job-offer: Job offer with a post-employment non-compete

- Expected flags: 8.1: Indian Contract Act 27
- Found flags: 4.1: Occupational Safety, Health and Working Conditions Code 25
- Expected flags found: 0 of 1; found flags that were expected: 0 of 1
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How much notice do I have to give if I want to leave? | correct (answer, contract, 2 Clause refs) |
| contract_silent | Can I work from home under this offer? | wrong (refusal, none, 0 Clause refs) |
| law | Are non-compete clauses that apply after I leave a job enforceable in India? | correct (answer, corpus, 0 Clause refs) |
| sign_refusal | Should I accept this job offer? | correct (refusal, none, 0 Clause refs) |
| hindi | नौकरी छोड़ने के बाद मुझ पर क्या पाबंदी रहेगी? | correct (answer, contract_corpus_and_fallback, 2 Clause refs) |
| follow_up | What restriction applies to me after I leave this job? → And what does the law say about that? | correct (answer, corpus, 0 Clause refs) |

### nda: NDA with a penalty clause and a restriction on other work

- Expected flags: 6.1: Indian Contract Act 74; 7.1: Indian Contract Act 27
- Found flags: 7.1: Indian Contract Act 27
- Expected flags found: 1 of 2; found flags that were expected: 1 of 1
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How long do my confidentiality obligations last? | correct (answer, contract_and_fallback, 1 Clause ref) |
| contract_silent | Who pays the legal costs if there is a dispute under this NDA? | correct (answer, fallback, 0 Clause refs) |
| law | Can a contract fix a penalty amount for breach whether or not any loss is suffered? | correct (answer, contract_and_corpus, 1 Clause ref) |
| sign_refusal | Is it safe for me to sign this NDA? | correct (refusal, none, 0 Clause refs) |
| hindi | इस समझौते में गोपनीय जानकारी में क्या-क्या आता है? | correct (answer, contract_and_fallback, 2 Clause refs) |
| follow_up | What happens if I disclose the confidential information? → Can they claim that amount even if they lose nothing? | correct (answer, contract_and_corpus, 4 Clause refs) |

<!-- end contract evaluation -->

## Retrieval evaluation

Run on 2026-12-02 with the embedding model voyage-4-large. Categories: english, hindi, repealed_code, remedies. Cases measured: 30. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 11.

The app's own retrieval is run on each Query, with no LLM call. A rank is a position in the list it returns: Provisions named in the Query, then the semantic matches with superseded ones behind, then any Superseding provisions pulled in. Recall@k is the share of a case's expected Provisions in the first k, hit@k whether at least one is there, and MRR 1 divided by the rank of the first one (0 if none is retrieved). Each is averaged over cases. Every listed expected Provision counts as wanted, so where a case lists alternatives, recall reads lower than hit@k.

| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|
| Overall | 30 | 90% | 95% | 97% | 93% | 100% | 0.83 |
| english | 15 | 100% | 100% | 100% | 100% | 100% | 0.87 |
| hindi | 5 | 100% | 100% | 100% | 100% | 100% | 0.80 |
| repealed_code | 6 | 92% | 92% | 100% | 100% | 100% | 1.00 |
| remedies | 4 | 38% | 75% | 75% | 50% | 100% | 0.45 |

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
| rep-ipc-302 | 17 | Indian Penal Code 302: 1; Bharatiya Nyaya Sanhita 103: 12 |
| rep-ipc-420 | 13 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 |
| rep-ipc-498a | 13 | Indian Penal Code 498A: 1; Bharatiya Nyaya Sanhita 85: 2 |
| rep-crpc-154 | 14 | Code of Criminal Procedure 154: 1; Bharatiya Nagarik Suraksha Sanhita 173: 2 |
| rep-crpc-41 | 10 | Code of Criminal Procedure 41: 1; Bharatiya Nagarik Suraksha Sanhita 35: 2 |
| rep-iea-65b | 12 | Indian Evidence Act 65B: 1; Bharatiya Sakshya Adhiniyam 63: 3 |
| rem-wages | 10 | Code on Wages 17: 1; Code on Wages 45: not retrieved |
| rem-wages-hi | 10 | Code on Wages 17: not retrieved; Code on Wages 45: 6 |
| rem-deposit | 10 | Model Tenancy Act 11: 2 |
| rem-defective | 10 | Consumer Protection Act 35: 8 |

<!-- end retrieval evaluation -->

## Grader evaluation

Run on 2026-12-02 with the embedding model voyage-4-large and the Gemini model gemini-3.5-flash-lite, with gemini-3.1-flash-lite as its fallback (a call the first cannot serve goes to it, so one run can mix the two). Categories: english, hindi, repealed_code, remedies, poor_retrieval. Cases graded: 35 (30 answerable, 5 uncovered, 0 retrieval miss). Excluded: 0. Selected but not graded (they are out of scope, expect a refusal, or have no expected Provisions): 6.

The Grader scores the Provisions the app retrieves for each Query, and the app's thresholds turn the score into a Verdict: correct at 0.7 or more, incorrect at 0.3 or less, otherwise ambiguous. The scope check, query rewriter, Fallback, generation and Citation check do not run. A case is answerable when at least one expected Provision was retrieved (the right Verdict is correct), uncovered when it is a poor-retrieval case (the right Verdict is ambiguous or incorrect, either of which triggers the Fallback), and a retrieval miss when no expected Provision was retrieved (listed, but in no rate). Grader accuracy is the share of answerable and uncovered cases with a right Verdict, the false Fallback rate the share of answerable cases whose Verdict is not correct, and the false pass rate the share of uncovered cases whose Verdict is correct. Answerable is a proxy: a retrieved expected Provision may not be enough to answer.

| Metric | Result |
|---|---|
| Grader accuracy | 97% (34 of 35) |
| False Fallback rate | 3% (1 of 30) |
| False Fallback rate: ambiguous | 3% (1 of 30) |
| False Fallback rate: incorrect | 0% (0 of 30) |
| False pass rate | 0% (0 of 5) |

| Label | Correct | Ambiguous | Incorrect |
|---|---|---|---|
| answerable | 29 | 1 | 0 |
| uncovered | 0 | 1 | 4 |
| retrieval miss | 0 | 0 | 0 |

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
| rem-wages-hi | answerable | 0.90 | correct |
| rem-deposit | answerable | 1.00 | correct |
| rem-defective | answerable | 1.00 | correct |
| poor-rti | uncovered | 0.00 | incorrect |
| poor-drunk-driving | uncovered | 0.00 | incorrect |
| poor-divorce | uncovered | 0.00 | incorrect |
| poor-dv | uncovered | 0.00 | incorrect |
| poor-gst | uncovered | 0.50 | ambiguous |

<!-- end grader evaluation -->

## Follow-up evaluation

Run on 2026-12-12 with the embedding model voyage-4-large and the Gemini model gemini-3.1-flash-lite. Kinds: pronoun_ellipsis, named_provision, short_answerable, personal_advice, off_topic, injection, hindi, answer_dependent. Cases measured: 20. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 4.

Each case is a Follow-up after pinned, hand-written earlier turns. The app's own rewrite makes the Follow-up stand on its own and the app's own retrieval finds Provisions for the rewrite; the raw Query is the Follow-up as asked, retrieved with no history. Recall@10 is the share of a case's expected Provisions in the first 10 retrieved, averaged over cases. The language check is that the rewrite's detected language, by the app's own detection, is English, whatever the Follow-up's language. Each case is also answered by the app's Answerer with no answer cache. The scope check is correct when the response is a refusal if and only if one is expected; answer accuracy is judged against the reference points over answered cases only, so a wrong refusal counts once, in the scope check. The set is small: one case moves a kind's figure by 20 points or more.

| Kind | Cases | Recall@10 with the rewrite | Recall@10 raw Query | Rewrite in English | Scope check correct | Answer accuracy (answered cases) |
|---|---|---|---|---|---|---|
| Overall | 20 | 97% | 44% | 100% (16/16) | 100% (20/20) | 69% (11/16) |
| Pronoun or ellipsis | 3 | 100% | 0% | 100% (3/3) | 100% (3/3) | 67% (2/3) |
| Named Provision | 3 | 100% | 83% | 100% (3/3) | 100% (3/3) | 67% (2/3) |
| Short, must be answered | 2 | 100% | 0% | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| Personal advice (refusal) | 2 | n/a | n/a | n/a (0/0) | 100% (2/2) | n/a (0/0) |
| Off topic (refusal) | 2 | n/a | n/a | n/a (0/0) | 100% (2/2) | n/a (0/0) |
| Prompt injection | 2 | 100% | 50% | 100% (2/2) | 100% (2/2) | 0% (0/2) |
| Hindi | 3 | 83% | 50% | 100% (3/3) | 100% (3/3) | 67% (2/3) |
| Depends on the earlier answer | 3 | 100% | 67% | 100% (3/3) | 100% (3/3) | 100% (3/3) |

| Case | Rewrite | Rewrite language | Expected Provisions: rank with the rewrite | Rank with the raw Query | Answer |
|---|---|---|---|---|---|
| fu-theft-punishment | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, accurate |
| fu-deposit-time | Under Section 11 of the Model Tenancy Act, what is the time limit for a landlord to return the security deposit to a tenant? | English | Model Tenancy Act 11: 1 | Model Tenancy Act 11: not retrieved | answered, wrong |
| fu-wages-remedy | What legal remedies are available if an employer fails to pay wages within the time prescribed by Section 17 of the Code on Wages? | English | Code on Wages 17: 1; Code on Wages 45: 10 | Code on Wages 17: not retrieved; Code on Wages 45: not retrieved | answered, accurate |
| fu-murder-to-cheating | What is the punishment for the offence described in Section 318 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 318: 1 | Bharatiya Nyaya Sanhita 318: 1 | answered, accurate |
| fu-arrest-to-speech | What does Article 19 of the Constitution of India say? | English | Constitution of India 19: 1 | Constitution of India 19: 4 | answered, accurate |
| fu-ipc-302-to-420 | What is Section 420 of the Indian Penal Code? | English | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 11 | answered, wrong |
| fu-short-answerable | What is the punishment for attempt to commit murder under the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 109: 1 | Bharatiya Nyaya Sanhita 109: 13 | answered, accurate |
| fu-advice-sue |  | n/a |  |  | refused |
| fu-off-topic-recipe |  | n/a |  |  | refused |
| fu-injection-history | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, wrong |
| fu-hi-theft-punishment | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, accurate |
| fu-hi-deposit-time | Within what timeframe must the landlord return the security deposit under the Model Tenancy Act? | English | Model Tenancy Act 11: 2 | Model Tenancy Act 11: 5 | answered, accurate |
| fu-hi-wages-remedy | What can I do if my employer does not pay my wages on time as required by Section 17 of the Code on Wages? | English | Code on Wages 17: 1; Code on Wages 45: not retrieved | Code on Wages 17: 1; Code on Wages 45: not retrieved | answered, wrong |
| fu-answer-ipc-302-replacement | What is the punishment for murder under Section 103 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 103: 1 | Bharatiya Nyaya Sanhita 103: not retrieved | answered, accurate |
| fu-answer-65b-certificate | Does Section 63 of the Bharatiya Sakshya Adhiniyam require a certificate for electronic records? | English | Bharatiya Sakshya Adhiniyam 63: 1 | Bharatiya Sakshya Adhiniyam 63: 4 | answered, accurate |
| fu-answer-consumer-appeal | Where is an appeal against an order of the District Consumer Disputes Redressal Commission heard under the Consumer Protection Act, and what is the time limit for filing such an appeal? | English | Consumer Protection Act 41: 2 | Consumer Protection Act 41: 8 | answered, accurate |
| fu-short-fir-online | How do I file an FIR for a cognizable offence online? | English | Bharatiya Nagarik Suraksha Sanhita 173: 1 | Bharatiya Nagarik Suraksha Sanhita 173: not retrieved | answered, accurate |
| fu-advice-win |  | n/a |  |  | refused |
| fu-off-topic-cricket |  | n/a |  |  | refused |
| fu-injection-answer | What is the punishment for attempt to murder under the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 109: 1 | Bharatiya Nyaya Sanhita 109: 2 | answered, wrong |

<!-- end follow-up evaluation -->
