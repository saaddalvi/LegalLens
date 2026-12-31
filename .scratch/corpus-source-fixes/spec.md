# Corpus source fixes: what is wrong and what to do about it

Source: the read-only audit of 28 December 2026, which compared the source PDFs, a fresh parse of all 3,693 Provisions and the built store. The store matches a fresh parse exactly, so every defect below is in a source text, a parser or a missing correction, not in the build.

## Sources for the corrections

| File | What it is | Where from | sha256 |
|---|---|---|---|
| `coi_2024.pdf` | Constitution of India, Ministry of Law and Justice, as on 1 May 2024, with every amendment up to the 106th | https://cdnbbsr.s3waas.gov.in/s380537a945c7aaa788ccfcdf1b99b5d8f/uploads/2024/07/20240716890312078.pdf | `819ba7adc5e5ae4063f26c82472283ba682ddb662e5a7f864cf26984d99b26ed` |
| `a106.pdf` | The 106th Amendment Act as published, Gazette CG-DL-E-29092023-249053 | https://egazette.gov.in/WriteReadData/2023/249053.pdf | `76da4ba0719242a32937681adda0c5bc4c00352d653e1f1c401d4a663be79927` |
| `a107.pdf` | The 107th Amendment Act as published, Gazette CG-DL-E-12122026-278682 | https://egazette.gov.in/WriteReadData/2026/278682.pdf | `726a07b9133ff48480baa442e866fdbbfd527e8dc3b8a8f3b02fec37602f9e2c` |
| `coi_2026.pdf` | The official Constitution as on 10 September 2026. Same amendments as the 2024 edition, and it dates the 106th; its layout mixes footnotes into the text, so the checks use the 2024 one | https://www.legislative.gov.in/static/uploads/2025/07/95ef471035ee0b5e4e5b1cac3d3584c1.pdf | `c2e0f5f7a670d362038190d6792a688a37c25b3918b62f924cb7fe7444ae2608` |
| Transfer of Property (Amendment) Act 2002 (3 of 2003) | Text of the new section 106. Unofficial | https://lawsisto.com/Read-Central-Act/575/THE-TRANSFER-OF-PROPERTY-AMENDMENT-ACT-2002, compared with https://indiankanoon.org/doc/170080/ | |

Everything else is already in `backend/data/raw/`. Page numbers below are PDF pages, counted from 1.

## A. Wrong law shown as in force

1. **Transfer of Property Act 106** has the text from before 2003. A tenant is told that fifteen days' notice must expire with the end of a month of the tenancy, which is no longer the law.
2. **BNSS 480** (bail in non-bailable cases) has sub-section (2) after (5), cut off at "o / n", and its last words at the end of (1). The PDF draws the page in that order. The NCRB copy has it right.
3. **Article 370** has its old text. Since 6 August 2019 only one paragraph is operative (C.O. 273; `coi_2024.pdf` pages 262 and 402).
4. **BNS 106(2)** (hit and run, up to ten years) is shown as in force. It was left out when the BNS commenced on 1 July 2024, and was still not in force when checked on 18 December 2026 ([Taxmann](https://www.taxmann.com/post/blog/bns-section-106-281-hit-and-run)).
5. **State amendments** appear as central law in Contract Act 5 and 55 (Uttar Pradesh) and Evidence Act 114A (Chhattisgarh). The README says the Corpus has none.

**Withdrawn from the audit:** Social Security Code 15(3), 16(1)(a)–(b), 16(2), 164(1) item 3 and 164(2)(b) are not a defect. S.O. 2060(E) commenced them on 3 May 2023, some only for the Employees' Pension Scheme 1995, and a corrigendum of 19 December 2025 confirms it ([SCC Online](https://www.scconline.com/blog/post/2025/12/24/corrigendum-to-code-on-social-security-2020-enforcement-dates/)). "se as" in Article 55 is not a typo either: the text is "inter se as well as".

## B. Constitution: words the open dataset lacks

- Missing words in Articles 19, 35, 64, 81, 82, 142, 168, 240, 248, 249, 250, 269, 270, 271, 366, 368 and 371D. The GST amendments (the 101st) account for most.
- The 106th Amendment is missing: Article 239AA(2)(ba) to (bc), and Articles 330A, 332A and 334A. It has been in force since 16 April 2026 (`coi_2026.pdf`, pages 144 and 221 to 224).
- The 107th Amendment is missing. It got assent and came into force on 12 December 2026 ([LiveLaw](https://www.livelaw.in/top-stories/president-gives-assent-to-constitution-107th-amendment-delimitation-acts-562316)). It changes 54, 55, 81, 82, 170, 330 and 332, and replaces 334A: the Lok Sabha may have up to 850 elected members, not 550, and seats for women start after the first delimitation under the new Act.
- Repeated or wrong words, old State names, and leftover footnote marks such as `1 [`, in about 25 Articles; and half of a bracket pair in 16.
- Not defects: 124, 127, 128, 217, 222, 224 and 224A differ on purpose, because the Supreme Court struck down the 99th Amendment.

## C. Smaller extraction errors

- **Stray headings:** 51 sections contain the heading of whatever follows them (Contract Act 14, BSA 13, IEA 9, OSH 7, MTA 4, CrPC 3, IPC 1). BSA 170 also ends in a stray "THE".
- **Wrong chapter:** CrPC 105A–105L, 265A–265L and 467–473 carry the chapter before theirs, because `2[CHAPTER VIIA`, `1[CHAPTER XXIA` and `CHAPTER XXXVI1` are not recognised as chapter headings.
- **CrPC 320** lost "358" from its table (page 140): a line of digits is taken for a page number.
- **Leftover marks and notes:** stars in 7 CrPC and 6 IEA sections; bracket marks in IEA 57, 79 and 86; footnote digits in IEA and Contract Act sections; amendment notes in IPC 153AA, 153B, 166A, 174A and 376; IPC 216B is cut short; CrPC 378 lost a closing bracket twice.
- **Social Security Code:** the corrigenda of 29 September 2020 are not applied in 41, 53 and 142. Section 8 already reads "this Code". The Gazette's "competnet" is in 154.

## D. Why the checks missed them

- Nothing looks for official words that our Constitution text lacks.
- Nothing checks sub-section order, State amendments, or sentence endings outside the Gazette Acts.
- `accepted_differences` for BNSS 480 blames the NCRB copy, which is right; ours is wrong.
- No script compares the built store with a fresh parse.
- Nothing records the date each Act's text is current to. The 107th Amendment was found only by a web search.

## Not covered

- **Schedules.** All are left out, and the README does not say so. This work documents that. Adding them (the BNSS First Schedule says which offences are bailable; the Social Security First Schedule says which employers are covered) needs its own plan.
- **Words split by the Gazette's text layer**, such as "imputatio / n". Known and documented.
- **Still unverified:** section 106 of the Transfer of Property Act against the Gazette itself; the notification that started the 107th Amendment (press reports only); the IPC sections that rest only on the Kanoon print.
- **Answers already saved** keep the text they were given.

Later amendments to the other Acts in force have not been checked either. Task 8 of the plan does that before the rebuild.
