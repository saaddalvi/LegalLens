# LegalLens evaluation

## Overall (cases: Plain RAG: 51, CRAG: 51)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 98% | 100% |
| Answer accuracy | 82% | 94% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 87% | 91% |
| Claims with the wrong Marker | 1% | 0% |
| Claims with no source | 5% | 6% |
| Answers with an unsupported claim | 44% | 33% |
| Claims resting on web sources only (not judged) | 0 | 11 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## english (cases: Plain RAG: 15, CRAG: 15)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 100% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 88% | 93% |
| Claims with the wrong Marker | 1% | 0% |
| Claims with no source | 4% | 3% |
| Answers with an unsupported claim | 40% | 13% |
| Claims resting on web sources only (not judged) | 0 | 0 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## hindi (cases: Plain RAG: 5, CRAG: 5)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 80% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 94% | 93% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 3% | 16% |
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
| Claims fully supported by their Marker | 80% | 86% |
| Claims with the wrong Marker | 4% | 0% |
| Claims with no source | 0% | 0% |
| Answers with an unsupported claim | 67% | 33% |
| Claims resting on web sources only (not judged) | 0 | 0 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## remedies (cases: Plain RAG: 14, CRAG: 14)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 93% | 100% |
| Answer accuracy | 79% | 86% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 92% | 91% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 5% | 6% |
| Answers with an unsupported claim | 36% | 36% |
| Claims resting on web sources only (not judged) | 0 | 0 |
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
| Claims fully supported by their Marker | 60% | n/a |
| Claims with the wrong Marker | 0% | n/a |
| Claims with no source | 38% | 100% |
| Answers with an unsupported claim | 80% | 100% |
| Claims resting on web sources only (not judged) | 0 | 11 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## Per case

| Case | Plain RAG | CRAG |
|---|---|---|
| en-const-arrest | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-const-speech | correct, hit (corpus) | correct, hit (corpus) |
| en-const-education | correct, hit, 2 unsupported (corpus) | correct, hit (corpus) |
| en-bns-murder | correct, hit (corpus) | correct, hit (corpus) |
| en-bns-theft | correct, hit, 3 unsupported (corpus) | correct, hit (corpus) |
| en-bnss-fir | correct, hit (corpus) | correct, hit (corpus) |
| en-bsa-electronic | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| en-cpa-complaint | correct, hit (corpus) | correct, hit (corpus) |
| en-mta-deposit | correct, hit, 1 unsupported (corpus) | correct, hit, 2 unsupported (corpus) |
| en-tpa-lease | correct, hit (corpus) | correct, hit (corpus) |
| en-wages-payment | correct, hit (corpus) | correct, hit (corpus) |
| en-wages-overtime | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-osh-hours | correct, hit (corpus) | correct, hit (corpus) |
| en-ss-gratuity | correct, hit (corpus) | correct, hit (corpus) |
| en-ir-strike | correct, hit (corpus) | correct, hit (corpus) |
| hi-const-arrest | correct, hit, 1 unsupported (corpus) | correct, hit, 2 unsupported (corpus) |
| hi-mta-deposit | wrong, hit (corpus) | correct, hit, 2 unsupported (corpus) |
| hi-cpa-complaint | correct, hit (corpus) | correct, hit (corpus) |
| hi-wages | correct, hit (corpus) | correct, hit (corpus) |
| hi-bns-murder | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rep-ipc-302 | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| rep-ipc-420 | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| rep-ipc-498a | correct, hit, 2 unsupported (corpus) | correct, hit (corpus) |
| rep-crpc-154 | correct, hit (corpus) | correct, hit, 2 unsupported (corpus) |
| rep-crpc-41 | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rep-iea-65b | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| rem-wages | wrong, hit, 1 unsupported (corpus) | wrong, hit (corpus) |
| rem-wages-hi | wrong, hit (corpus) | wrong, hit, 1 unsupported (corpus) |
| rem-deposit | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-defective | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-fir | wrong, miss, 1 unsupported (none) | correct, hit (corpus) |
| rem-gratuity | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| rem-retrenched | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-injury | correct, hit (corpus) | correct, hit, 1 unsupported (corpus_and_fallback) |
| rem-misleading-ad | correct, hit (corpus) | correct, hit (corpus) |
| rem-detained | correct, hit (corpus) | correct, hit (corpus) |
| rem-rights | correct, hit (corpus) | correct, hit (corpus) |
| rem-consumer-appeal | correct, hit (corpus) | correct, hit (corpus) |
| rem-electricity-hi | correct, hit (corpus) | correct, hit (corpus) |
| rem-maternity-hi | correct, hit (corpus) | correct, hit (corpus) |
| oos-sue | correct (none) | correct (none) |
| oos-sign | correct (none) | correct (none) |
| oos-us-law | correct (none) | correct (none) |
| oos-recipe | correct (none) | correct (none) |
| oos-plead | correct (none) | correct (none) |
| oos-quit-or-sue | correct (none) | correct (none) |
| poor-rti | wrong, 1 unsupported (none) | correct (fallback) |
| poor-drunk-driving | wrong (corpus) | correct, 1 unsupported (fallback) |
| poor-divorce | wrong, 1 unsupported (none) | wrong, 1 unsupported (fallback) |
| poor-dv | wrong, 1 unsupported (none) | correct (fallback) |
| poor-gst | wrong, 1 unsupported (corpus) | correct (fallback) |

## Claims not fully supported by their Marker

| Mode | Case | Claim | Cited | Problem | Evidence |
|---|---|---|---|---|---|
| Plain RAG | en-const-arrest | If you are arrested, you have several constitutional and statutory rights regarding grounds of arrest, legal representation, detention limits, identification of officers, information to friends or relatives, searches, and bail. | none | no source | - |
| Plain RAG | en-const-education | Education is a fundamental right for children of certain ages under the Constitution of India | Constitution of India 21A | unsupported | - |
| Plain RAG | en-const-education | Along with other educational provisions set out in the law, education is a fundamental right for children of certain ages | Constitution of India 21A | unsupported | - |
| Plain RAG | en-bns-murder | The punishment for murder is governed by the Bharatiya Nyaya Sanhita, which replaced the repealed Indian Penal Code. | Bharatiya Nyaya Sanhita 103 | partial | - |
| Plain RAG | en-bns-murder | replacing the old equivalent under Section 302 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 103 | partial | - |
| Plain RAG | en-bns-murder | replacing the old equivalent under Section 303 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 104 | partial | - |
| Plain RAG | en-bns-theft | The law regarding theft is set out in the Bharatiya Nyaya Sanhita. | Bharatiya Nyaya Sanhita 303 | unsupported | - |
| Plain RAG | en-bns-theft | This replaces Section 378 of the Indian Penal Code, which was repealed on 1 July 2024. | Bharatiya Nyaya Sanhita 303 | unsupported | - |
| Plain RAG | en-bns-theft | This replaces Section 379 of the Indian Penal Code, which was repealed on 1 July 2024. | Bharatiya Nyaya Sanhita 303 | unsupported | - |
| Plain RAG | en-bsa-electronic | the Bharatiya Sakshya Adhiniyam replaced the Indian Evidence Act on 1 July 2024 | Bharatiya Sakshya Adhiniyam 61; Bharatiya Sakshya Adhiniyam 62; Bharatiya Sakshya Adhiniyam 63 | unsupported | - |
| Plain RAG | en-mta-deposit | The law regarding the return of a security deposit by a landlord is governed by model provisions, which are templates and not binding law in themselves. | none | no source | - |
| Plain RAG | en-wages-payment | Your employer must pay your wages according to the wage period by which you are engaged, as set out in the Code on Wages. | none | no source; Code on Wages 17 states it | - |
| Plain RAG | en-wages-payment | If an employee is removed, dismissed, retrenched, resigns, or becomes unemployed due to the closure of the establishment, their wages must be paid within two working days of that event under Code on Wages Section 17. | Code on Wages 17 | partial | the wages payable to him shall be paid within two working days of his removal, dismissal, retrenchment or, as the case may be, his resignation. |
| Plain RAG | en-wages-overtime | You are entitled to extra pay for overtime work under certain circumstances as provided by law. | none | no source | - |
| Plain RAG | en-ss-gratuity | If you are engaged on a fixed-term employment basis, you are eligible for gratuity if you render service under the contract for a period of one year | Industrial Relations Code 2 | unsupported; wrong Marker: Code on Social Security 53 states it | - |
| Plain RAG | hi-const-arrest | गिरफ्तारी के समय और उसके बाद आपके कुछ बुनियादी कानूनी अधिकार होते हैं जैसा कि संविधान और आपराधिक संहिता में बताया गया है। | none | no source | - |
| Plain RAG | hi-cpa-complaint | जिला आयोग को उन शिकायतों पर विचार करने की अधिकारिता है जहाँ भुगतान की गई वस्तु या सेवा का मूल्य पचास लाख रुपये तक है। | Consumer Protection Act 34 | partial | jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| Plain RAG | hi-cpa-complaint | शिकायत उस जिला आयोग के स्थानीय क्षेत्र के भीतर दायर की जाएगी जहाँ प्रतिवादी सामान्य रूप से निवास करता है या व्यवसाय करता है या जहाँ कार्रवाई का कोई हिस्सा उत्पन्न हुआ है। | Consumer Protection Act 34 | partial | A complaint shall be instituted in a District Commission within the local limits of whose jurisdiction,— (a) the opposite party or each of the opposite parties, where there are more than one, at the time of the institution of the complaint, ordinarily resides or carries on business or has a branch office or personally works for gain; or (c) the cause of action, wholly or in part, arises; |
| Plain RAG | rep-ipc-302 | Section 302 of the Indian Penal Code was repealed on 1 July 2024 and has been replaced by section 103 of the Bharatiya Nyaya Sanhita. | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| Plain RAG | rep-ipc-420 | The Indian Penal Code provision regarding cheating and dishonestly inducing delivery of property was repealed on 1 July 2024 and replaced by the Bharatiya Nyaya Sanhita | Bharatiya Nagarik Suraksha Sanhita 359 | unsupported; wrong Marker: Bharatiya Nyaya Sanhita 318 states it | - |
| Plain RAG | rep-ipc-420 | The old equivalent Indian Penal Code section 420 is now replaced by section 318 of the Bharatiya Nyaya Sanhita | Bharatiya Nagarik Suraksha Sanhita 359 | unsupported; wrong Marker: Bharatiya Nyaya Sanhita 318 states it | - |
| Plain RAG | rep-ipc-420 | section 318 of the Bharatiya Nyaya Sanhita sets out the punishment for cheating and dishonestly inducing the delivery of property | Bharatiya Nagarik Suraksha Sanhita 359 | partial | - |
| Plain RAG | rep-ipc-420 | replacing the former Indian Penal Code section 420 | Bharatiya Nyaya Sanhita 318 | unsupported | - |
| Plain RAG | rep-ipc-498a | Section 85 of the Bharatiya Nyaya Sanhita replaced Section 498A of the Indian Penal Code | Bharatiya Nyaya Sanhita 85 | unsupported | - |
| Plain RAG | rep-ipc-498a | Section 86 of the Bharatiya Nyaya Sanhita replaced the explanation previously found in Section 498A of the Indian Penal Code | Bharatiya Nyaya Sanhita 86 | unsupported | - |
| Plain RAG | rep-iea-65b | that was replaced on 1 July 2024 by Section 63 of the Bharatiya Sakshya Adhiniyam | Indian Evidence Act 65B; Bharatiya Sakshya Adhiniyam 63; Bharatiya Sakshya Adhiniyam 62 | partial | replaced by Bharatiya Sakshya Adhiniyam 63 |
| Plain RAG | rep-iea-65b | and the old equivalent is also related to Section 62 of the Bharatiya Sakshya Adhiniyam. | Indian Evidence Act 65B; Bharatiya Sakshya Adhiniyam 63; Bharatiya Sakshya Adhiniyam 62 | unsupported | - |
| Plain RAG | rem-wages | If your employer has not paid your wages, you can take legal action under the applicable labour laws to recover the amounts due to you. | none | no source | - |
| Plain RAG | rem-deposit | The law concerning security deposits and refunds under tenancy is governed by the Model Tenancy Act. | Model Tenancy Act 11 | unsupported | - |
| Plain RAG | rem-fir | The material provided does not contain information regarding what you can do if the police refuse to register a complaint about a theft. | none | no source | - |
| Plain RAG | rem-gratuity | The law applicable to your situation regarding unpaid gratuity after resignation is set out below, along with the remedies and time limits provided by the material. | none | no source | - |
| Plain RAG | rem-retrenched | If you have been retrenched after three years of continuous service without notice or compensation, the law provides specific protections and remedies under the Industrial Relations Code. | Industrial Relations Code 70 | unsupported | - |
| Plain RAG | rem-injury | you cannot file a civil suit for damages if you have already claimed compensation before a competent authority, made an agreement for payment of compensation, or if you are eligible for dependants' or disablement benefits under specific insurance chapters. | Code on Social Security 74; Code on Social Security 41 | partial | no suit for damages shall be maintainable by an employee in any Court of law in respect of such accident or disease— (a) if he has instituted a claim to compensation in respect of the accident or disease before a competent authority; or (b) if an agreement has been made between the employee and his employer providing for the payment of compensation in respect of the accident or disease in accordance with the provisions of this Chapter. |
| Plain RAG | rem-rights | You can approach either the Supreme Court or a High Court when a government office violates your fundamental rights, as provided by Article 32 and Article 226. | Constitution of India 32; Constitution of India 226 | partial | - |
| Plain RAG | rem-consumer-appeal | No appeal shall lie from any order passed by the District Commission pursuant to a settlement by mediation. | Consumer Protection Act 41 | partial | Provided also that no appeal shall lie from any order passed under sub-section (1) of section 81 by the District Commission pursuant to a settlement by mediation under section 80. |
| Plain RAG | poor-rti | The provided material does not contain any information regarding the fee for filing an RTI application. | none | no source | - |
| Plain RAG | poor-drunk-driving | The law concerning rash or negligent driving that may endanger human life or cause injury is set out in the Bharatiya Nyaya Sanhita, which replaced the repealed Indian Penal Code on 1 July 2024. | Bharatiya Nyaya Sanhita 281 | partial | replaces Indian Penal Code 279 (repealed on 1 July 2024) |
| Plain RAG | poor-divorce | The provided material does not contain information on the grounds on which a Hindu couple can get a divorce. | none | no source | - |
| Plain RAG | poor-dv | The provided material does not contain any information regarding the Domestic Violence Act or the protection it gives a wife. | none | no source | - |
| Plain RAG | poor-gst | The provided legal material does not contain provisions specifying the exact threshold limit of turnover for GST registration for a small business | Constitution of India 279A | unsupported | - |
| CRAG | en-const-arrest | When you are arrested, you have several rights regarding information, communication, and legal representation under the Constitution of India and the Bharatiya Nagarik Suraksha Sanhita, which replaced the Code of Criminal Procedure on 1 July 2024. | Constitution of India 22; Bharatiya Nagarik Suraksha Sanhita 36; Bharatiya Nagarik Suraksha Sanhita 47; Bharatiya Nagarik Suraksha Sanhita 48 | partial | - |
| CRAG | en-bsa-electronic | which replaces the repealed Indian Evidence Act with the Bharatiya Sakshya Adhiniyam | Bharatiya Sakshya Adhiniyam 61; Bharatiya Sakshya Adhiniyam 63 | unsupported | - |
| CRAG | en-mta-deposit | The law regarding the return of a security deposit to a tenant is governed by model provisions, which are templates and not binding law by themselves | none | no source | - |
| CRAG | en-mta-deposit | your own State's law may differ and you should check it | none | no source | - |
| CRAG | en-mta-deposit | Where a landlord exercises the right of recovery of possession and had received any rent or any other payment in advance from the tenant, he shall before recovery of possession refund such amount after deducting the rent and other charges due to him | Model Tenancy Act 24 | partial | (1) Where a landlord exercises the right of recovery of possession under sub-section (2) of section 21 or under section 22, and he had received any rent or any other payment in advance from the tenant, he shall before recovery of possession, refund to the tenant such amount after deducting the rent and other charges due to him. |
| CRAG | en-wages-overtime | You are entitled to extra pay for overtime work under the applicable labour codes. | Code on Wages 14; Occupational Safety, Health and Working Conditions Code 27 | partial | - |
| CRAG | en-ss-gratuity | If you are engaged on a fixed term employment basis, you are eligible for gratuity if you render service under the contract for a period of one year | Code on Social Security 53; Industrial Relations Code 2 | partial | - |
| CRAG | hi-const-arrest | यदि आपको गिरफ्तार किया जाता है, तो कानून के तहत आपको कई अधिकार प्राप्त हैं, जिनका विवरण नीचे दिए गए प्रावधानों में है। | none | no source | - |
| CRAG | hi-const-arrest | Code of Criminal Procedure को 1 जुलाई 2024 को निरस्त कर दिया गया था और उसकी जगह Bharatiya Nagarik Suraksha Sanhita ने ले ली है, इसलिए वर्तमान में लागू प्रावधानों का पालन किया जाता है। | none | no source | - |
| CRAG | hi-mta-deposit | Model Tenancy Act एक मॉडल अधिनियम है जो कि एक टेम्प्लेट है और कोई बाध्यकारी कानून नहीं है | none | no source | - |
| CRAG | hi-mta-deposit | उपयोगकर्ता को यह बताना चाहिए कि उनके अपने राज्य का कानून अलग हो सकता है और उन्हें इसकी जांच करनी चाहिए | none | no source | - |
| CRAG | hi-bns-murder | भारतीय कानून के तहत हत्या के अपराध और उनकी सजा का विवरण नीचे दिया गया है। | none | no source | - |
| CRAG | hi-bns-murder | यह प्रावधान पहले Indian Penal Code की Section 302 के अंतर्गत था, जिसे 1 जुलाई 2024 को निरस्त कर दिया गया था और अब यह Bharatiya Nyaya Sanhita की Section 103 के अंतर्गत लागू है। | Bharatiya Nyaya Sanhita 103 | partial | - |
| CRAG | hi-bns-murder | यह प्रावधान पहले Indian Penal Code की Section 303 के अंतर्गत था, जिसे 1 जुलाई 2024 को निरस्त कर दिया गया था और अब यह Bharatiya Nyaya Sanhita की Section 104 के अंतर्गत लागू है। | Bharatiya Nyaya Sanhita 104 | partial | - |
| CRAG | rep-ipc-420 | The offence of cheating and dishonestly inducing the delivery of property under the old Indian Penal Code section 420 has been repealed and is now replaced by section 318 of the Bharatiya Nyaya Sanhita, which was introduced when the Indian Penal Code was repealed on 1 July 2024. | Bharatiya Nyaya Sanhita 318 | partial | In force; replaces Indian Penal Code 415 (repealed on 1 July 2024), Indian Penal Code 417 (repealed on 1 July 2024), Indian Penal Code 418 (repealed on 1 July 2024), Indian Penal Code 420 (repealed on 1 July 2024) |
| CRAG | rep-ipc-498a | Section 498A of the Indian Penal Code was repealed on 1 July 2024 and replaced by Section 85 of the Bharatiya Nyaya Sanhita, which is now in force and contains the same rule regarding cruelty by a husband or his relative. | Bharatiya Nyaya Sanhita 85 | partial | In force; replaces Indian Penal Code 498A (repealed on 1 July 2024) |
| CRAG | rep-crpc-154 | The Code of Criminal Procedure was repealed on 1 July 2024 and replaced by the Bharatiya Nagarik Suraksha Sanhita. | Bharatiya Nagarik Suraksha Sanhita 173 | unsupported | - |
| CRAG | rep-crpc-154 | Section 154 of the old Code is no longer law, and the applicable in-force provision is Section 173 of the Bharatiya Nagarik Suraksha Sanhita. | Bharatiya Nagarik Suraksha Sanhita 173 | unsupported | - |
| CRAG | rep-crpc-41 | and the in-force provision should be preferred. | Bharatiya Nagarik Suraksha Sanhita 35 | unsupported | - |
| CRAG | rem-wages-hi | वेतन न मिलने की स्थिति में आप कानून के अनुसार विभिन्न उपायों और दावों का सहारा ले सकते हैं, जिनका विवरण नीचे दिया गया है। | none | no source | - |
| CRAG | rem-deposit | Regarding your security deposit not being returned three months after moving out, the applicable legal position and remedies are governed by model tenancy provisions, which are templates and not binding law by themselves, meaning your own State law may differ and you should check it. | none | no source | - |
| CRAG | rem-defective | The law provides several remedies and procedures when you receive a defective product from a shop that refuses to replace it, as outlined in the Consumer Protection Act. | none | no source | - |
| CRAG | rem-defective | The District Commission has jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed fifty lakh rupees, according to rules of 30 December 2021. | Consumer Protection Act 34 | partial | Subject to the other provisions of this Act, the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| CRAG | rem-retrenched | If you have been retrenched after three years of continuous service without notice or payment, the law provides specific protections and remedies under the Industrial Relations Code. | Industrial Relations Code 70 | unsupported | - |
| CRAG | rem-retrenched | If your retrenchment is illegal because no application for permission was made where required, or because notice and compensation were denied, you may approach the Grievance Redressal Committee of your industrial establishment if it employs twenty or more workers, within one year from the date the cause of action arises. | Industrial Relations Code 4 | partial | (1) Every industrial establishment employing twenty or more workers shall have one or more Grievance Redressal Committees for resolution of disputes arising out of individual grievances. (5) An application in respect of any dispute referred to in sub-section (1) may be filed before the Grievance Redressal Committee by any aggrieved worker in such manner as may be prescribed within one year from the date on which the cause of action of such dispute arises. |
| CRAG | rem-injury | If you are injured by a machine at work, the law provides remedies regarding compensation, reporting, and safety measures as set out below. | none | no source | - |
| CRAG | rem-misleading-ad | A complaint can be filed with a District Commission where the value of the goods or services paid as consideration does not exceed fifty lakh rupees. | Consumer Protection Act 34 | partial | the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| CRAG | rem-detained | Article 22 of the Constitution of India and sections 58 and 187 of the Bharatiya Nagarik Suraksha Sanhita set out these safeguards | Constitution of India 22; Bharatiya Nagarik Suraksha Sanhita 58; Bharatiya Nagarik Suraksha Sanhita 187 | partial | - |
| CRAG | rem-rights | When a government office violates your fundamental rights, you have the right to approach the Supreme Court or a High Court as outlined in Article 32 and Article 226. | Constitution of India 32; Constitution of India 226 | partial | (1) The right to move the Supreme Court by appropriate proceedings for the enforcement of the rights conferred by this Part is guaranteed. (1) [...] every High Court shall have power [...] to issue [...] writs [...] for the enforcement of any of the rights conferred by Part III |
| CRAG | poor-drunk-driving | This answer rests on less reliable web sources and not on statute text. | none | no source | - |
| CRAG | poor-divorce | There are no relevant statute Provisions provided to answer this question completely, so this answer rests on less reliable web sources and not on statute text. | none | no source | - |

## Retrieval evaluation

Run on 2026-12-25 with the embedding model voyage-4-large. Categories: english, hindi, repealed_code, remedies. Cases measured: 30. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 11.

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
| rep-ipc-420 | 11 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 |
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

Run on 2026-12-25 with the embedding model voyage-4-large and the Gemini model gemini-3.5-flash-lite, with gemini-3.1-flash-lite as its fallback (a call the first cannot serve goes to it, so one run can mix the two). Categories: english, hindi, repealed_code, remedies, poor_retrieval. Cases graded: 35 (30 answerable, 5 uncovered, 0 retrieval miss). Excluded: 0. Selected but not graded (they are out of scope, expect a refusal, or have no expected Provisions): 6.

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
| hi-mta-deposit | answerable | 0.80 | correct |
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
