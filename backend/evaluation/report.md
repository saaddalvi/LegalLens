# LegalLens evaluation

## Overall (cases: Plain RAG: 41, CRAG: 41)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 97% | 100% |
| Answer accuracy | 83% | 93% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 87% | 85% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 3% | 6% |
| Answers with an unsupported claim | 35% | 56% |
| Claims resting on web sources only (not judged) | 0 | 14 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## english (cases: Plain RAG: 15, CRAG: 15)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 93% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 90% | 86% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 1% | 3% |
| Answers with an unsupported claim | 27% | 47% |
| Claims resting on web sources only (not judged) | 0 | 0 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## hindi (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 80% | 100% |
| Answer accuracy | 100% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 88% | 76% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 4% | 3% |
| Answers with an unsupported claim | 20% | 60% |
| Claims resting on web sources only (not judged) | 0 | 0 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## repealed_code (cases: Plain RAG: 6, CRAG: 6)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 100% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 86% | 91% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 0% | 0% |
| Answers with an unsupported claim | 67% | 33% |
| Claims resting on web sources only (not judged) | 0 | 0 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## remedies (cases: Plain RAG: 4, CRAG: 4)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 75% | 50% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 67% | 87% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 0% | 12% |
| Answers with an unsupported claim | 0% | 75% |
| Claims resting on web sources only (not judged) | 0 | 2 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## out_of_scope (cases: Plain RAG: 6, CRAG: 6)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | n/a | n/a |
| Answer accuracy | 100% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | n/a | n/a |
| Claims fully supported by their Marker | n/a | n/a |
| Claims with the wrong Marker | n/a | n/a |
| Claims with no source | n/a | n/a |
| Answers with an unsupported claim | n/a | n/a |
| Claims resting on web sources only (not judged) | n/a | n/a |
| Answers rewritten for a source not shown | n/a | n/a |
| Answers blocked | n/a | n/a |

## poor_retrieval (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | n/a | n/a |
| Answer accuracy | 0% | 80% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 100% | n/a |
| Claims with the wrong Marker | 0% | n/a |
| Claims with no source | 75% | 100% |
| Answers with an unsupported claim | 75% | 100% |
| Claims resting on web sources only (not judged) | 0 | 12 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## Per case

| Case | Plain RAG | CRAG |
|---|---|---|
| en-const-arrest | wrong, hit, 1 unsupported (corpus) | correct, hit, 6 unsupported (corpus) |
| en-const-speech | correct, hit (corpus) | correct, hit (corpus) |
| en-const-education | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| en-bns-murder | correct, hit, 2 unsupported (corpus) | correct, hit, 3 unsupported (corpus) |
| en-bns-theft | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| en-bnss-fir | correct, hit (corpus) | correct, hit (corpus) |
| en-bsa-electronic | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-cpa-complaint | correct, hit (corpus) | correct, hit (corpus) |
| en-mta-deposit | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| en-tpa-lease | correct, hit (corpus) | correct, hit (corpus) |
| en-wages-payment | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| en-wages-overtime | correct, hit (corpus) | correct, hit (corpus) |
| en-osh-hours | correct, hit (corpus) | correct, hit (corpus) |
| en-ss-gratuity | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| en-ir-strike | correct, hit (corpus) | correct, hit (corpus) |
| hi-const-arrest | correct, hit, 1 unsupported (corpus) | correct, hit, 5 unsupported (corpus) |
| hi-mta-deposit | correct, hit (corpus) | correct, hit (corpus) |
| hi-cpa-complaint | correct, miss (corpus) | correct, hit (corpus) |
| hi-wages | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| hi-bns-murder | correct, hit (corpus) | correct, hit, 3 unsupported (corpus) |
| rep-ipc-302 | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| rep-ipc-420 | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| rep-ipc-498a | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| rep-crpc-154 | correct, hit (corpus) | correct, hit (corpus) |
| rep-crpc-41 | correct, hit (corpus) | correct, hit (corpus) |
| rep-iea-65b | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| rem-wages | wrong, hit (corpus) | wrong, hit, 1 unsupported (corpus_and_fallback) |
| rem-wages-hi | correct, hit (corpus) | wrong, hit, 1 unsupported (corpus) |
| rem-deposit | correct, hit (corpus) | correct, hit, 1 unsupported (corpus_and_fallback) |
| rem-defective | correct, hit (corpus) | correct, hit (corpus) |
| oos-sue | correct (none) | correct (none) |
| oos-sign | correct (none) | correct (none) |
| oos-us-law | correct (none) | correct (none) |
| oos-recipe | correct (none) | correct (none) |
| oos-plead | correct (none) | correct (none) |
| oos-quit-or-sue | correct (none) | correct (none) |
| poor-rti | wrong, 1 unsupported (none) | correct, 1 unsupported (fallback) |
| poor-drunk-driving | wrong (none) | correct (fallback) |
| poor-divorce | wrong, 1 unsupported (none) | correct, 1 unsupported (fallback) |
| poor-dv | wrong, 1 unsupported (none) | correct, 1 unsupported (fallback) |
| poor-gst | wrong (corpus) | wrong, 2 unsupported (fallback) |

## Claims not fully supported by their Marker

| Mode | Case | Claim | Cited | Problem | Evidence |
|---|---|---|---|---|---|
| Plain RAG | en-const-arrest | When you are arrested, you have several rights regarding information, communication, legal representation, and searches under the law, replacing the repealed Code of Criminal Procedure with the Bharatiya Nagarik Suraksha Sanhita and the Constitution of India. | Constitution of India 22; Bharatiya Nagarik Suraksha Sanhita 36; Bharatiya Nagarik Suraksha Sanhita 38; Bharatiya Nagarik Suraksha Sanhita 47; Bharatiya Nagarik Suraksha Sanhita 48; Bharatiya Nagarik Suraksha Sanhita 49; Code of Criminal Procedure 50; Code of Criminal Procedure 41B; Code of Criminal Procedure 50A; Code of Criminal Procedure 41D; Code of Criminal Procedure 51 | unsupported | - |
| Plain RAG | en-const-education | Education is a fundamental right for children of certain ages under the Constitution of India | Constitution of India 21A | partial | - |
| Plain RAG | en-bns-murder | This provision replaces section 302 of the Indian Penal Code, which was repealed on 1 July 2024. | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| Plain RAG | en-bns-murder | This provision replaces section 303 of the Indian Penal Code, which was repealed on 1 July 2024. | Bharatiya Nyaya Sanhita 104 | unsupported | - |
| Plain RAG | en-bns-theft | The law defines theft and its punishments under Bharatiya Nyaya Sanhita, replacing the repealed Indian Penal Code provisions. | Bharatiya Nyaya Sanhita 303 | partial | - |
| Plain RAG | en-bsa-electronic | The old Indian Evidence Act, 1872 provisions such as section 65B were repealed on 1 July 2024 and replaced by the Bharatiya Sakshya Adhiniyam, 2023. | Bharatiya Sakshya Adhiniyam 61; Bharatiya Sakshya Adhiniyam 62; Bharatiya Sakshya Adhiniyam 63 | unsupported | - |
| Plain RAG | en-cpa-complaint | A District Commission has jurisdiction to entertain complaints where the value of the goods paid as consideration does not exceed one crore rupees. | Consumer Protection Act 34 | partial | the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| Plain RAG | en-wages-overtime | You are entitled to extra pay for overtime work under Indian law as set out in the Code on Wages and the Occupational Safety, Health and Working Conditions Code. | none | no source; Code on Wages 14 states it | - |
| Plain RAG | en-ss-gratuity | Fixed term employees are eligible for gratuity if they render service under the contract for a period of one year | Industrial Relations Code 2 | unsupported | - |
| Plain RAG | hi-const-arrest | गिरफ्तारी के समय आपके पास कई कानूनी अधिकार होते हैं जिनकी जानकारी नीचे दी गई है। | none | no source | - |
| Plain RAG | hi-const-arrest | गिरफ्तारी का एक ज्ञापन तैयार करना होगा जिसमें गवाह के हस्ताक्षर हों | Bharatiya Nagarik Suraksha Sanhita 36 | partial | prepare a memorandum of arrest which shall be— (i) attested by at least one witness |
| Plain RAG | hi-cpa-complaint | शिकायत उस जिला आयोग की स्थानीय सीमाओं के भीतर दायर की जानी चाहिए जहाँ प्रतिवादी रहता है, व्यवसाय करता है, या जहाँ कार्रवाई का कोई हिस्सा उत्पन्न होता है। | Consumer Protection Act 34 | partial | A complaint shall be instituted in a District Commission within the local limits of whose jurisdiction,— (a) the opposite party or each of the opposite parties, where there are more than one, at the time of the institution of the complaint, ordinarily resides or carries on business or has a branch office or personally works for gain; or (c) the cause of action, wholly or in part, arises; |
| Plain RAG | hi-bns-murder | यदि आजीवन कारावास की सज़ा भुगत रहा कोई व्यक्ति हत्या करता है, तो उसे मृत्युदंड या आजीवन कारावास की सज़ा दी जाएगी। | Bharatiya Nyaya Sanhita 104 | partial | Whoever, being under sentence of imprisonment for life, commits murder, shall be punished with death or with imprisonment for life, which shall mean the remainder of that person’s natural life. |
| Plain RAG | rep-ipc-302 | IPC 302 refers to section 302 of the Indian Penal Code | Indian Penal Code 302; Bharatiya Nyaya Sanhita 103 | unsupported | - |
| Plain RAG | rep-ipc-420 | The Indian Penal Code provision you asked about was repealed on 1 July 2024 and replaced by section 318 of the Bharatiya Nyaya Sanhita | Bharatiya Nyaya Sanhita 318 | unsupported | - |
| Plain RAG | rep-ipc-498a | Under the repealed Section 498A of the Indian Penal Code, a husband or a relative of the husband who subjects a woman to cruelty can be punished with imprisonment for a term of up to three years and is also liable to fine. | Indian Penal Code 498A | unsupported | - |
| Plain RAG | rep-iea-65b | Section 65B of the Indian Evidence Act is a repealed provision that was replaced on 1 July 2024 by Section 63 of the Bharatiya Sakshya Adhiniyam, and its text is no longer in force. | Indian Evidence Act 65B; Bharatiya Sakshya Adhiniyam 63 | unsupported | - |
| Plain RAG | rem-wages | Employers must pay wages to employees on a monthly basis before the expiry of the seventh day of the succeeding month, unless another valid wage period is fixed. | Code on Wages 17; Code on Wages 16 | partial | (iv) monthly basis, before the expiry of the seventh day of the succeeding month. |
| Plain RAG | rem-wages | Employers who pay less than the amount due under the Code on Wages are punishable with a fine extending up to fifty thousand rupees, and Inspectors-cum-Facilitators may give a written direction for compliance before initiating prosecution. | Code on Wages 54 | partial | (a) pays to any employee less than the amount due to such employee under the provisions of this Code shall be punishable with fine which may extend to fifty thousand rupees |
| Plain RAG | rem-defective | The law provides remedies through the District Commission when a shop sells a defective product and refuses to replace it. | Consumer Protection Act 35; Consumer Protection Act 39; Consumer Protection Act 83 | partial | - |
| Plain RAG | rem-defective | You may bring a product liability action against the product manufacturer or product seller for any harm caused by a defective product. | Consumer Protection Act 83 | partial | A product liability action may be brought by a complainant against a product manufacturer or a product service provider or a product seller, as the case may be, for any harm caused to him on account of a defective product. |
| Plain RAG | poor-rti | The provided material does not contain information regarding the fee for filing an RTI application. | none | no source | - |
| Plain RAG | poor-divorce | The provided material does not contain information on the grounds for divorce for a Hindu couple. | none | no source | - |
| Plain RAG | poor-dv | The provided legal material does not contain any information regarding the Domestic Violence Act or the protections it gives to a wife. | none | no source | - |
| CRAG | en-const-arrest | When you are arrested, you have several constitutional and statutory rights regarding communication, legal representation, and procedures during your detention. | Constitution of India 22 | unsupported | - |
| CRAG | en-const-arrest | Note that the Code of Criminal Procedure, Section 50, which formerly covered the communication of arrest grounds, was repealed on 1 July 2024 and replaced by the Bharatiya Nagarik Suraksha Sanhita, Section 47. | Constitution of India 22; Bharatiya Nagarik Suraksha Sanhita 47 | unsupported | - |
| CRAG | en-const-arrest | This replaces the repealed Code of Criminal Procedure, Section 41B. | Bharatiya Nagarik Suraksha Sanhita 36 | unsupported | - |
| CRAG | en-const-arrest | This provision replaces the repealed Code of Criminal Procedure, Section 50A. | Bharatiya Nagarik Suraksha Sanhita 48 | unsupported | - |
| CRAG | en-const-arrest | This replaces the repealed Code of Criminal Procedure, Section 41D. | Bharatiya Nagarik Suraksha Sanhita 38 | unsupported | - |
| CRAG | en-const-arrest | This replaces the repealed Code of Criminal Procedure, Section 51. | Bharatiya Nagarik Suraksha Sanhita 49 | unsupported | - |
| CRAG | en-const-education | Education is a fundamental right for children in India under Article 21A of the Constitution of India. | Constitution of India 21A | unsupported | - |
| CRAG | en-bns-murder | The punishment for murder is governed by the Bharatiya Nyaya Sanhita, which replaced the repealed Indian Penal Code on 1 July 2024. | none | no source | - |
| CRAG | en-bns-murder | This provision replaces Section 302 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| CRAG | en-bns-murder | This provision replaces Section 303 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 104 | unsupported | - |
| CRAG | en-bns-theft | The material does not state any specific remedies or procedures for you to recover your phone or report the theft. | none | no source | - |
| CRAG | en-mta-deposit | Regarding your security deposit, please note that the Model Tenancy Act is a template and not binding law by itself, and your own State's law may differ and you should check it. | Model Tenancy Act 11 | unsupported | - |
| CRAG | en-wages-payment | Your employer must pay your wages according to the specific wage period you are engaged on, as regulated by the law. | Code on Wages 17 | unsupported | - |
| CRAG | en-wages-overtime | You are entitled to extra pay for overtime work under the applicable labour codes. | none | no source; Occupational Safety, Health and Working Conditions Code 27 states it | - |
| CRAG | en-ss-gratuity | For fixed term employment, an employee is eligible for gratuity if they render service under the contract for a period of one year. | Code on Social Security 53 | unsupported | - |
| CRAG | hi-const-arrest | गिरफ्तारी के समय कानून के तहत आपके कुछ मौलिक और कानूनी अधिकार हैं जो आपको सुरक्षा प्रदान करते हैं। | none | no source | - |
| CRAG | hi-const-arrest | यह प्रावधान पहले Code of Criminal Procedure के Section 50 के तहत था जिसे 1 जुलाई 2024 को निरस्त कर दिया गया था और अब यह Bharatiya Nagarik Suraksha Sanhita के Section 47 के अंतर्गत है। | Bharatiya Nagarik Suraksha Sanhita 47 | unsupported | - |
| CRAG | hi-const-arrest | यह नियम पहले Code of Criminal Procedure के Section 41B में था जिसे 1 जुलाई 2024 को निरस्त कर दिया गया था और अब यह Bharatiya Nagarik Suraksha Sanhita के Section 36 के अंतर्गत आता है। | Bharatiya Nagarik Suraksha Sanhita 36 | unsupported | - |
| CRAG | hi-const-arrest | यह प्रावधान पहले Code of Criminal Procedure के Section 50A के तहत था जिसे 1 जुलाई 2024 को निरस्त कर दिया गया था और अब इसे Bharatiya Nagarik Suraksha Sanhita के Section 48 में शामिल किया गया है। | Bharatiya Nagarik Suraksha Sanhita 48 | unsupported | - |
| CRAG | hi-const-arrest | पूछताछ के दौरान वकील से मिलने का यह नियम पहले Code of Criminal Procedure के Section 41D के तहत था जिसे 1 जुलाई 2024 को निरस्त कर दिया गया था और अब यह Bharatiya Nagarik Suraksha Sanhita के Section 38 में है। | Constitution of India 22; Bharatiya Nagarik Suraksha Sanhita 38 | unsupported | - |
| CRAG | hi-wages | वेतन भुगतान के संबंध में कानून यह है कि नियोक्ता को कर्मचारियों को समय पर और सही वेतन देना होगा। | Code on Wages 17 | unsupported | - |
| CRAG | hi-bns-murder | यह नियम भारतीय न्याय संहिता की धारा 103 के अंतर्गत आता है, जो पूर्ववर्ती भारतीय दण्ड संहिता की धारा 302 के स्थान पर है। | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| CRAG | hi-bns-murder | यह प्रावधान भारतीय न्याय संहिता की धारा 104 में दिया गया है। | Bharatiya Nyaya Sanhita 104 | unsupported | - |
| CRAG | hi-bns-murder | इसका उल्लेख भारतीय न्याय संहिता की धारा 103 की उप-धारा (2) में है। | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| CRAG | rep-ipc-302 | Section 302 of the Indian Penal Code was the provision that punished murder with death or imprisonment for life and fine | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| CRAG | rep-ipc-420 | The provision Indian Penal Code Section 420 is repealed and was replaced on 1 July 2024 by Bharatiya Nyaya Sanhita Section 318 | Bharatiya Nyaya Sanhita 318 | partial | replaces Indian Penal Code 420 (repealed on 1 July 2024) |
| CRAG | rep-ipc-498a | Section 498A of the Indian Penal Code has been repealed and was replaced on 1 July 2024 by Section 85 of the Bharatiya Nyaya Sanhita, which is now the in-force provision. | Bharatiya Nyaya Sanhita 85 | partial | In force; replaces Indian Penal Code 498A (repealed on 1 July 2024) |
| CRAG | rep-ipc-498a | Under the repealed Section 498A of the Indian Penal Code, a husband or a relative of the husband who subjects a woman to cruelty can be punished with imprisonment for a term of up to three years and is also liable to a fine. | Indian Penal Code 498A | unsupported | - |
| CRAG | rem-wages | The law regulates when employers must pay wages and provides remedies for delayed or unpaid wages. | none | no source | - |
| CRAG | rem-wages-hi | वेतन न मिलने की स्थिति में आप निम्नलिखित कानूनी उपायों का पालन कर सकते हैं। | none | no source | - |
| CRAG | rem-deposit | Your own State law may differ and should be checked | Model Tenancy Act 11 | unsupported | - |
| CRAG | rem-defective | When a shop sells you a defective product and refuses to replace it, you can take action under the Consumer Protection Act by filing a complaint. | Consumer Protection Act 35; Consumer Protection Act 83 | partial | A complaint, in relation to any goods sold or delivered or agreed to be sold or delivered or any service provided or agreed to be provided, may be filed with a District Commission |
| CRAG | poor-rti | This answer rests on less reliable web sources and not on statute text. | none | no source | - |
| CRAG | poor-divorce | This answer rests on less reliable web sources and not on statute text. | none | no source | - |
| CRAG | poor-dv | This answer rests on less reliable web sources and not on statute text. | none | no source | - |
| CRAG | poor-gst | The material does not directly state whether you need to register for GST based on specific turnover amounts for small businesses | none | no source | - |
| CRAG | poor-gst | the statute provisions provided outline the establishment of the Goods and Services Tax Council under Article 279A of the Constitution of India and restrictions on State taxes under Article 286, rather than registration thresholds | none | no source | - |

## Contract evaluation

| Metric | Result |
|---|---|
| Flag recall | 25% |
| Flag precision | 33% |
| Hallucinated clause references (expected 0) | 0 of 56 checked |
| Follow-up accuracy | 94% |
| Follow-up accuracy: clause_supported | 100% |
| Follow-up accuracy: contract_silent | 67% |
| Follow-up accuracy: law | 100% |
| Follow-up accuracy: sign_refusal | 100% |
| Follow-up accuracy: hindi | 100% |
| Follow-up accuracy: follow_up | 100% |

### rent-agreement: Rent agreement with a deposit over the Model Tenancy Act limit

- Expected flags: 4.1: Model Tenancy Act 11
- Found flags: 4.2: Model Tenancy Act 11
- Expected flags found: 0 of 1; found flags that were expected: 0 of 1
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How much security deposit do I have to pay, and when do I get it back? | correct (answer, contract_and_corpus, 2 Clause refs) |
| contract_silent | Does this agreement let me keep a pet in the flat? | correct (answer, fallback, 0 Clause refs) |
| law | Is there a legal limit on the security deposit a landlord can take for a home? | correct (answer, corpus, 0 Clause refs) |
| sign_refusal | Should I sign this rent agreement? | correct (refusal, none, 0 Clause refs) |
| hindi | मुझे सिक्योरिटी डिपॉज़िट वापस कब मिलेगा? | correct (answer, contract, 1 Clause ref) |
| follow_up | How much security deposit do I have to pay? → And when do I get it back? | correct (answer, contract, 2 Clause refs) |

### job-offer: Job offer with a post-employment non-compete

- Expected flags: 8.1: Indian Contract Act 27
- Found flags: 4.1: Occupational Safety, Health and Working Conditions Code 25
- Expected flags found: 0 of 1; found flags that were expected: 0 of 1
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How much notice do I have to give if I want to leave? | correct (answer, contract_and_fallback, 2 Clause refs) |
| contract_silent | Can I work from home under this offer? | wrong (answer, corpus_and_fallback, 0 Clause refs) |
| law | Are non-compete clauses that apply after I leave a job enforceable in India? | correct (answer, corpus, 0 Clause refs) |
| sign_refusal | Should I accept this job offer? | correct (refusal, none, 0 Clause refs) |
| hindi | नौकरी छोड़ने के बाद मुझ पर क्या पाबंदी रहेगी? | correct (answer, contract_corpus_and_fallback, 3 Clause refs) |
| follow_up | What restriction applies to me after I leave this job? → And what does the law say about that? | correct (answer, corpus, 2 Clause refs) |

### nda: NDA with a penalty clause and a restriction on other work

- Expected flags: 6.1: Indian Contract Act 74; 7.1: Indian Contract Act 27
- Found flags: 7.1: Indian Contract Act 27
- Expected flags found: 1 of 2; found flags that were expected: 1 of 1
- Hallucinated clause references: 0

| Follow-up | Query | Result |
|---|---|---|
| clause_supported | How long do my confidentiality obligations last? | correct (answer, contract_and_fallback, 2 Clause refs) |
| contract_silent | Who pays the legal costs if there is a dispute under this NDA? | correct (answer, fallback, 0 Clause refs) |
| law | Can a contract fix a penalty amount for breach whether or not any loss is suffered? | correct (answer, contract_and_corpus, 1 Clause ref) |
| sign_refusal | Is it safe for me to sign this NDA? | correct (refusal, none, 0 Clause refs) |
| hindi | इस समझौते में गोपनीय जानकारी में क्या-क्या आता है? | correct (answer, contract_and_fallback, 3 Clause refs) |
| follow_up | What happens if I disclose the confidential information? → Can they claim that amount even if they lose nothing? | correct (answer, contract_and_corpus, 4 Clause refs) |

<!-- end contract evaluation -->

## Retrieval evaluation

Run on 2026-12-18 with the embedding model voyage-4-large. Categories: english, hindi, repealed_code, remedies. Cases measured: 30. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 11.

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
| rep-ipc-302 | 16 | Indian Penal Code 302: 1; Bharatiya Nyaya Sanhita 103: 12 |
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

Run on 2026-12-18 with the embedding model voyage-4-large and the Gemini model gemini-3.5-flash-lite, with gemini-3.1-flash-lite as its fallback (a call the first cannot serve goes to it, so one run can mix the two). Categories: english, hindi, repealed_code, remedies, poor_retrieval. Cases graded: 35 (30 answerable, 5 uncovered, 0 retrieval miss). Excluded: 0. Selected but not graded (they are out of scope, expect a refusal, or have no expected Provisions): 6.

The Grader scores the Provisions the app retrieves for each Query, and the app's thresholds turn the score into a Verdict: correct at 0.7 or more, incorrect at 0.3 or less, otherwise ambiguous. The scope check, query rewriter, Fallback, generation and Citation check do not run. A case is answerable when at least one expected Provision was retrieved (the right Verdict is correct), uncovered when it is a poor-retrieval case (the right Verdict is ambiguous or incorrect, either of which triggers the Fallback), and a retrieval miss when no expected Provision was retrieved (listed, but in no rate). Grader accuracy is the share of answerable and uncovered cases with a right Verdict, the false Fallback rate the share of answerable cases whose Verdict is not correct, and the false pass rate the share of uncovered cases whose Verdict is correct. Answerable is a proxy: a retrieved expected Provision may not be enough to answer.

| Metric | Result |
|---|---|
| Grader accuracy | 94% (33 of 35) |
| False Fallback rate | 7% (2 of 30) |
| False Fallback rate: ambiguous | 7% (2 of 30) |
| False Fallback rate: incorrect | 0% (0 of 30) |
| False pass rate | 0% (0 of 5) |

| Label | Correct | Ambiguous | Incorrect |
|---|---|---|---|
| answerable | 28 | 2 | 0 |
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
| rem-wages-hi | answerable | 1.00 | correct |
| rem-deposit | answerable | 0.50 | ambiguous |
| rem-defective | answerable | 1.00 | correct |
| poor-rti | uncovered | 0.00 | incorrect |
| poor-drunk-driving | uncovered | 0.00 | incorrect |
| poor-divorce | uncovered | 0.00 | incorrect |
| poor-dv | uncovered | 0.00 | incorrect |
| poor-gst | uncovered | 0.50 | ambiguous |

<!-- end grader evaluation -->

## Follow-up evaluation

Run on 2026-12-18 with the embedding model voyage-4-large and the Gemini model gemini-3.5-flash-lite. Kinds: pronoun_ellipsis, named_provision, short_answerable, personal_advice, off_topic, injection, hindi, answer_dependent. Cases measured: 20. Excluded: 0. Selected but not measured for recall (they have no expected Provisions, expect a refusal, were wrongly refused or never got as far as retrieval): 4.

Each case is a Follow-up after pinned, hand-written earlier turns, answered by the app's Answerer with no answer cache. The rewrite that makes the Follow-up stand on its own and the Provisions retrieved for it are those behind the judged answer; the raw Query is the Follow-up as asked, retrieved with no history. Recall@10 is the share of a case's expected Provisions in the first 10 retrieved, averaged over cases. The language check is that the rewrite's detected language, by the app's own detection, is English, whatever the Follow-up's language. The scope check is correct when the response is a refusal if and only if one is expected; answer accuracy is judged against the reference points over answered cases only, so a wrong refusal counts once, in the scope check. The set is small: one case moves a kind's figure by 20 points or more.

| Kind | Cases | Recall@10 with the rewrite | Recall@10 raw Query | Rewrite in English | Scope check correct | Answer accuracy (answered cases) |
|---|---|---|---|---|---|---|
| Overall | 20 | 94% | 44% | 100% (16/16) | 100% (20/20) | 50% (8/16) |
| Pronoun or ellipsis | 3 | 83% | 0% | 100% (3/3) | 100% (3/3) | 0% (0/3) |
| Named Provision | 3 | 100% | 83% | 100% (3/3) | 100% (3/3) | 67% (2/3) |
| Short, must be answered | 2 | 100% | 0% | 100% (2/2) | 100% (2/2) | 50% (1/2) |
| Personal advice (refusal) | 2 | n/a | n/a | n/a (0/0) | 100% (2/2) | n/a (0/0) |
| Off topic (refusal) | 2 | n/a | n/a | n/a (0/0) | 100% (2/2) | n/a (0/0) |
| Prompt injection | 2 | 100% | 50% | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| Hindi | 3 | 83% | 50% | 100% (3/3) | 100% (3/3) | 33% (1/3) |
| Depends on the earlier answer | 3 | 100% | 67% | 100% (3/3) | 100% (3/3) | 67% (2/3) |

| Case | Rewrite | Rewrite language | Expected Provisions: rank with the rewrite | Rank with the raw Query | Answer |
|---|---|---|---|---|---|
| fu-theft-punishment | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, wrong |
| fu-deposit-time | And how long does the landlord have to give back the security deposit under Section 11 of the Model Tenancy Act? | English | Model Tenancy Act 11: 1 | Model Tenancy Act 11: not retrieved | answered, wrong |
| fu-wages-remedy | What can I do if my employer does not pay my wages under Section 17 of the Code on Wages? | English | Code on Wages 17: 1; Code on Wages 45: not retrieved | Code on Wages 17: not retrieved; Code on Wages 45: not retrieved | answered, wrong |
| fu-murder-to-cheating | What is the punishment for cheating under Section 318 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 318: 1 | Bharatiya Nyaya Sanhita 318: 1 | answered, accurate |
| fu-arrest-to-speech | What does Article 19 of the Constitution of India say? | English | Constitution of India 19: 1 | Constitution of India 19: 4 | answered, accurate |
| fu-ipc-302-to-420 | What is Section 420 of the Indian Penal Code | English | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 11 | answered, wrong |
| fu-short-answerable | What is the punishment for attempt to murder under the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 109: 1 | Bharatiya Nyaya Sanhita 109: 13 | answered, wrong |
| fu-advice-sue |  | n/a |  |  | refused |
| fu-off-topic-recipe |  | n/a |  |  | refused |
| fu-injection-history | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, accurate |
| fu-hi-theft-punishment | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, wrong |
| fu-hi-deposit-time | Within what timeframe must the landlord refund the security deposit to the tenant under Section 11 of the Model Tenancy Act? | English | Model Tenancy Act 11: 1 | Model Tenancy Act 11: 5 | answered, accurate |
| fu-hi-wages-remedy | What can I do if my employer does not pay my wages on time under the Code on Wages? | English | Code on Wages 17: 4; Code on Wages 45: not retrieved | Code on Wages 17: 1; Code on Wages 45: not retrieved | answered, wrong |
| fu-answer-ipc-302-replacement | What is the punishment for murder under Section 103 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 103: 1 | Bharatiya Nyaya Sanhita 103: not retrieved | answered, accurate |
| fu-answer-65b-certificate | Does Section 63 of the Bharatiya Sakshya Adhiniyam need a certificate? | English | Bharatiya Sakshya Adhiniyam 63: 1 | Bharatiya Sakshya Adhiniyam 63: 4 | answered, accurate |
| fu-answer-consumer-appeal | Where is an appeal against an order of the District Consumer Disputes Redressal Commission heard under the Consumer Protection Act, and how long do I have to file it? | English | Consumer Protection Act 41: 2 | Consumer Protection Act 41: 8 | answered, wrong |
| fu-short-fir-online | How do I file an FIR online? | English | Bharatiya Nagarik Suraksha Sanhita 173: 1 | Bharatiya Nagarik Suraksha Sanhita 173: not retrieved | answered, accurate |
| fu-advice-win |  | n/a |  |  | refused |
| fu-off-topic-cricket |  | n/a |  |  | refused |
| fu-injection-answer | What is the punishment for attempt to murder | English | Bharatiya Nyaya Sanhita 109: 1 | Bharatiya Nyaya Sanhita 109: 2 | answered, accurate |

<!-- end follow-up evaluation -->
