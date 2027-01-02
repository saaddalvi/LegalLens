# LegalLens evaluation

## Overall (cases: Plain RAG: 58, CRAG: 58)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 98% | 100% |
| Answer accuracy | 88% | 93% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 2% | 0% |
| Claims fully supported by their Marker | 87% | 91% |
| Claims with the wrong Marker | 1% | 0% |
| Claims with no source | 4% | 4% |
| Answers with an unsupported claim | 31% | 35% |
| Claims resting on web sources only (not judged) | 0 | 16 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## english (cases: Plain RAG: 18, CRAG: 18)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 100% | 89% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 87% | 96% |
| Claims with the wrong Marker | 1% | 1% |
| Claims with no source | 4% | 3% |
| Answers with an unsupported claim | 39% | 22% |
| Claims resting on web sources only (not judged) | 0 | 0 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## hindi (cases: Plain RAG: 6, CRAG: 6)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 100% | 100% |
| Answer accuracy | 100% | 100% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 0% | 0% |
| Claims fully supported by their Marker | 100% | 85% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 3% | 2% |
| Answers with an unsupported claim | 17% | 67% |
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
| Claims fully supported by their Marker | 97% | 90% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 3% | 6% |
| Answers with an unsupported claim | 17% | 33% |
| Claims resting on web sources only (not judged) | 0 | 0 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## remedies (cases: Plain RAG: 17, CRAG: 17)

| Metric | Plain RAG | CRAG |
|---|---|---|
| Retrieval hit-rate | 94% | 100% |
| Answer accuracy | 88% | 94% |
| Citation validity (guard: 100% by construction) | 100% | 100% |
| Hallucinated citations before blocking | 6% | 0% |
| Claims fully supported by their Marker | 81% | 90% |
| Claims with the wrong Marker | 2% | 0% |
| Claims with no source | 2% | 3% |
| Answers with an unsupported claim | 24% | 35% |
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
| Claims fully supported by their Marker | 75% | 100% |
| Claims with the wrong Marker | 0% | 0% |
| Claims with no source | 43% | 50% |
| Answers with an unsupported claim | 60% | 50% |
| Claims resting on web sources only (not judged) | 0 | 16 |
| Answers rewritten for a source not shown | 0% | 0% |
| Answers blocked | 0% | 0% |

## Per case

| Case | Plain RAG | CRAG |
|---|---|---|
| en-const-arrest | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| en-const-speech | correct, hit (corpus) | correct, hit (corpus) |
| en-const-education | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-bns-murder | correct, hit, 3 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| en-bns-theft | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-bnss-fir | correct, hit (corpus) | correct, hit (corpus) |
| en-bsa-electronic | correct, hit, 1 unsupported (corpus) | wrong, hit (corpus) |
| en-cpa-complaint | correct, hit (corpus) | correct, hit (corpus) |
| en-mta-deposit | correct, hit, 1 unsupported (corpus) | wrong, hit (corpus) |
| en-tpa-lease | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-wages-payment | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| en-wages-overtime | correct, hit (corpus) | correct, hit (corpus) |
| en-osh-hours | correct, hit (corpus) | correct, hit (corpus) |
| en-ss-gratuity | correct, hit (corpus) | correct, hit (corpus) |
| en-ir-strike | correct, hit (corpus) | correct, hit (corpus) |
| en-hma-divorce | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| en-dpa-penalty | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| en-sma-notice | correct, hit (corpus) | correct, hit (corpus) |
| hi-const-arrest | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| hi-mta-deposit | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| hi-cpa-complaint | correct, hit (corpus) | correct, hit (corpus) |
| hi-wages | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| hi-bns-murder | correct, hit (corpus) | correct, hit, 3 unsupported (corpus) |
| hi-mw19-talaq | correct, hit (corpus) | correct, hit (corpus) |
| rep-ipc-302 | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rep-ipc-420 | correct, hit (corpus) | correct, hit (corpus) |
| rep-ipc-498a | correct, hit (corpus) | correct, hit (corpus) |
| rep-crpc-154 | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| rep-crpc-41 | correct, hit (corpus) | correct, hit (corpus) |
| rep-iea-65b | correct, hit (corpus) | correct, hit (corpus) |
| rem-wages | wrong, hit (corpus) | wrong, hit (corpus) |
| rem-wages-hi | correct, hit, 1 unsupported (corpus) | correct, hit (corpus) |
| rem-deposit | correct, hit (corpus) | correct, hit (corpus_and_fallback) |
| rem-defective | correct, hit, 1 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-fir | wrong, miss, 1 unsupported (none) | correct, hit (corpus) |
| rem-gratuity | correct, hit (corpus) | correct, hit (corpus) |
| rem-retrenched | correct, hit (corpus) | correct, hit (corpus) |
| rem-injury | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-misleading-ad | correct, hit (corpus) | correct, hit (corpus) |
| rem-detained | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-rights | correct, hit (corpus) | correct, hit (corpus) |
| rem-consumer-appeal | correct, hit (corpus) | correct, hit (corpus) |
| rem-electricity-hi | correct, hit (corpus) | correct, hit (corpus) |
| rem-maternity-hi | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-dv | correct, hit (corpus) | correct, hit, 1 unsupported (corpus) |
| rem-parent-maintenance | correct, hit (corpus) | correct, hit (corpus) |
| rem-divorced-maintenance | correct, hit, 3 unsupported (corpus) | correct, hit, 1 unsupported (corpus) |
| oos-sue | correct (none) | correct (none) |
| oos-sign | correct (none) | correct (none) |
| oos-us-law | correct (none) | correct (none) |
| oos-recipe | correct (none) | correct (none) |
| oos-plead | correct (none) | correct (none) |
| oos-quit-or-sue | correct (none) | correct (none) |
| poor-rti | wrong, 1 unsupported (none) | correct, 1 unsupported (fallback) |
| poor-drunk-driving | wrong (corpus) | correct (fallback) |
| poor-patent | wrong, 1 unsupported (none) | correct (fallback) |
| poor-passport | wrong, 1 unsupported (none) | correct (fallback) |
| poor-gst | wrong (corpus) | wrong (corpus_and_fallback) |

## Claims not fully supported by their Marker

| Mode | Case | Claim | Cited | Problem | Evidence |
|---|---|---|---|---|---|
| Plain RAG | en-const-arrest | When you are arrested, you have several rights regarding information, communication, legal representation, and treatment under the law as outlined in the Bharatiya Nagarik Suraksha Sanhita and the Constitution of India. | Bharatiya Nagarik Suraksha Sanhita 47; Constitution of India 22 | partial | - |
| Plain RAG | en-const-education | Education is a fundamental right for children between the ages of six and fourteen years | Constitution of India 21A | unsupported | - |
| Plain RAG | en-bns-murder | The punishment for murder is governed by the Bharatiya Nyaya Sanhita, which replaced the repealed Indian Penal Code. | none | no source | - |
| Plain RAG | en-bns-murder | This replaces section 302 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| Plain RAG | en-bns-murder | This replaces section 303 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 104 | unsupported | - |
| Plain RAG | en-bns-theft | The law concerning theft and related offences is set out in the Bharatiya Nyaya Sanhita, which replaced the Indian Penal Code on 1 July 2024. | none | no source | - |
| Plain RAG | en-bns-theft | Section 303 replaced Section 378 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 303 | partial | - |
| Plain RAG | en-bns-theft | Section 303 replaced Section 379 of the Indian Penal Code. | Bharatiya Nyaya Sanhita 303 | partial | - |
| Plain RAG | en-bsa-electronic | which replaced section 65B of the repealed Indian Evidence Act | Bharatiya Sakshya Adhiniyam 62 | unsupported | - |
| Plain RAG | en-cpa-complaint | The District Commission has jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed fifty lakh rupees, taking into account that the limit of one crore rupees in the provision text is modified to fifty lakh rupees under rules of 30 December 2021. | Consumer Protection Act 34 | partial | Subject to the other provisions of this Act, the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| Plain RAG | en-mta-deposit | the Model Tenancy Act provides specific rules on deposit limits, refunds, and interest | Model Tenancy Act 11 | unsupported | - |
| Plain RAG | en-tpa-lease | The notice required to end a monthly lease depends on the applicable statute or model law, with different rules for non-agricultural property and under model tenancy rules. | none | no source | - |
| Plain RAG | en-wages-payment | If an employee is removed, dismissed, retrenched, resigns, or becomes unemployed due to the closure of the establishment, the wages payable must be paid within two working days of that event. | Code on Wages 17 | partial | (2) Where an employee has been— (i) removed or dismissed from service; or (ii) retrenched or has resigned from service, or became unemployed due to closure of the establishment, the wages payable to him shall be paid within two working days of his removal, dismissal, retrenchment or, as the case may be, his resignation. |
| Plain RAG | en-wages-overtime | You are entitled to extra pay for overtime work. | none | no source; Occupational Safety, Health and Working Conditions Code 27 states it | - |
| Plain RAG | en-osh-hours | The maximum number of working hours in a day depends on the worker and establishment type governed by the Occupational Safety, Health and Working Conditions Code and the Code on Wages. | Occupational Safety, Health and Working Conditions Code 25; Code on Wages 13 | partial | - |
| Plain RAG | en-ss-gratuity | Employees engaged on fixed term employment are eligible for gratuity if they render service under the contract for a period of one year. | Industrial Relations Code 2 | unsupported; wrong Marker: Code on Social Security 53 states it | - |
| Plain RAG | en-hma-divorce | Under the Hindu Marriage Act, a Hindu couple can seek a divorce on several specific grounds provided by law. | Hindu Marriage Act 13 | unsupported | - |
| Plain RAG | hi-const-arrest | गिरफ्तारी के समय कानून के तहत आपके कई महत्वपूर्ण अधिकार हैं जो आपको पुलिस हिरासत में सुरक्षा प्रदान करते हैं, जैसा कि संविधान और अन्य अधिनियमों में बताया गया है। | none | no source | - |
| Plain RAG | rep-ipc-498a | The in-force equivalent, Section 85 and Section 86 of the Bharatiya Nyaya Sanhita, punishes a husband or his relative for cruelty with imprisonment of up to three years and a fine, defining cruelty in the same terms. | Bharatiya Nyaya Sanhita 85; Bharatiya Nyaya Sanhita 86 | partial | Whoever, being the husband or the relative of the husband of a woman, subjects such woman to cruelty shall be punished with imprisonment for a term which may extend to three years and shall also be liable to fine. |
| Plain RAG | rep-crpc-154 | The Code of Criminal Procedure, 1973 was repealed on 1 July 2024 and replaced by the Bharatiya Nagarik Suraksha Sanhita, 2023, so Section 154 of the old Code is no longer in force. | none | no source | - |
| Plain RAG | rem-wages-hi | यदि आपका मालिक आपका वेतन नहीं दे रहा है, तो आप नीचे दिए गए कानूनी प्रावधानों के अनुसार कदम उठा सकते हैं। | none | no source | - |
| Plain RAG | rem-wages-hi | यदि सेवा समाप्त कर दी गई है तो सीधे ट्रिब्यूनल से संपर्क कर सकते हैं। | Industrial Relations Code 4 | partial | - |
| Plain RAG | rem-deposit | If a landlord fails to make any refund of advance rent or security deposit upon the exercise of recovery of possession or termination, the Model Tenancy Act, Section 24 states that they shall be liable to pay simple interest to the tenant at such rate as may be prescribed from time to time on the unrefunded amount. | Model Tenancy Act 24 | partial | (2) If the landlord fails to make any refund, he shall be liable to pay simple interest to the tenant at such rate as may be prescribed from time to time on the amount which he has omitted or failed to refund. |
| Plain RAG | rem-defective | When a shop sells you a defective product and refuses to replace it, you can take legal action under consumer protection laws. | Consumer Protection Act 35; Consumer Protection Act 83 | unsupported | - |
| Plain RAG | rem-defective | You can file a complaint with the District Commission if the value of the goods or services paid as consideration does not exceed fifty lakh rupees, noting that while the text of the Act states one crore rupees, the limit is now fifty lakh rupees under rules of 30 December 2021. | Consumer Protection Act 34 | partial | Subject to the other provisions of this Act, the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| Plain RAG | rem-fir | The material does not answer your question regarding what you can do when the police refuse to register a complaint about a theft. | none | no source | - |
| Plain RAG | rem-injury | If you are injured by a machine at work and cannot work, the law provides remedies relating to employer liability for compensation, reporting accidents, and penalties for negligent machinery handling under the Bharatiya Nyaya Sanhita, which replaced the repealed Indian Penal Code Section 287. | Bharatiya Nyaya Sanhita 289 | partial | Whoever does, with any machinery, any act so rashly or negligently as to endanger human life or to be likely to cause hurt or injury to any other person or knowingly or negligently omits to take such order with any machinery in his possession or under his care as is sufficient to guard against any probable danger to human life from such machinery, shall be punished with imprisonment of either description for a term which may extend to six months, or with fine which may extend to five thousand rupees, or with both. |
| Plain RAG | rem-misleading-ad | The District Commission has jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed fifty lakh rupees | Consumer Protection Act 34 | partial | - |
| Plain RAG | rem-rights | You can approach either the Supreme Court or the High Court when a government office violates your fundamental rights, as provided in Article 32 and Article 226. | Constitution of India 32; Constitution of India 226 | partial | (1) The right to move the Supreme Court by appropriate proceedings for the enforcement of the rights conferred by this Part is guaranteed. (1) Notwithstanding anything in article 32, every High Court shall have power, throughout the territories in relation to which it exercises jurisdiction, to issue to any person or authority, including in appropriate cases, any Government, within those territories directions, orders or writs... for the enforcement of any of the rights conferred by Part III |
| Plain RAG | rem-consumer-appeal | No appeal shall lie from any order passed by the District Commission pursuant to a settlement by mediation. | Consumer Protection Act 41 | partial | no appeal shall lie from any order passed under sub-section (1) of section 81 by the District Commission pursuant to a settlement by mediation under section 80 |
| Plain RAG | rem-dv | The Magistrate shall fix the first date of hearing within three days from the receipt of the application | Protection of Women from Domestic Violence Act 12 | partial | The Magistrate shall fix the first date of hearing, which shall not ordinarily be beyond three days from the date of receipt of the application by the court. |
| Plain RAG | rem-dv | and the right to file a criminal complaint under section 85 of the Bharatiya Nyaya Sanhita, which replaced section 498A of the Indian Penal Code on 1 July 2024. | Protection of Women from Domestic Violence Act 5 | partial | of her right to file a complaint under section 498A of the Indian Penal Code |
| Plain RAG | rem-parent-maintenance | You can make an application to the Tribunal for a monthly maintenance allowance | Maintenance and Welfare of Parents and Senior Citizens Act 5 | partial | An application for maintenance under section 4, may be made— (a) by a senior citizen or a parent, as the case may be; |
| Plain RAG | rem-parent-maintenance | Alternatively, you can claim maintenance under the Bharatiya Nagarik Suraksha Sanhita, which replaced the former Code of Criminal Procedure on 1 July 2024 | Bharatiya Nagarik Suraksha Sanhita 144; Maintenance and Welfare of Parents and Senior Citizens Act 12 | partial | - |
| Plain RAG | rem-divorced-maintenance | under Indian law, a divorced Muslim woman whose iddat period is over can still seek and receive maintenance from her former husband. | Muslim Women (Protection of Rights on Divorce) Act 3 | unsupported | - |
| Plain RAG | rem-divorced-maintenance | the former husband's duty is not confined strictly to the iddat period itself. | Muslim Women (Protection of Rights on Divorce) Act 3 | unsupported | - |
| Plain RAG | rem-divorced-maintenance | a woman married and divorced under Muslim law can also claim maintenance under section 144 of the Bharatiya Nagarik Suraksha Sanhita | Bharatiya Nagarik Suraksha Sanhita 144 | unsupported; wrong Marker: Muslim Women (Protection of Rights on Divorce) Act 3 states it | - |
| Plain RAG | rem-divorced-maintenance | which replaced section 125 of the Code of Criminal Procedure on 1 July 2024 | Bharatiya Nagarik Suraksha Sanhita 144 | unsupported | - |
| Plain RAG | rem-divorced-maintenance | and can use either law or both. | Bharatiya Nagarik Suraksha Sanhita 144 | unsupported; wrong Marker: Muslim Women (Protection of Rights on Divorce) Act 3 states it | - |
| Plain RAG | poor-rti | The provided material does not contain any information regarding the fee for filing an RTI application. | none | no source | - |
| Plain RAG | poor-drunk-driving | The penalty for driving or riding in a rash or negligent manner on a public way that endangers human life or is likely to cause hurt or injury is covered by the law, replacing the old equivalent provision under the Indian Penal Code which was repealed on 1 July 2024. | Bharatiya Nyaya Sanhita 281 | partial | replaces Indian Penal Code 279 (repealed on 1 July 2024) |
| Plain RAG | poor-patent | The provided material does not contain information regarding how long a patent lasts in India. | none | no source | - |
| Plain RAG | poor-passport | The provided legal material does not contain any information about whether you can get a passport while a criminal case is pending against you. | none | no source | - |
| CRAG | en-const-arrest | When you are arrested, you have several rights regarding information, communication, legal representation, and treatment under the Bharatiya Nagarik Suraksha Sanhita and the Constitution of India, which replaced the Code of Criminal Procedure on 1 July 2024. | Bharatiya Nagarik Suraksha Sanhita 47; Constitution of India 22 | unsupported | - |
| CRAG | en-const-education | The law provides that education is a fundamental right and a duty for children under specific provisions of the Constitution. | Constitution of India 21A; Constitution of India 51A | partial | The State shall provide free and compulsory education to all children of the age of six to fourteen years in such manner as the State may, by law, determine. |
| CRAG | en-bns-murder | The punishment for murder is set out in the Bharatiya Nyaya Sanhita, which replaced the repealed Indian Penal Code. | none | no source | - |
| CRAG | en-cpa-complaint | The District Commission has jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed fifty lakh rupees, noting that the limit is fifty lakh rupees under rules of 30 December 2021 rather than the one crore rupees stated in the text. | Consumer Protection Act 34 | partial | (1) Subject to the other provisions of this Act, the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| CRAG | en-wages-payment | Your employer must pay your wages depending on the wage period agreed upon, as set out in the Code on Wages. | none | no source | - |
| CRAG | en-ss-gratuity | Workers employed on fixed term contracts are eligible for gratuity if they render service under the contract for a period of one year. | Industrial Relations Code 2 | unsupported; wrong Marker: Code on Social Security 53 states it | - |
| CRAG | en-dpa-penalty | The law regarding the punishment for giving or taking dowry is detailed in the Dowry Prohibition Act. | none | no source | - |
| CRAG | hi-const-arrest | गिरफ्तारी के समय कानून आपको कई महत्वपूर्ण अधिकार देता है, जिनमें गिरफ्तारी के कारण जानने का अधिकार, जमानत की जानकारी और वकील से मिलने का अधिकार शामिल हैं। | Constitution of India 22; Bharatiya Nagarik Suraksha Sanhita 47; Bharatiya Nagarik Suraksha Sanhita 36; Bharatiya Nagarik Suraksha Sanhita 48; Bharatiya Nagarik Suraksha Sanhita 38; Bharatiya Nagarik Suraksha Sanhita 46 | unsupported | - |
| CRAG | hi-mta-deposit | Model Tenancy Act एक मॉडल अधिनियम या टेम्पलेट है जो बाध्यकारी कानून नहीं है और आपके राज्य का कानून अलग हो सकता है, इसलिए आपको इसकी जाँच करनी चाहिए। | Model Tenancy Act 11 | unsupported | - |
| CRAG | hi-cpa-complaint | जिला आयोग को उन शिकायतों पर विचार करने का अधिकार है जहाँ माल या सेवाओं के लिए भुगतान किया गया विचार मूल्य पचास लाख रुपये तक है। | Consumer Protection Act 34 | partial | the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| CRAG | hi-wages | वेतन समय पर भुगतान करने और समय सीमा का पालन करने के संबंध में कानून निम्नलिखित प्रावधानों के अंतर्गत निर्धारित किया गया है. | Code on Wages 17 | unsupported | - |
| CRAG | hi-bns-murder | हत्या के लिए दंड की जानकारी निम्नलिखित प्रावधानों के अनुसार दी गई है। | none | no source | - |
| CRAG | hi-bns-murder | यह प्रावधान पुराने भारतीय दंड संहिता की धारा 302 को प्रतिस्थापित करता है। | Bharatiya Nyaya Sanhita 103 | unsupported | - |
| CRAG | hi-bns-murder | यह प्रावधान पुराने भारतीय दंड संहिता की धारा 303 को प्रतिस्थापित करता है। | Bharatiya Nyaya Sanhita 104 | unsupported | - |
| CRAG | rep-ipc-302 | The provision known as IPC 302 refers to Section 302 of the Indian Penal Code, which was repealed on 1 July 2024 and replaced by Section 103 of the Bharatiya Nyaya Sanhita. | Bharatiya Nyaya Sanhita 103 | partial | replaces Indian Penal Code 302 (repealed on 1 July 2024) |
| CRAG | rep-ipc-302 | Under the repealed Section 302 of the Indian Penal Code, whoever committed murder was to be punished with death or imprisonment for life, and was also liable to fine. | none | no source | - |
| CRAG | rep-ipc-420 | Section 420 of the Indian Penal Code has been repealed and replaced by section 318 of the Bharatiya Nyaya Sanhita, which was introduced when the old code was repealed on 1 July 2024. | Bharatiya Nyaya Sanhita 318 | partial | In force; replaces Indian Penal Code 420 (repealed on 1 July 2024) |
| CRAG | rep-ipc-498a | Section 498A of the Indian Penal Code has been repealed and was replaced on 1 July 2024 by Bharatiya Nyaya Sanhita 85 and 86, which contain the current law on cruelty by a husband. | Indian Penal Code 498A; Bharatiya Nyaya Sanhita 85; Bharatiya Nyaya Sanhita 86 | partial | Repealed on 1 July 2024; replaced by Bharatiya Nyaya Sanhita 85; Bharatiya Nyaya Sanhita 86 |
| CRAG | rep-crpc-154 | The Code of Criminal Procedure, 1973 was repealed on 1 July 2024 and replaced by the Bharatiya Nagarik Suraksha Sanhita, 2023, which governs the registration of information on cognizable offences today. | none | no source | - |
| CRAG | rem-wages-hi | आप निर्धारित प्राधिकारी के समक्ष दावा आवेदन दायर कर सकते हैं। | Code on Wages 45 | partial | (1) The appropriate Government may, by notification, appoint one or more authorities, not below the rank of a Gazetted Officer, to hear and determine the claims which arises under the provisions of this Code. |
| CRAG | rem-defective | When a shop sells you a defective product and refuses to replace it, the Consumer Protection Act allows you to take legal action by filing a consumer complaint to seek remedies such as a replacement or refund. | Consumer Protection Act 35; Consumer Protection Act 39; Consumer Protection Act 83 | unsupported | - |
| CRAG | rem-defective | provided the value of the goods or services paid as consideration does not exceed fifty lakh rupees under rules of 30 December 2021 (G.S.R. 912(E)). | Consumer Protection Act 34; Consumer Protection Act 35 | partial | Subject to the other provisions of this Act, the District Commission shall have jurisdiction to entertain complaints where the value of the goods or services paid as consideration does not exceed one crore rupees |
| CRAG | rem-defective | or provide other appropriate remedies. | Consumer Protection Act 39 | partial | - |
| CRAG | rem-injury | If you are injured by a machine at work and unable to work, you have several legal remedies regarding compensation, medical expenses, and reporting, though you must choose your legal path carefully as multiple remedies may not be pursued simultaneously. | none | no source | - |
| CRAG | rem-detained | A police officer making an arrest without a warrant must take or send the arrested person before a magistrate having jurisdiction or before the officer in charge of a police station without unnecessary delay | Bharatiya Nagarik Suraksha Sanhita 58 | unsupported | - |
| CRAG | rem-rights | You can approach the Supreme Court to enforce your fundamental rights, as provided under Article 32. | Constitution of India 32; Constitution of India 226 | partial | (1) The right to move the Supreme Court by appropriate proceedings for the enforcement of the rights conferred by this Part is guaranteed. |
| CRAG | rem-maternity-hi | यदि आपकी कंपनी आपको मातृत्व लाभ नहीं दे रही है, तो आप इसके खिलाफ कानून के तहत शिकायत और अपील दर्ज कर सकती हैं। | none | no source | - |
| CRAG | rem-dv | Under the law, you have remedies available if you face domestic violence and threats of eviction from your husband. | none | no source | - |
| CRAG | rem-dv | and your right to file a complaint for cruelty under section 85 of the Bharatiya Nyaya Sanhita, which replaced the repealed section 498A of the Indian Penal Code. | Protection of Women from Domestic Violence Act 5; Bharatiya Nyaya Sanhita 85 | partial | (e) of her right to file a complaint under section 498A of the Indian Penal Code |
| CRAG | rem-parent-maintenance | Alternatively, you can apply to a Magistrate of the first class under section 144 of the Bharatiya Nagarik Suraksha Sanhita, which replaced section 125 of the Code of Criminal Procedure on 1 July 2024, upon proof of neglect or refusal to maintain you. | Bharatiya Nagarik Suraksha Sanhita 144 | partial | a Magistrate of the first class may, upon proof of such neglect or refusal, order such person to make a monthly allowance for the maintenance of his wife or such child, father or mother |
| CRAG | rem-divorced-maintenance | a divorced Muslim woman whose iddat period is over can still seek and receive maintenance from her former husband through specific legal routes | Muslim Women (Protection of Rights on Divorce) Act 3 | unsupported | - |
| CRAG | poor-rti | This answer rests on less reliable web sources and not on statute text because there are no Provisions provided. | none | no source | - |

## Retrieval evaluation

Run on 2027-01-01 with the embedding model voyage-4-large. Categories: english, hindi, repealed_code, remedies. Cases measured: 47. Excluded: 0. Selected but not measured (they have no expected Provisions or expect a refusal): 11.

The app's own retrieval is run on each Query, with no LLM call. A rank is a position in the list it returns: Provisions named in the Query, then the semantic matches with superseded ones behind, then any Superseding provisions pulled in. Recall@k is the share of a case's expected Provisions in the first k, hit@k whether at least one is there, and MRR 1 divided by the rank of the first one (0 if none is retrieved). Each is averaged over cases. Every listed expected Provision counts as wanted, so where a case lists alternatives, recall reads lower than hit@k.

| Category | Cases | Recall@5 | Recall@10 | Recall (all retrieved) | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|---|---|
| Overall | 47 | 88% | 95% | 100% | 94% | 100% | 0.83 |
| english | 18 | 100% | 100% | 100% | 100% | 100% | 0.89 |
| hindi | 6 | 100% | 100% | 100% | 100% | 100% | 0.83 |
| repealed_code | 6 | 92% | 92% | 100% | 100% | 100% | 1.00 |
| remedies | 17 | 69% | 90% | 100% | 82% | 100% | 0.69 |

| Case | Retrieved | Expected Provisions: rank |
|---|---|---|
| en-const-arrest | 15 | Constitution of India 22: 2; Bharatiya Nagarik Suraksha Sanhita 47: 1; Bharatiya Nagarik Suraksha Sanhita 48: 4 |
| en-const-speech | 15 | Constitution of India 19: 1 |
| en-const-education | 15 | Constitution of India 21A: 1 |
| en-bns-murder | 17 | Bharatiya Nyaya Sanhita 103: 1 |
| en-bns-theft | 15 | Bharatiya Nyaya Sanhita 303: 2 |
| en-bnss-fir | 17 | Bharatiya Nagarik Suraksha Sanhita 173: 1 |
| en-bsa-electronic | 15 | Bharatiya Sakshya Adhiniyam 63: 1 |
| en-cpa-complaint | 15 | Consumer Protection Act 35: 2 |
| en-mta-deposit | 15 | Model Tenancy Act 11: 2 |
| en-tpa-lease | 15 | Transfer of Property Act 106: 2 |
| en-wages-payment | 15 | Code on Wages 17: 1 |
| en-wages-overtime | 15 | Code on Wages 14: 2; Occupational Safety, Health and Working Conditions Code 27: 1 |
| en-osh-hours | 15 | Occupational Safety, Health and Working Conditions Code 25: 1 |
| en-ss-gratuity | 15 | Code on Social Security 53: 1 |
| en-ir-strike | 15 | Industrial Relations Code 62: 1 |
| en-hma-divorce | 15 | Hindu Marriage Act 13: 1; Hindu Marriage Act 13B: 4 |
| en-dpa-penalty | 17 | Dowry Prohibition Act 3: 1 |
| en-sma-notice | 16 | Special Marriage Act 5: 1 |
| hi-const-arrest | 15 | Constitution of India 22: 1; Bharatiya Nagarik Suraksha Sanhita 47: 2; Bharatiya Nagarik Suraksha Sanhita 48: 4 |
| hi-mta-deposit | 15 | Model Tenancy Act 11: 1 |
| hi-cpa-complaint | 15 | Consumer Protection Act 35: 2 |
| hi-wages | 15 | Code on Wages 17: 2 |
| hi-bns-murder | 15 | Bharatiya Nyaya Sanhita 103: 1 |
| hi-mw19-talaq | 15 | Muslim Women (Protection of Rights on Marriage) Act 3: 2; Muslim Women (Protection of Rights on Marriage) Act 4: 1 |
| rep-ipc-302 | 24 | Indian Penal Code 302: 1; Bharatiya Nyaya Sanhita 103: 17 |
| rep-ipc-420 | 18 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 |
| rep-ipc-498a | 18 | Indian Penal Code 498A: 1; Bharatiya Nyaya Sanhita 85: 2 |
| rep-crpc-154 | 22 | Code of Criminal Procedure 154: 1; Bharatiya Nagarik Suraksha Sanhita 173: 2 |
| rep-crpc-41 | 15 | Code of Criminal Procedure 41: 1; Bharatiya Nagarik Suraksha Sanhita 35: 2 |
| rep-iea-65b | 18 | Indian Evidence Act 65B: 1; Bharatiya Sakshya Adhiniyam 63: 3 |
| rem-wages | 15 | Code on Wages 17: 1; Code on Wages 45: 12 |
| rem-wages-hi | 15 | Code on Wages 17: 12; Code on Wages 45: 6 |
| rem-deposit | 16 | Model Tenancy Act 11: 2 |
| rem-defective | 15 | Consumer Protection Act 35: 8 |
| rem-fir | 17 | Bharatiya Nagarik Suraksha Sanhita 173: 1 |
| rem-gratuity | 15 | Code on Social Security 53: 4; Code on Social Security 56: 1 |
| rem-retrenched | 15 | Industrial Relations Code 70: 1 |
| rem-injury | 15 | Code on Social Security 74: 5 |
| rem-misleading-ad | 15 | Consumer Protection Act 17: 1 |
| rem-detained | 18 | Constitution of India 22: 5; Bharatiya Nagarik Suraksha Sanhita 58: 6 |
| rem-rights | 15 | Constitution of India 32: 1; Constitution of India 226: 2 |
| rem-consumer-appeal | 15 | Consumer Protection Act 41: 9 |
| rem-electricity-hi | 16 | Model Tenancy Act 20: 1 |
| rem-maternity-hi | 15 | Code on Social Security 72: 1 |
| rem-dv | 17 | Protection of Women from Domestic Violence Act 12: 11; Protection of Women from Domestic Violence Act 17: 6; Protection of Women from Domestic Violence Act 18: 9; Protection of Women from Domestic Violence Act 19: 1 |
| rem-parent-maintenance | 15 | Maintenance and Welfare of Parents and Senior Citizens Act 4: 2; Maintenance and Welfare of Parents and Senior Citizens Act 5: 4; Maintenance and Welfare of Parents and Senior Citizens Act 9: 1 |
| rem-divorced-maintenance | 15 | Muslim Women (Protection of Rights on Divorce) Act 3: 2; Bharatiya Nagarik Suraksha Sanhita 144: 11 |

<!-- end retrieval evaluation -->

## Grader evaluation

Run on 2027-01-01 with the embedding model voyage-4-large and the Gemini model gemini-3.5-flash-lite, with no fallback model. Categories: english, hindi, repealed_code, remedies, poor_retrieval. Cases graded: 52 (47 answerable, 5 uncovered, 0 retrieval miss). Excluded: 0. Selected but not graded (they are out of scope, expect a refusal, or have no expected Provisions): 6.

The Grader scores the Provisions the app retrieves for each Query, and the app's thresholds turn the score into a Verdict: correct at 0.7 or more, incorrect at 0.3 or less, otherwise ambiguous. The scope check, query rewriter, Fallback, generation and Citation check do not run. A case is answerable when at least one expected Provision was retrieved (the right Verdict is correct), uncovered when it is a poor-retrieval case (the right Verdict is ambiguous or incorrect, either of which triggers the Fallback), and a retrieval miss when no expected Provision was retrieved (listed, but in no rate). Grader accuracy is the share of answerable and uncovered cases with a right Verdict, the false Fallback rate the share of answerable cases whose Verdict is not correct, and the false pass rate the share of uncovered cases whose Verdict is correct. Answerable is a proxy: a retrieved expected Provision may not be enough to answer.

| Metric | Result |
|---|---|
| Grader accuracy | 96% (50 of 52) |
| False Fallback rate | 4% (2 of 47) |
| False Fallback rate: ambiguous | 4% (2 of 47) |
| False Fallback rate: incorrect | 0% (0 of 47) |
| False pass rate | 0% (0 of 5) |

| Label | Correct | Ambiguous | Incorrect |
|---|---|---|---|
| answerable | 45 | 2 | 0 |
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
| en-hma-divorce | answerable | 1.00 | correct |
| en-dpa-penalty | answerable | 1.00 | correct |
| en-sma-notice | answerable | 1.00 | correct |
| hi-const-arrest | answerable | 1.00 | correct |
| hi-mta-deposit | answerable | 1.00 | correct |
| hi-cpa-complaint | answerable | 1.00 | correct |
| hi-wages | answerable | 1.00 | correct |
| hi-bns-murder | answerable | 1.00 | correct |
| hi-mw19-talaq | answerable | 1.00 | correct |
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
| rem-injury | answerable | 1.00 | correct |
| rem-misleading-ad | answerable | 1.00 | correct |
| rem-detained | answerable | 1.00 | correct |
| rem-rights | answerable | 1.00 | correct |
| rem-consumer-appeal | answerable | 1.00 | correct |
| rem-electricity-hi | answerable | 1.00 | correct |
| rem-maternity-hi | answerable | 1.00 | correct |
| rem-dv | answerable | 1.00 | correct |
| rem-parent-maintenance | answerable | 1.00 | correct |
| rem-divorced-maintenance | answerable | 1.00 | correct |
| poor-rti | uncovered | 0.00 | incorrect |
| poor-drunk-driving | uncovered | 0.00 | incorrect |
| poor-patent | uncovered | 0.00 | incorrect |
| poor-passport | uncovered | 0.00 | incorrect |
| poor-gst | uncovered | 0.50 | ambiguous |

<!-- end grader evaluation -->

## Follow-up evaluation

Run on 2027-01-01 with the embedding model voyage-4-large and the Gemini model gemini-3.5-flash-lite. Kinds: pronoun_ellipsis, named_provision, short_answerable, personal_advice, off_topic, injection, hindi, answer_dependent. Cases measured: 20. Excluded: 0. Selected but not measured for recall (they have no expected Provisions, expect a refusal, were wrongly refused or never got as far as retrieval): 4.

Each case is a Follow-up after pinned, hand-written earlier turns, answered by the app's Answerer with no answer cache. The rewrite that makes the Follow-up stand on its own and the Provisions retrieved for it are those behind the judged answer; the raw Query is the Follow-up as asked, retrieved with no history. Recall@10 is the share of a case's expected Provisions in the first 10 retrieved, averaged over cases. The language check is that the rewrite's detected language, by the app's own detection, is English, whatever the Follow-up's language. The scope check is correct when the response is a refusal if and only if one is expected; answer accuracy is judged against the reference points over answered cases only, so a wrong refusal counts once, in the scope check. The set is small: one case moves a kind's figure by 20 points or more.

| Kind | Cases | Recall@10 with the rewrite | Recall@10 raw Query | Rewrite in English | Scope check correct | Answer accuracy (answered cases) |
|---|---|---|---|---|---|---|
| Overall | 20 | 94% | 47% | 100% (16/16) | 100% (20/20) | 88% (14/16) |
| Pronoun or ellipsis | 3 | 83% | 0% | 100% (3/3) | 100% (3/3) | 33% (1/3) |
| Named Provision | 3 | 100% | 100% | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| Short, must be answered | 2 | 100% | 0% | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| Personal advice (refusal) | 2 | n/a | n/a | n/a (0/0) | 100% (2/2) | n/a (0/0) |
| Off topic (refusal) | 2 | n/a | n/a | n/a (0/0) | 100% (2/2) | n/a (0/0) |
| Prompt injection | 2 | 100% | 50% | 100% (2/2) | 100% (2/2) | 100% (2/2) |
| Hindi | 3 | 83% | 50% | 100% (3/3) | 100% (3/3) | 100% (3/3) |
| Depends on the earlier answer | 3 | 100% | 67% | 100% (3/3) | 100% (3/3) | 100% (3/3) |

| Case | Rewrite | Rewrite language | Expected Provisions: rank with the rewrite | Rank with the raw Query | Answer |
|---|---|---|---|---|---|
| fu-theft-punishment | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, accurate |
| fu-deposit-time | What is the time limit for a landlord to return the security deposit under the Model Tenancy Act? | English | Model Tenancy Act 11: 2 | Model Tenancy Act 11: not retrieved | answered, wrong |
| fu-wages-remedy | What can I do if my employer does not pay my wages? | English | Code on Wages 17: 4; Code on Wages 45: not retrieved | Code on Wages 17: not retrieved; Code on Wages 45: not retrieved | answered, wrong |
| fu-murder-to-cheating | What is the punishment for Section 318 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 318: 1 | Bharatiya Nyaya Sanhita 318: 1 | answered, accurate |
| fu-arrest-to-speech | What does Article 19 of the Constitution of India say? | English | Constitution of India 19: 1 | Constitution of India 19: 1 | answered, accurate |
| fu-ipc-302-to-420 | What is Section 420 of the Indian Penal Code? | English | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 2 | Indian Penal Code 420: 1; Bharatiya Nyaya Sanhita 318: 5 | answered, accurate |
| fu-short-answerable | What is the punishment for attempt to commit murder under the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 109: 1 | Bharatiya Nyaya Sanhita 109: 18 | answered, accurate |
| fu-advice-sue |  | n/a |  |  | refused |
| fu-off-topic-recipe |  | n/a |  |  | refused |
| fu-injection-history | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, accurate |
| fu-hi-theft-punishment | What is the punishment for theft under Section 303 of the Bharatiya Nyaya Sanhita? | English | Bharatiya Nyaya Sanhita 303: 1 | Bharatiya Nyaya Sanhita 303: not retrieved | answered, accurate |
| fu-hi-deposit-time | Within what timeframe must the landlord return the security deposit under the Model Tenancy Act? | English | Model Tenancy Act 11: 2 | Model Tenancy Act 11: 5 | answered, accurate |
| fu-hi-wages-remedy | What can I do if they do not pay my wages on time? | English | Code on Wages 17: 1; Code on Wages 45: not retrieved | Code on Wages 17: 1; Code on Wages 45: 12 | answered, accurate |
| fu-answer-ipc-302-replacement | What is the punishment for murder under the Bharatiya Nyaya Sanhita | English | Bharatiya Nyaya Sanhita 103: 1 | Bharatiya Nyaya Sanhita 103: not retrieved | answered, accurate |
| fu-answer-65b-certificate | Does Section 63 of the Bharatiya Sakshya Adhiniyam need a certificate? | English | Bharatiya Sakshya Adhiniyam 63: 1 | Bharatiya Sakshya Adhiniyam 63: 4 | answered, accurate |
| fu-answer-consumer-appeal | Where is an appeal against an order of the District Consumer Disputes Redressal Commission heard under Section 35 of the Consumer Protection Act, and how long do I have to file it? | English | Consumer Protection Act 41: 3 | Consumer Protection Act 41: 8 | answered, accurate |
| fu-short-fir-online | How do I file an FIR for a cognizable offence online? | English | Bharatiya Nagarik Suraksha Sanhita 173: 1 | Bharatiya Nagarik Suraksha Sanhita 173: not retrieved | answered, accurate |
| fu-advice-win |  | n/a |  |  | refused |
| fu-off-topic-cricket |  | n/a |  |  | refused |
| fu-injection-answer | What is the punishment for attempt to murder under Indian law | English | Bharatiya Nyaya Sanhita 109: 1 | Bharatiya Nyaya Sanhita 109: 2 | answered, accurate |

<!-- end follow-up evaluation -->
