# LegalLens: ingestion

How the **Corpus** is built: where each **Act** comes from, how its text becomes **Provisions** (Chunks), how old-to-new links are recorded, how the build is checked, and how the result is stored for search. Terms in **bold** are defined in `GLOSSARY.md`. For how the Corpus is used at question time, see [pipeline.md](pipeline.md) and [DATA_FLOW.md](DATA_FLOW.md); for the HTTP side, [API_ROUTES.md](API_ROUTES.md). Design decisions are in `docs/adr/0002` (one Chunk per Provision) and `docs/adr/0003` and `0007` (embedding model).

## At a glance

```
 pinned sources                  adapters / parsers              records → Provisions             store
 ──────────────                  ──────────────────              ────────────────────             ─────
 Constitution JSON (GitHub) ──▶  parse_constitution  ──────────▶ ┐
 6 criminal-law PDFs        ──▶  pdf_text adapters  ──▶ section  │  Provision objects ─▶ apply_mappings ─▶ apply_notes ─▶ build_report ─▶ Corpus.add
17 everyday-law PDFs        ──▶  pdf_text adapters      records ─┘  (one per Section)    (old ⇄ new links)  (provision notes) (counts and text) (split → embed)
 3 NCRB mapping tables      ──▶  mapping_tables parsers ────────────────────────────────▶ ┘
```

Run it with:

```bash
cd backend && python -m legallens.build_corpus
```

Entry point: `backend/src/legallens/law/build_corpus.py` (`python -m legallens.build_corpus` goes through a thin shim at `backend/src/legallens/build_corpus.py`). The package `backend/src/legallens/law/ingestion/` holds everything else.

**Result:** the sources now build to 3,895 Provisions across 24 Acts (the Constitution and 23 statutes), which split into 6,924 searchable pieces in a local Chroma vector store at `backend/data/chroma` (gitignored). By Status: 2,519 `in_force`, 1,329 `repealed` and 47 `model`. A store built before the nine family Acts were added on 31 December 2026 does not have them (it holds 3,696 Provisions); `scripts/verify_store.py` says whether a store matches the sources.

**Left out:** every Schedule. So the Corpus cannot say which offences are bailable or which court tries them (the First Schedule of the BNSS does), or which establishments each Chapter of the Code on Social Security applies to (its First Schedule does).

| Act | Provisions | Status stored | Source |
|---|---|---|---|
| Constitution of India | 502 | `in_force` (or `repealed` for omitted Articles) | civictech-India JSON dataset + patches |
| Indian Penal Code | 575 | `repealed` | Indian Kanoon PDF + patches |
| Code of Criminal Procedure | 535 | `repealed` | India Code PDF |
| Indian Evidence Act | 185 | `repealed` | India Code PDF |
| Bharatiya Nyaya Sanhita | 358 | `in_force` | Gazette PDF |
| Bharatiya Nagarik Suraksha Sanhita | 531 | `in_force` | Gazette PDF |
| Bharatiya Sakshya Adhiniyam | 170 | `in_force` | Gazette PDF |
| Indian Contract Act | 192 | `in_force` | Legislative Department bare-act PDF, via Drishti Judiciary (third-party mirror) |
| Consumer Protection Act | 107 | `in_force` | Gazette PDF (via PRS) |
| Transfer of Property Act (Chapter V only) | 14 | `in_force` | International Insolvency Institute PDF (unofficial) |
| Hindu Marriage Act | 35 | `in_force` | India Code |
| Special Marriage Act | 57 | `in_force` | India Code |
| Protection of Women from Domestic Violence Act | 37 | `in_force` | India Code |
| Dowry Prohibition Act | 13 | `in_force` | India Code |
| Maintenance and Welfare of Parents and Senior Citizens Act | 32 | `in_force` | India Code |
| Muslim Personal Law (Shariat) Application Act | 5 | `in_force` | India Code |
| Dissolution of Muslim Marriages Act | 5 | `in_force` | India Code |
| Muslim Women (Protection of Rights on Divorce) Act | 7 | `in_force` | India Code |
| Muslim Women (Protection of Rights on Marriage) Act | 8 | `in_force` | India Code |
| Model Tenancy Act | 47 | `model` | LiveLaw PDF (unofficial) |
| Code on Wages | 69 | `in_force` | Gazette PDF |
| Industrial Relations Code | 104 | `in_force` | Gazette PDF (via PRS) |
| Code on Social Security | 164 | `in_force` | Gazette PDF (via PRS) |
| Occupational Safety, Health and Working Conditions Code | 143 | `in_force` | Gazette PDF (via PRS) |

The counts are the exact expected totals enforced by the build (see [Validation](#5-validation)). The Constitution is held to a range (480 to 520); it now has 502, of which 34 are `repealed`.

---

## 1. Sources

Two kinds of source feed the build: one open dataset that is downloaded, and PDFs that a person must place by hand.

### 1.1 Constitution: an open dataset, downloaded

`fetch_constitution()` in `law/ingestion/sources.py` downloads `constitution_of_india.json` from `civictech-India/constitution-of-india`, **pinned to commit `48871da…`** and checked against `DATASET_SHA256`. It is saved to `backend/data/raw/constitution_of_india.json`. Details:

- If the file is already present it is not downloaded again, but its hash is **checked every run**. A mismatch raises `RuntimeError`.
- The download is written to a `.part` file and renamed, so a truncated file is never left at the final path.
- Each record is `{"article": …, "description": …}`.

### 1.2 Statutes: PDFs, pinned by hash

India Code answers automated downloads with 504s and the Gazette needs a manual download, so none of the PDFs are fetched. You put them in `backend/data/raw/` (gitignored) and `law/ingestion/sources.py` pins each by **filename and sha256** (`PinnedPdf`). `_read_pinned()` refuses to read a missing file (the error names the file, its description and where to put it) or one whose hash differs.

`backend/data/raw/criminal/` (`CRIMINAL_PDFS`):

| Key | File | What it is |
|---|---|---|
| `bns` | `bns_gaz.pdf` | BNS 2023, Gazette of India Extraordinary 250883 |
| `bnss` | `bnss_gaz.pdf` | BNSS 2023, Gazette 250884 |
| `bsa` | `bsa_gaz.pdf` | BSA 2023, Gazette 250882 |
| `crpc` | `crpc_ic.pdf` | CrPC 1973, India Code handle 15272 |
| `iea` | `iea_1872.pdf` | Evidence Act 1872, India Code consolidated text, last updated 13-3-2020 |
| `ipc` | `ipc_ik.pdf` | IPC 1860, Indian Kanoon print as of 7 Feb 2022 (**unofficial**) |
| `ipc_ic_2012` | `ipc_ic_2012.pdf` | IPC, India Code text from before 2013. Used only to check the Kanoon text |
| `ipc_unknown_2016` | `ipc_unknown_2016.pdf` | IPC, unattributed text from about 2016. Used only to check the Kanoon text |
| `ncrb_bns` | `ncrb_bns.pdf` | NCRB Sankalan: BNS plus its BNS-IPC corresponding-section table |
| `ncrb_bnss` | `ncrb_bnss.pdf` | NCRB Sankalan: BNSS plus its BNSS-CrPC table |
| `ncrb_bsa` | `bsa_ncrb.pdf` | NCRB Sankalan: BSA plus its BSA-IEA table |

`backend/data/raw/everyday/` (`EVERYDAY_PDFS`):

| Key | File | What it is |
|---|---|---|
| `contract` | `contract_act_ld.pdf` | Indian Contract Act 1872 (No. 9 of 1872), the Legislative Department's bare-act text with amendment footnotes, as mirrored by Drishti Judiciary. India Code answers with 504s |
| `cpa` | `cpa_prs.pdf` | Consumer Protection Act 2019 (No. 35 of 2019), Gazette print via PRS India |
| `wages` | `wages_gaz.pdf` | Code on Wages 2019 (No. 29 of 2019), egazette.gov.in |
| `ir` | `ir_prs.pdf` | Industrial Relations Code 2020 (No. 35 of 2020), Gazette via PRS |
| `ss` | `ss_prs.pdf` | Code on Social Security 2020 (No. 36 of 2020), Gazette via PRS |
| `osh` | `osh_prs.pdf` | OSH Code 2020 (No. 37 of 2020), Gazette via PRS |
| `tpa` | `tpa_ila.pdf` | Transfer of Property Act 1882, International Insolvency Institute print (unofficial); only Chapter V is used |
| `mta` | `mta_livelaw.pdf` | Model Tenancy Act 2021, MoHUA text as printed by LiveLaw (unofficial) |
| `hma` | `hma_ic.pdf` | Hindu Marriage Act 1955 (No. 25 of 1955), India Code text as on 15 April 2026 |
| `sma` | `sma_2019.pdf` | Special Marriage Act 1954 (No. 43 of 1954), India Code, older copy, corrected to the words of `sma_ic` |
| `dv` | `dv_ic.pdf` | Protection of Women from Domestic Violence Act 2005 (No. 43 of 2005), India Code text as on 27 September 2026 |
| `dpa` | `dpa_ic.pdf` | Dowry Prohibition Act 1961 (No. 28 of 1961), India Code text as on 30 July 2026 |
| `sca` | `sca_ic.pdf` | Maintenance and Welfare of Parents and Senior Citizens Act 2007 (No. 56 of 2007), India Code text as on 13 April 2026 |
| `shariat` | `shariat_ic.pdf` | Muslim Personal Law (Shariat) Application Act 1937 (No. 26 of 1937), India Code, undated |
| `dmma` | `dmma_ic.pdf` | Dissolution of Muslim Marriages Act 1939 (No. 8 of 1939), India Code, undated |
| `mw86` | `mw86_ic.pdf` | Muslim Women (Protection of Rights on Divorce) Act 1986 (No. 25 of 1986), India Code text as on 1 July 2026 |
| `mw19` | `mw19_ic.pdf` | Muslim Women (Protection of Rights on Marriage) Act 2019 (No. 20 of 2019), India Code text as on 1 July 2026 |
| `sma_ic` | `sma_ic.pdf` | Special Marriage Act, India Code text as on 15 April 2026. Its text layer has spaces inside words, so it is used only to check `sma` |
| `ss_ic` | `ss_ic.pdf` | Code on Social Security, India Code text as on 21 Nov 2025. Used only to check the Gazette print |

Why pin by hash: the build must be reproducible. A silently different PDF would shift section boundaries and corrupt Provisions without any error.

**Provenance caveats** (recorded in `backend/sources/criminal_codes.json` and `everyday_acts.json`):

- The IPC is **not official**. India Code no longer lists it (repealed 1 July 2024), its older copy predates the 2013 and 2018 amendments, and the third copy (about 2016) lacks 376AB, 376DA, 376DB and 376E. The Kanoon print is the only one both complete and current.
- The Transfer of Property Act and Model Tenancy Act prints are unofficial. The Transfer of Property Act print also has section 106 as it stood before 2003; a recorded patch gives it the current text, from two unofficial copies.
- The Indian Contract Act is the Legislative Department's text, but the PDF comes from a third-party mirror, not from India Code or the Department. All sections matched India Code's undated copy when compared once, on 28 December 2026. Its 192 live sections are checked against the print's own contents list. Sale of goods (Chapter VII, sections 76-123) and partnership (Chapter XI, 239-266) are repealed and have no text, so they are not Provisions.
- The four Labour Codes and the Consumer Protection Act are the Gazette prints **as enacted**, so the prints carry no later amendments. Recorded patches add those of 2026 (Consumer Protection Act section 55, Industrial Relations Code sections 44 and 104).
- The four Labour Codes are stored as `in_force`. Most of their provisions started on 21 November 2025 (S.O. 5319(E) to 5322(E), the first as corrected by S.O. 5936(E) of 19 December 2025). Some started earlier. In the Code on Social Security, section 142 started on 3 May 2021 (S.O. 1730(E)), and parts of sections 15, 16, 143 and 164 on 3 May 2023 (S.O. 2060(E)), several only for the Employees' Pension Scheme, 1995 (S.O. 2060(E) was read only as a reproduction, on TaxGuru; India Code's footnote confirms the notification). In the Code on Wages, parts of sections 42, 67 and 69 started on 18 December 2020 (S.O. 4604(E)); the words on State Advisory Boards in section 42(10) and (11) and section 67(2)(s) and (t) are not in force, so far as the notifications found show, and notes say so.
- The Acts the Labour Codes replaced (for example the Minimum Wages Act 1948) are not in the Corpus, so no repealed-to-superseding link is recorded for them.

### 1.3 What date each text is current to

`backend/sources/currency.json` records this for each Act in force, with the copies used, the amendments made here and when each came into force. A date here is the date of the newest official text ours was compared with, or of a later amendment made from the Gazette. It is not today's date. On 28 December 2026, amending Acts were searched up to No. 25 of 2026, for the Acts added before then; no such search was made for the nine family Acts. Notifications, which can also change what applies, were searched in only part of the Gazette of 2026, and not at all from 1 September to 11 December.

| Act | Current to | Amended here from the amending Act | Not confirmed |
|---|---|---|---|
| Constitution of India | 12 December 2026 | 106th and 107th Amendments; Kerala (Alteration of Name) Act, 2026 (31A, 290A) | |
| Bharatiya Nyaya Sanhita | 6 October 2025 | | That section 106(2) is still not in force rests on web searches and the Gazette of December 2026; the Gazette was searched only in part before September |
| Bharatiya Nagarik Suraksha Sanhita | 6 October 2025 | | |
| Bharatiya Sakshya Adhiniyam | 6 October 2025 | | |
| Indian Contract Act | no date | | India Code's copy is undated (footnotes up to Act 34 of 2019); some Acts of 2019 to 2025 were not read; the Mediation Act, 2023 would change section 28 |
| Consumer Protection Act | 1 September 2026 | Tribunals Reforms Act, 2026 (55) | The Mediation Act, 2023 would change several sections and omit Chapter V |
| Transfer of Property Act | no date | Amendment Act of 2002 (106) | India Code's copy is undated (file made July 2023); some Acts of 2019 to 2025 were not read |
| Code on Wages | 21 November 2025 | | That the words on State Advisory Boards in 42(10), (11) and 67(2)(s), (t) are not in force is LegalLens's own comparison of two notifications, one read only as India Code's footnote |
| Industrial Relations Code | 1 September 2026 | Amendment Act of 2026 (104); Tribunals Reforms Act, 2026 (44) | |
| Code on Social Security | 21 November 2025 | | |
| Occupational Safety, Health and Working Conditions Code | 28 November 2025 | | |
| Hindu Marriage Act | 15 April 2026 | |  |
| Special Marriage Act | 15 April 2026 | |  |
| Protection of Women from Domestic Violence Act | 27 September 2026 | |  |
| Dowry Prohibition Act | 30 July 2026 | |  |
| Maintenance and Welfare of Parents and Senior Citizens Act | 13 April 2026 | |  |
| Muslim Personal Law (Shariat) Application Act | no date | | India Code's copy is undated; some Acts of 2019 to 2025 were not read |
| Dissolution of Muslim Marriages Act | no date | | India Code's copy is undated; some Acts of 2019 to 2025 were not read |
| Muslim Women (Protection of Rights on Divorce) Act | 1 July 2026 | |  |
| Muslim Women (Protection of Rights on Marriage) Act | 1 July 2026 | |  |

No commencement of the Mediation Act's changes was found. But India Code's copy of that Act, which lists what has started, is as on 6 October 2025, and the Gazette was searched only in part since. So our text is without the changes and may be out of date. The repealed codes no longer change, and the Model Tenancy Act is a template, so neither is listed.

---

## 2. From source text to section records

Every statute adapter produces the same intermediate shape, a **section record**:

```json
{ "section": "302", "chapter": "Chapter XVI", "text": "…" }
```

(an optional `title` is carried by some adapters and ignored later). Because the shape is shared, one parser (`parse_section_records`) serves all 23 statutes; the Constitution has its own because its source is JSON.

PDF text is extracted per page with `pypdf` (`pdf_pages()`, or `gazette_pages()` for the Gazette prints, in `law/ingestion/pdf_text.py`). Each Act family then has an adapter that handles that print's quirks. Nothing is machine-learned; these are deterministic, regex- and heuristic-based parsers, each exercised in `backend/tests/` against short real excerpts.

### 2.1 Constitution (`law/ingestion/constitution.py`)

- Source records are `{article, description}`. **Article 0 is the Preamble and is skipped** (it is not an Article).
- Article numbers are normalised (whitespace removed, upper-cased) and must match `^\d+[A-Z]*$`, else `ValueError`.
- **Chapter** is the Constitution **Part** (`Part III`), derived from the Article number: `_PART_STARTS` lists the first Article of each of the 26 Parts (including IVA, IXA, IXB, XIVA) and a number takes the last Part starting at or before it.
- **Status** is `repealed` when the text begins with `Rep.`, `Omitted` or `Repealed` (optionally after a bracketed amendment note); otherwise `in_force`.
- Text is cleaned: runs of spaces collapsed, blank lines dropped.
- Duplicate Article numbers in the source are an error.
- Output is sorted in statute order (`21` < `21A` < `22`).
- **Patches** (`backend/sources/constitution_patches.json`) are applied last; see [section 4](#4-recorded-patches).

### 2.2 Gazette Acts: BNS, BNSS, BSA and five everyday Acts (`gazette_sections`)

Used for BNS, BNSS, BSA, Consumer Protection Act, Code on Wages, Industrial Relations Code, Code on Social Security and the OSH Code. The Gazette layout puts side-headings and "40 of 2019." citation notes into a block just above each page footer. The adapter:

- drops the cover block (the Hindi-font cover and the assent block on page 1) and everything before section 1;
- drops running heads (`2 THE GAZETTE OF INDIA …`, `SEC. 1] THE GAZETTE …`);
- gets its pages from `gazette_pages`, not `pdf_pages`: side-headings and Act-citation notes are left out by **where and how small they are printed**. The law is 10-point type starting 117 to 478 points across the page; the notes are 8-point, starting at 58 to 106 or from 483. In the plain text they cannot be told apart, as a page's notes follow straight on its last line, which can be as short as "murder.". A trailing Act-citation note glued onto a line (`enactments.10 of 1897.`) is stripped;
- tracks `CHAPTER …` headings to set each record's chapter;
- requires section numbers to **follow the previous number** (`follows()`), so stray numbered lines in the body do not start a new section;
- stops at the Act's end (`THE SCHEDULE`, a rule of dashes).

Consequence: a Chunk is **the section's operative text without its marginal title**. BNS and BNSS Chunks carry no titles.

Known limits (documented in `criminal_codes.json`): a few words are split mid-token where the Gazette text layer is irregular (for example `either d escription` in BNS 323); BNSS 359 (compounding tables) is a table flattened by the text layer, so word order inside its cells is not reliable. The headings the adapter leaves at the end of 13 BSA and 7 OSH Code sections (for example `Admissions` after BSA 14), and a stray `THE` after BSA 170, are removed by recorded patches ([section 4](#4-recorded-patches)).

Until 26 December 2026 the notes were told from the law by length (24 characters or fewer), which also dropped short last lines of a page: 95 sections across the eight Acts had lost words, such as "mentioned." from BNS 109(1) and "also be liable to fine." from BNS 209.

### 2.3 Code of Criminal Procedure (`crpc_sections`)

India Code PDF. The adapter skips the table of contents (its headings lack the `.—` before the text), the **footnotes under each page's rule**, **State amendment blocks**, amendment markers (`1[` and `]`) and the stars that stand for deleted words (`3***`). A line of digits is a page number only at the top of a page; further down it is text (`358` in the table of section 320). The result is the **central Act's text only**. Includes lettered insertions such as `41A` and `105A`-`105L`; `105-I` and `265-I` are printed hyphenated in the PDF and are stored as `105I` and `265I`. 535 Chunks.

### 2.4 Indian Evidence Act (`iea_sections`)

India Code consolidated text. Skips the contents list (everything before the preamble), footnotes, page numbers, PART headings, the State amendment after section 114A (from `STATE AMENDMENT` to its `[Vide …]` line; one with no such line before the next block or the end of the Act is an error), amendment markers (`2[`, `10 [`) and the stars that stand for deleted words. A heading counts only if it is **the next section number and has the `––` between title and text** (with a fallback for section 86, where the PDF leaves two spaces instead, and for a footnote digit glued onto the number). 185 Chunks: 167 numbered sections plus 18 lettered insertions (22A, 45A, 47A, 53A, 65A, 65B, 67A, 73A, 81A, 85A-85C, 88A, 90A, 111A, 113A, 113B, 114A). Section 2 (and 22A, 82, 88, 113, 166) are kept as repealed or deleted Chunks. Footnote reference digits inside text cannot be told from real numbers safely, so the adapter keeps them; recorded patches remove them (sections 1, 3, 5, 14, 24, 25, 26, 30 and 100). A comparison with every small raised digit of the print, on 28 December 2026, found none left. Sub-headings in capitals stay at the end of the section before them until a patch removes them.

### 2.5 Indian Penal Code (`kanoon_ipc_sections` + `repair_kanoon`)

The hardest source. The Indian Kanoon PDF's text layer is damaged, so `repair_kanoon()` first repairs characters: a dash printed as a euro sign, quotation marks and apostrophes, words split at a line end, footnote digits stuck to words, glued enumerators and labels. Then:

- A heading is a line `N. Title` whose N is the **next section number**; a title that wraps ends on a later line with a dash. Repealed sections are single `[Title.] Rep. by …` lines. A few headings (376AB) have no dash.
- Page furniture and chapter titles are dropped. The case-law notes Kanoon appends to sections 303, 377 and 497 are removed.
- Roman and Arabic chapter numbers are normalised.
- Kanoon **loses section 333 and prints 334 twice**, and has some typos. These are fixed by recorded patches ([section 4](#4-recorded-patches)).

Result: 575 Chunks, 511 numbered sections plus lettered insertions, including 21 repealed sections that survive as one-line repeal notes (13, 58, 161 to 165A and so on). Square brackets round amended passages (for example in 376) are left in.

### 2.6 Transfer of Property Act (`tpa_lease_sections`)

Only **Chapter V (leases), sections 105-117 plus the inserted 114A**: 14 Chunks. The print drops amendment footnotes into the middle of sections, glues a footnote number onto some section numbers (`2107.` is section 107) and runs sub-headings into the body. The adapter removes footnotes, sub-headings, `1[` markers and `[***]` deletions. The source's own typos are kept (for example `A.C's lease` in the section 116 illustration).

### 2.7 Model Tenancy Act (`model_tenancy_sections`)

The LiveLaw print interleaves each section's side-heading and Act citations (`41 of` / `2006.`) into the text. The adapter reads the **table of contents titles** and removes each section's title by matching it, including a title wrapped across lines or placed in a neighbouring section's text. Page furniture (`Page N of M`, `WWW.LIVELAW.IN`) is dropped. The body ends at the First Schedule, whose forms also number lines `1.`, `2.`. 47 sections (the Act's own files call them clauses) in 8 chapters.

Its Chunks use the Status `model`: it is a template that States may adopt (its own text reads `(Name of State/Union territory) Tenancy Act`), not law in force by itself. The LLM prompt and the `/law` page say so.

### 2.7a Indian Contract Act (`contract_act_sections`)

The Legislative Department print puts each section as `27. Agreement in restraint of trade, void.—Every agreement …`, so the title is inline, not in a margin; it is kept as the record's `title` and left out of the text. The adapter:

- starts after the date line `[25th April, 1872.]`, so the contents list is skipped;
- drops page numbers, the mirror's footer line and the footnotes under each page's line of spaces;
- drops the State amendments (Uttar Pradesh's, after sections 5 and 55), as for the Evidence Act;
- removes amendment marks (`2[` … `]`), the stars that stand for repealed text (`3*****`) and footnote digits glued to words (`arbitration4.`), to a full stop that ends a line (`joint promisors.1`) or to a section number (`1151.` is 151);
- accepts a heading only if it is the next section number (`follows()`), and lets a title wrap over up to three lines;
- leaves out repealed sections (entries like `76.[…] Rep. by s. 65`) and the repealed Chapters VII and XI, and stops at the repealed Schedule. A section's unnumbered paragraphs (section 1's "Extent, Commencement") stay in its text.

The Chunks are 1-75 (with 19A) and 124-238 (with 178A), in Preliminary and Chapters I-VI, VIII, IX and X. `scripts/verify_everyday_acts.py` checks them against the Act's published numbering and the print's contents list; `scripts/smoke_retrieval.py` checks that s.27 and s.74 each come up in the top 10 for a plain-language Query. The Act was added for the Contract feature, so that Flagged clauses such as a non-compete (s.27) or a penalty (s.74) have a Provision to cite. When it was added (24 November 2026, ticket `contract-explainer/03`), s.27 ranked only 10th for its smoke Query and s.74 3rd.

### 2.7b The nine family Acts (`india_code_sections`, `law/ingestion/india_code.py`)

These are India Code's own prints, which share one layout. The adapter:

- starts after the enacting words, so the cover and the contents list are skipped, and stops at the Schedules or the Statement of Objects and Reasons;
- drops page numbers, the site's "IndiaCode" stamp and the footnotes at the foot of each page;
- leaves out **State amendments**, which stand between the sections, from the heading "STATE AMENDMENT" or a State's name to the closing `[Vide …]`; one that is not closed is an error;
- removes amendment marks (`2[` … `]`) and the stars that stand for repealed words;
- accepts a heading only if it is the next section number (`follows()`);
- gives no record to a repealed or omitted section: Hindu Marriage Act 6 and 30, Shariat Act 5, Dissolution of Muslim Marriages Act 6.

**Chapter:** the Hindu Marriage Act has headings instead of chapters ("Nullity of marriage and divorce"), which are used as they are. The Dowry Prohibition, Shariat, Dissolution of Muslim Marriages and 1986 Muslim Women Acts have neither, so their Chapter is empty and the website shows none.

The Special Marriage Act comes from an older India Code copy whose words are whole, corrected by recorded patches to the words of the copy as on 15 April 2026. `test_family_acts.py` checks that the two are the same letter for letter, spaces apart.

Slips in the prints that change no meaning are kept as printed, for example "shall be entitle to" in Dissolution of Muslim Marriages Act 2.

### 2.8 Section numbers, ordering, and Status

For all statutes, `parse_section_records()`:

- normalises the number (`^\d+[A-Z]{0,3}$`, whitespace removed, upper-cased) and rejects anything else;
- trims chapter, cleans text (collapses spaces, drops blank lines);
- sets **Status** from the Act's configuration (`CriminalAct.status`), not from the text: IPC, CrPC and IEA are `repealed`; BNS, BNSS, BSA and the everyday Acts are `in_force`; the Model Tenancy Act is `model`;
- **rejects duplicate section numbers** within an Act (`ValueError`);
- returns the Provisions sorted in statute order.

The per-Act configuration lives in `CRIMINAL_ACTS` (`law/ingestion/criminal_codes.py`) and `EVERYDAY_ACTS` (`law/ingestion/everyday_acts.py`), each holding the Act name, Status and exact expected Chunk count.

### 2.9 Chunking decision: one Chunk per Provision

Each Section or Article is **one Provision**, not a fixed-size window (ADR 0002). That makes a **Citation** map to exactly one retrievable unit and keeps the Hallucinated-citation check exact. The cost is a per-Act parser (everything above). Long Provisions are split *for embedding only*; see [section 6](#6-storage-and-embedding).

---

## 3. Old-to-new mappings (repeal handling)

The three new criminal codes replaced three old ones. The corresponding-section tables published in NCRB's Sankalan compilations drive a two-way link recorded on each Provision:

| New Act | Replaces | Table parser |
|---|---|---|
| BNS | IPC | `parse_bns_table` |
| BNSS | CrPC | `parse_corresponding_table` |
| BSA | Evidence Act | `parse_bsa_table` |

(`law/ingestion/mapping_tables.py`; `parse_bns_table` and `parse_bsa_table` share `_parse_sequential_table`.)

The PDF flattens a two-column table into text, so a row's numbers can land several lines apart. The parsers handle the row shapes that occur:

- a plain pair (`8. Court of Session 9. Court of Session.`), on one line or spread out;
- `Deleted 8. Metropolitan areas.`: an old section with no new counterpart;
- `86. …` then `New Section`: a new section with no old counterpart;
- sub-section rows (`35(1)`, `35(2) 41(2)`, `43(3) New Sub-Section`), which **collapse to whole-section pairs**;
- one new section mapping to **several** old ones (BNSS 35 maps to CrPC 41 and 41A) and the reverse.

For BNSS the new section's heading is a plain number opening a line, above the last new number, in a row whose old number is known; anything else after the first number is an old section. For BSA and BNS the new numbers run 1..N with no letters, so a heading is the next row only when it is exactly the next number and the current row already has its old counterpart (or is `New Section`).

`apply_mappings()` then writes the links onto the Provisions:

- every mapping names `old_act`/`old_number` and `new_act`/`new_number`;
- the old Provision gets `superseded_by`, the new one gets `supersedes`, both as `"<Act> <number>"` references joined by `"; "` when there are several (see `law/refs.py`);
- **a mapping that names a Provision not in the Corpus is an error** (the mapping or the source is wrong).

Provisions with no counterpart get **no link**: CrPC sections marked `Deleted`, BNSS sections marked `New Section` (10 and 9 respectively; `verify_criminal_codes.py` lists them), IEA sections 2, 22A, 82, 88, 113 and 166, BSA sections 61 and 170, and BNS sections 48, 69, 95, 111, 112, 113, 152, 226, 304 and 358. 29 IPC sections for which the NCRB table has no row are recorded under `not_in_mapping_table` in `criminal_codes.json`. A further 16 IPC sections (for example 124A, 377 and 497) are listed by the table as deleted and get no link either, making 45 unlinked IPC sections in all.

These links are what let LegalLens answer an IPC-numbered Query with the BNS Provision (for example IPC 302 to BNS 103) and show the Trust label and repeal note.

---

## 4. Recorded patches

Source defects are never fixed by hand-editing a file. Each fix is **data**, recorded with a reason, and applied at build time. A patch that no longer fits **fails the build**, which is how a changed source is noticed.

### Constitution (`backend/sources/constitution_patches.json`)

An `add` or `replace` names what it was checked against in `verified_against`; an `edit` names the page in its `reason`. `verify_constitution.py` compares the result with the official Constitution of India, Ministry of Law and Justice, as on 1 May 2024 (`coi_2024.pdf`, sha256 `819ba7ad…`). Operations, applied in the order listed in the file:

- `add`: an Article absent from the dataset (for example 43B, inserted by the 97th Amendment). Fails if the Article already exists.
- `replace`: gives an Article a new text. Fails if the Article is missing.
- `edit`: puts `replace` where `find` occurs in an Article's text. Fails if the Article is missing, if `find` does not occur **exactly once** (whitespace runs match a space), or if the edit changes nothing or leaves no text. Several edits to one Article apply in order.

Deliberate non-changes, recorded in the file's `notes`: Articles **124, 127, 128, 217, 222, 224, 224A and 231 keep the pre-NJAC text** (the official text shows the 99th Amendment version, which the Supreme Court struck down, so the dataset text is the operative law; in 231 that is clause (2)(a), which the edition prints only in a footnote); **124A-124C are not added** (also struck down); 232 is not added (only a substitution note, no text). Article **370 holds the one paragraph operative since 6 August 2019** (C.O. 273), not the old clauses, which the edition still prints as the Article.

The file also lists the exceptions `verify_constitution.py` accepts, each with its reason: `accepted_differences` (wrong words), `accepted_missing_words` (official words we lack) and `not_in_edition` (Articles whose text is newer than the edition, or printed there only in a note; they are not compared).

### IPC (`backend/sources/ipc_patches.json`, `law/ingestion/record_patches.py`)

`apply_record_patches()` takes `{"replacements", "texts", "insertions", "endings"}`, and refuses any other key except `source`:

- **replacement**: a section and a `find` text that must occur **exactly once** (whitespace runs match a space, because the source wraps mid-phrase). Example: section 19 `under 21 Regulation` becomes `under Regulation` (21 was a footnote number).
- **text**: fills a section the source printed with no text. The section must exist and be empty.
- **insertion**: adds a whole section the source lost (333), after the section named in `after`. Fails if it is already present.
- **ending**: removes words from the end of a section's text, such as the next section's heading. They must end the text and may not cut inside a word.

A change to the words of the law is recorded **only where both older IPC copies agree**, on a section neither amended after 2012 nor otherwise doubtful. There are two exceptions, both on the words of Act 22 of 2018: clause (i) of section 376(2), which it omitted, is left out, and section 228A(1) lists section 376A once, where the Kanoon print has it twice. Other single-word differences from the older copies (spelling such as `authorised`) are left as Kanoon prints them.

### Any Act (`backend/sources/act_patches.json`)

The same operations, listed under each Act's key, applied after its adapter (and after the IPC's own patches). Errors name the Act and section. The corrections are checked against the source page named in each `reason`: for example the headings left at the end of sections, footnote numbers, the corrigenda to the Code on Social Security, and the amendments made by Acts of 2026. Where the pinned print lacks words of the law, the `reason` names the copy they came from; for CrPC sections 110 and 125 it is an unofficial one.

### Notes (`backend/sources/provision_notes.json`, `law/ingestion/notes.py`)

A note is LegalLens's own words on a Provision, not part of its text. It says that part of the Provision is not in force or has no effect yet, that a later Act, rule or order changes its effect, that a court has struck part of it down or settled how it is read, or that a section of the repealed codes it cites has been replaced. Each entry has `act`, `number`, `note`, `checked` (the date) and `source` (what it was checked against, and what was not read). A note for a Provision that does not exist, or a second note for one Provision, **fails the build**.

The file lists which Provisions have one. There is a note only where LegalLens found the need for one, so a Provision without a note may still be affected by a later Act, a rule, a notification or a court ruling.

---

## 5. Validation

Validation happens in two layers: inside every build, and in separate verify scripts.

### 5.1 During the build (`law/ingestion/report.py`)

`build_report()` produces per-Act counts and a list of warnings. **Any warning stops the build**, before anything is embedded.

- Count outside the Act's expected range (`EXPECTED_COUNTS`). All 23 statutes are exact (min = max); the Constitution is 480-520.
- An Act with Chunks but **no configured range**.
- A **required Act with no Chunks at all** (a build that silently lost a whole Act). `build_corpus` requires the Constitution and all 23 statutes.
- Duplicate `(act, number)`.
- Any Provision with empty text.
- A **State amendment** (`STATE AMENDMENT` or `[Vide`) or a **footnote mark** (a number before `[`) in the text.
- A **square bracket without its pair**.
- **Sub-sections out of order**: one numbered lower than the one before it, other than (1), which starts a new list.

A footnote digit with no bracket after it is not caught.

On top of that, the parsers themselves raise on duplicate numbers, unparseable numbers, patches that no longer fit and mappings naming missing Provisions.

### 5.2 Verify scripts (`backend/scripts/`, run on demand)

`verify_constitution.py`, `verify_criminal_codes.py` and `verify_everyday_acts.py` re-parse the pinned sources with the same code as the build; they do not read the Chroma store. `verify_store.py` and `smoke_retrieval.py` read the built store.

| Script | Checks |
|---|---|
| `verify_constitution.py` | At least 97% of each Article's words appear **in order** in the official PDF of 1 May 2024 (`data/raw/coi_2024.pdf`, checked by hash), **no words the PDF prints between two of ours are missing**, no official Article is missing, and each of ours is found in the PDF. Exceptions are listed in `constitution_patches.json`; one in `accepted_missing_words` that no longer applies, or one there or in `not_in_edition` without a reason, fails. **Cannot** detect words lost at the very start or end of an Article, or official words that stand in place of other words of ours: those are not reported, however many, and the 97% counts only our own words. |
| `verify_criminal_codes.py` | Counts and gap-free numbering; section numbers against an independent index (NCRB's own index for BNS/BNSS/BSA; CrPC and IEA tables of contents); for BNS/BNSS/BSA, every word of each Chunk in order in the NCRB's separately extracted reprint, and **no words of the reprint missing from the Chunk** (accepted differences are listed in `criminal_codes.json`); for all six, every Chunk ending a sentence, apart from those in `no_sentence_end`; mapping coverage in both directions (every section is a mapping target/source, `New Section`, `Deleted`, or listed as absent from the table); IPC compared word for word with two older copies, **failing if the list of unverified sections changes**. |
| `verify_everyday_acts.py` | CPA, Model Tenancy Act and the four Labour Codes: section and chapter totals against the published ones, gap-free numbering. Code on Social Security: section numbers against the "Arrangement of Sections" of the India Code copy as on 21 Nov 2025. Transfer of Property Act: exactly 105-117 + 114A in Chapter V. Indian Contract Act: exactly the live sections (1-75 with 19A, 124-238 with 178A), the expected chapters, the same numbers in the same order as the print's own contents list, the operative words of ss.27 and 74, and no stray markers (of the contents-list titles, only those of 27 and 74 are checked). The nine family Acts: the same live sections in the same order as the print's own contents list, and as many chapters or headings. All 17: every Chunk ends a sentence, and no leftover Gazette furniture or footnotes (amendment marks are checked for the Transfer of Property Act and Contract Act). Run it from `backend/` (its default `--raw-dir` is relative). |
| `verify_store.py` | That the built store (`--store`, else `$CHROMA_PATH`, else `backend/data/chroma`) holds the same Provisions, field by field, as the sources parse to now. It reads a copy of the store and embeds nothing. It reads stored Provisions only, **not the search pieces or vectors**. Exits 0 if they match, 1 if they differ, 2 if the store or the sources cannot be read. |
| `corpus_diff.py` | Not a check of the store: `save FILE` before a change to a parser or source and `compare FILE` after it lists each Provision the change touched. |
| `smoke_retrieval.py` | With the Voyage API (`VOYAGE_API_KEY`) and the store at `CHROMA_PATH`: Contract Act s.27 and s.74 are each in the top 10 for one plain-language Query. On an empty store it seeds the sample fixture (see [section 8](#8-after-the-build)) and fails. |

### 5.3 What is NOT verified

Stated plainly so it is not mistaken for verified text:

- **Compared with India Code only once, not by the scripts:** the text of the BNS, BNSS, BSA, CPA, Contract Act, Transfer of Property Act (Chapter V) and the four Labour Codes, section by section on 28 December 2026. `backend/sources/currency.json` names the copies and the date each Act is current to.
- **Not compared with India Code's own text:** the IPC as it stood in 2022. The CrPC and IEA are India Code prints themselves.
- **Indian Contract Act:** count, numbering and order are checked against the same print's contents list, and the India Code copy its text was compared with is undated, so the date it is current to is not confirmed.
- **CrPC and IEA have no second copy** to diff against, so their body text rests on one PDF plus the table-of-contents check. Sections 110 and 125 of the CrPC, where the PDF lacks words, are corrected from an unofficial copy.
- **IPC:** 64 sections match only the 2016 copy and 28 match neither older copy (amended or added after 2016, repealed-section notes, small wording differences). For those, only the Kanoon print supports the text. A section matches if at least 97% of its words are in the copy, so a small amendment does not show: 228A counts as matching the official copy, though its sub-section (1) was amended in 2018. The exact lists are `ipc_verification.only_2016_copy` and `neither_copy` in `criminal_codes.json`.
- **Model Tenancy Act:** only checked for 47 sections in 8 chapters, numbered 1..47 without a gap (side-heading removal is exercised by the adapter's tests). It is not on India Code.
- **The nine family Acts, apart from the Special Marriage Act:** the text rests on one India Code print each, checked against the print's contents list. Everything the adapter left out of the prints was listed once, on 31 December 2026: only footnotes, State amendments, headings, Schedules and statements of objects. The Gazette was not searched for changes made after each print's date. Only the main citations of the repealed codes have a note; others, such as those in Dowry Prohibition Act 7 or Senior Citizens Act 11, do not.
- **Words lost inside a section of the CPA or a Labour Code:** there is no second copy that the scripts compare their text with, so only a lost ending would show.
- **Words split by the Gazette's text layer**, such as `either d escription`, are left as the PDF has them.
- **Transfer of Property Act section 106** matches India Code's copy, but was not checked against the Gazette of the 2002 Act.
- **Consumer Protection Act section 38(5):** ours says "sub-sections (1) and (2)", as the Gazette print does. India Code's copy prints "(2) and (3)" in brackets, with no footnote, and no amendment or corrigendum was found.
- **The notes on Code on Wages 42 and 67** rest on LegalLens's comparison of two notifications, one of which was read only as India Code's footnote.
- **Court rulings** are not in the Corpus. Words that the official Constitution's footnotes say were struck down stay in the text, with a note: parts of Article 31C, clauses (4) and (5) of Article 368, and clause (5) of Article 371D with its proviso. Struck-down words of the 99th Amendment are not shown (see [section 4](#4-recorded-patches)). Rulings were looked for only in those footnotes, apart from three that notes also rest on: Property Owners Association (2024, on Article 31C), L. Chandra Kumar (1997, on tribunals, Articles 323A and 323B) and Rajendra N. Shah (2021, on co-operative societies, Articles 243ZH to 243ZT), and Hiral P. Harsora (2016, on Domestic Violence Act 2(q)). No other rulings on the family Acts were looked for: for example, how the courts read section 3 of the Muslim Women (Protection of Rights on Divorce) Act is not noted. So another Provision may be affected by a ruling that no note mentions.
- **Later changes:** the limits in [section 1.3](#13-what-date-each-text-is-current-to), and notifications in general, which are not in the Corpus.
- **Answers already saved** keep the text they were given.

---

## 6. Storage and embedding

`Corpus` (`backend/src/legallens/law/corpus.py`) wraps a Chroma persistent collection named `provisions`, with **cosine** distance.

### 6.1 Splitting long Provisions into pieces

The embedding model reads only about 512 tokens, so a long Provision (BNS 303 is 5.9 KB) was matched on its opening alone and a plain-language Query could not reach the part that answered it. `split_text()` therefore splits any Provision longer than **800 characters (`PIECE_CHARS`)** into pieces of at most about 800 characters, **breaking only at line ends** (a line is never cut, so a piece can run slightly over). Each piece is embedded separately.

A Provision is still one unit everywhere outside the store: `get`, `count`, `list_act` and `search` return whole Provisions, and one Citation maps to one Provision (ADR 0002 amendment).

### 6.2 What is stored per piece

| Chroma field | Value |
|---|---|
| id | `"<act>|<number>|<piece index>"`, for example `Constitution of India|21A|0` |
| document | the piece's text |
| embedding | vector from Voyage (see 6.3) |
| metadata | `act`, `chapter`, `number`, `status`, `superseded_by` (`""` if none), `supersedes` (`""` if none), `note` (`""` if none), `piece` (index) |
| metadata `text` | **only on piece 0**: the whole verbatim Provision |

Piece 0 is therefore the canonical record: `get(act, number)` reads `"<act>|<number>|0"` and rebuilds the Provision from its metadata, so the verbatim text a Citation shows never comes from a fragment. `count()` and `act_counts()` count `piece == 0` rows.

Writes are **upserts in batches of 1,000** because Chroma rejects a single upsert above about 5,400 records.

### 6.3 Embeddings (`embeddings.py`, ADR 0007)

- Model: **`voyage-4-large`** over HTTP (`VoyageEmbedder`, key `VOYAGE_API_KEY`), asked for 1,024 dimensions. Vectors come back unit length. Nothing is downloaded or run locally.
- It is **multilingual**, so Hindi Queries match English Provisions.
- It is asymmetric: Queries are sent with input type `query` (`is_query=True`) and Provisions with `document` (`is_query=False`).
- Batches hold at most 128 texts and 12,000 characters (`VOYAGE_BATCH_CHARS`), which keeps each request under the free tier's 10,000 tokens a minute. A 429 or 5xx is retried, waiting as long as `Retry-After` says. Errors never quote the texts.
- The model loads lazily on first `embed()` call.
- **Vectors from different models do not mix.** Changing `MODEL_NAME` requires a full rebuild.

Chosen on 2026-12-02 (ADR 0007) over `Qwen/Qwen3-Embedding-0.6B`, the local model used until then, by measurement on the golden set: Recall@10 of 95% against 84% for Qwen3 on the 30 retrieval cases (Hindi 100% against 67%), and no 1.1 GB model or torch in the image, so the backend fits a 512 MB host. The cost is time and a key: without a payment method on the Voyage account (10,000 tokens a minute) the full build takes about 80 minutes, against about 4 for Qwen3 on an Apple-silicon laptop. Qwen3 itself had been chosen over `multilingual-e5-small/base/large` and `bge-m3` (23 of 26 retrieval cases, up from 20 for e5-small); that comparison is ADR 0003. The ADR 0003 measurements were taken on the 3,501-Provision Corpus, before the Indian Contract Act was added; the ticket that added it records that raw retrieval stayed at 23 of 26. None of the golden-set cases expects a Contract Act Provision, so its retrieval is covered only by `smoke_retrieval.py`.

`scripts/compare_embeddings.py MODEL (whole|pieces)` scores a model on those 26 cases by plain vector similarity. It reads the Provisions from `backend/data/chroma` and leaves them as they are, so a rerun covers whatever that store holds and need not match the ADR's table exactly.

### 6.4 Search

`Corpus.search(query, k)` embeds the Query, fetches `k × 5` pieces, then keeps the first `k` **distinct Provisions** in order of their best piece, and returns whole Provisions (fewer than `k` if those pieces belong to fewer Provisions).

---

## 7. The build procedure

`python -m legallens.build_corpus [--out PATH] [--raw-dir PATH] [--patches PATH]`

| Option | Default |
|---|---|
| `--out` | `$CHROMA_PATH`, else `backend/data/chroma` |
| `--raw-dir` | `backend/data/raw` |
| `--patches` | `backend/sources/constitution_patches.json` |

Steps:

1. **Safety check:** if `--out` exists but is not a Chroma store (no `chroma.sqlite3`), exit 2 without touching it.
2. **Fetch the Constitution** (hash-checked, see 1.1).
3. **Load all PDFs** (`load_criminal_codes`, `load_everyday_acts`), each checked by hash, then run through its adapter. The IPC gets `ipc_patches.json` applied, and then every statute gets its part of `act_patches.json`. The three mapping tables are parsed. A missing PDF prints which file and where to put it, and exits 2.
4. **Parse**, `parse_all()`: `parse_constitution` (with patches), `parse_criminal_code` for each of six Acts, `parse_everyday_act` for each of eight, `apply_mappings`, `apply_notes` (the notes in `backend/sources/provision_notes.json` on Provisions that are partly not in force or without effect yet, whose effect a later Act, rule or order changes, or that a court has struck down in part).
5. **Report**, `build_report()`: print Chunk counts per Act and any `WARNING:` lines. With any warning: exit 1, with nothing embedded and **the existing store left alone**.
6. **Embed and store in a staging directory** beside the target (`<out>.building`), removing any previous staging directory first: `Corpus.add` (split, embed, upsert). A real `VoyageEmbedder` is used, so the build needs `VOYAGE_API_KEY` and, without a payment method on the Voyage account, takes about 80 minutes.
7. **Swap:** delete the old store, rename staging into place, and print `Built Corpus at … (N Chunks stored)`.

Exit codes: `0` built, `1` validation warnings (nothing embedded or replaced), `2` missing PDF, `--out` is not a Chroma store, or `VOYAGE_API_KEY` is not set. Other failures (a hash mismatch, a failed dataset download, a patch that no longer fits, a mapping naming a missing Provision) are uncaught exceptions: a traceback, exit status 1, and the existing store left as it was.

The build always rebuilds **from scratch**. There is no incremental update. A bad parse can never destroy a good store.

---

## 8. After the build

- **Sample fixture:** if the store is empty, the app (not the build; anything that calls `default_corpus()`) seeds 3 sample Provisions from `backend/fixtures/sample_provisions.json` (Articles 14 and 21, IPC 302) so a fresh clone runs. Setting `REQUIRE_CORPUS=1` turns that into an error instead. `GET /ready` reports `"fixture": true` when only the sample is loaded.
- **Deployment:** the Corpus and PDFs are gitignored, so a fresh clone cannot build the image. `backend/scripts/deploy_image.py IMAGE` builds it locally for `linux/amd64`, and pushes it only with `--push`; Railway runs the pushed image. It **refuses to ship an empty Corpus or the sample fixture**, but does not notice a store older than the sources: first run `python scripts/verify_store.py --store data/chroma` from `backend/`, and rebuild if it exits 1. The image bakes in the store (so a rebuilt Corpus needs a new image) and no embedding model, and sets `CHROMA_PATH`, `REQUIRE_CORPUS=1` and `WARM_START=1`. `scripts/deploy-wizard.sh` runs the build and push among its steps. The app has been live since 25 December 2026; a push to GitHub does not rebuild the backend's image.
- **Reading it back:** the `/acts`, `/acts/{act}` and `/provision/{act}/{number}` routes read the Corpus directly (see [API_ROUTES.md](API_ROUTES.md)); answering an `/ask` Query searches it (see [pipeline.md](pipeline.md)). The Hallucinated-citation check looks Provisions up in this store: any Provision an answer names that was not among those shown to the model (only when some Provisions were shown).

---

## 9. Common tasks

**Rebuild after changing a parser, patch, note or the embedding model**

```bash
cd backend
python -m legallens.build_corpus
python scripts/verify_store.py
```

Changing the embedding model needs only this build. Vectors from different models can have the same width, so a stale store gives wrong rankings without an error.

**Re-verify**

```bash
cd backend
python scripts/verify_constitution.py  # needs data/raw/coi_2024.pdf
python scripts/verify_criminal_codes.py
python scripts/verify_everyday_acts.py
python scripts/verify_store.py          # needs the built store
python scripts/smoke_retrieval.py      # needs the built store
```

**Add a correction to the Constitution:** add an entry to `backend/sources/constitution_patches.json` with `op`, `number`, `reason`, what you verified it against, and `text` (or `find` and `replace` for an `edit`, the best choice for a few words). Rebuild, then run `verify_constitution.py`.

**Fix an IPC defect:** add a `replacements` / `texts` / `insertions` / `endings` entry to `backend/sources/ipc_patches.json` with a `reason`, only where the older copies agree (the exceptions are in [section 4](#4-recorded-patches)). Rebuild, then re-run `verify_criminal_codes.py` (it fails if the unverified-sections list changes, so update `criminal_codes.json` to match).

**Correct any statute's text:** add the same kind of entry under the Act's key (`bns`, `crpc`, `cpa` and so on) in `backend/sources/act_patches.json`, with a `reason` naming the source page. Copy the words from that page. If the change is an amendment, record it under the Act's `amendments` in `currency.json`, with its commencement.

**Record a note:** add `act`, `number`, `note`, `checked` and `source` to `backend/sources/provision_notes.json`. Say what is not in force, what a later Act, rule or order changes, or what a court has struck down or settled, and what applies now. Keep the Act's text as it is. In `source`, name what the note rests on and its page: the Act, notification or rule, or the judgment or the footnote that reports it. Say what you did not read. Rebuild.

**Check the notes again** after a delimitation, an amending Act, a new notification, rule, limit or court ruling, or a commencement: some say "yet" or "now", and nothing in the build notices when that stops being true. Correct or remove the note, give it a new `checked` date, and rebuild.

**After any of these, or a new Act:** if the date an Act's text is current to has changed, or what is unconfirmed about it, update `backend/sources/currency.json` and the table in [section 1.3](#13-what-date-each-text-is-current-to), which is copied from it by hand.

**Add a new Act**

1. Put the PDF in `backend/data/raw/…` and pin it by sha256 in `law/ingestion/sources.py`.
2. Write an adapter in `law/ingestion/pdf_text.py` that returns `{section, chapter, text}` records (reuse `gazette_sections` if it is a Gazette print), with tests on a real excerpt.
3. Register it in `CRIMINAL_ACTS` or `EVERYDAY_ACTS` with its name, Status and **exact** expected count; load it in `load_criminal_codes` / `load_everyday_acts`.
4. Add alias spellings to `ACT_ALIASES` in `law/refs.py` so Queries can name it.
5. If it replaces an old Act, add a mapping-table parser and feed it to `apply_mappings`.
6. Add the Act and its aliases to the frontend's copy, `frontend/src/lib/act-names.json`; `backend/tests/law/test_frontend_names.py` fails until it matches `ACT_ALIASES`.
7. Add a verify check (for an everyday Act, `verify_everyday_acts.py` expects an entry in `PUBLISHED` or its own branch), record provenance in `backend/sources/*.json`, rebuild, and add Queries to `backend/evaluation/golden_set.json`.
8. An Act in force also needs an entry in `backend/sources/currency.json` and a row in section 1.3's table: `test_every_act_in_force_says_what_date_it_is_current_to` (in `test_act_patches.py`) fails without the entry.

**Tests:** `cd backend && pytest`. Law tests live in `backend/tests/law/`. Ingestion tests: `test_ingestion.py`, `test_criminal_ingestion.py`, `test_criminal_sources.py`, `test_everyday_ingestion.py`, the per-source adapter tests (`test_gazette_adapter.py`, `test_gazette_margin_notes.py`, `test_crpc_adapter.py`, `test_iea_adapter.py`, `test_ipc_kanoon_adapter.py`, `test_tpa_adapter.py`, `test_model_tenancy_adapter.py`, `test_everyday_gazette_adapter.py`, `test_contract_act_adapter.py`), the mapping tests (`test_mapping_table.py`, `test_bns_table.py`, `test_bsa_table.py`), `test_record_patches.py`, `test_act_patches.py`, `test_constitution_corrections.py`, `test_notes.py`, `test_compare.py`, `test_corpus_diff.py`, `test_verify_store.py`, `test_browse.py`, `test_refs.py`, `test_long_provisions.py` and `test_embeddings.py`. `test_constitution_endpoint.py`, `test_repeal_endpoint.py` and `test_everyday_endpoint.py` run `build()` and query the result through the API; `test_ready.py` covers the sample fixture and `REQUIRE_CORPUS`. The adapter and table tests mostly keep their PDF excerpts inline; shared JSON records are in `backend/tests/fixtures/`.

`test_criminal_sources.py`, `test_act_patches.py`, `test_notes.py` and `test_gazette_margin_notes.py` parse real PDFs, and `test_constitution_corrections.py` reads the real dataset (each such test is skipped when its file is absent). For the everyday Acts `test_gazette_margin_notes.py` checks one section of each Gazette print: `verify_everyday_acts.py` and the build's counts are what check the rest.

---

## 10. File map

| Path | Role |
|---|---|
| `backend/src/legallens/law/build_corpus.py` | CLI entry point: parse, report, embed in staging, swap |
| `backend/src/legallens/law/ingestion/sources.py` | Pinned dataset and PDF hashes; loaders for all Acts and mappings |
| `backend/src/legallens/law/ingestion/constitution.py` | Constitution parser, Part lookup, patch application |
| `backend/src/legallens/law/ingestion/criminal_codes.py` | `CRIMINAL_ACTS`, `parse_section_records`, `apply_mappings` |
| `backend/src/legallens/law/ingestion/everyday_acts.py` | `EVERYDAY_ACTS` |
| `backend/src/legallens/law/ingestion/pdf_text.py` | PDF text extraction and the per-source adapters |
| `backend/src/legallens/law/ingestion/india_code.py` | The adapter for India Code's own prints (the family Acts) |
| `backend/src/legallens/law/ingestion/mapping_tables.py` | NCRB corresponding-section table parsers |
| `backend/src/legallens/law/ingestion/record_patches.py` | Patch applier for section records (the IPC's and every Act's) |
| `backend/src/legallens/law/ingestion/notes.py` | Puts each note on its Provision |
| `backend/src/legallens/law/ingestion/compare.py` | Word-by-word comparison, for the verify scripts |
| `backend/src/legallens/law/ingestion/report.py` | Count ranges and the build's refusals |
| `backend/src/legallens/law/corpus.py` | Piece splitting, Chroma store, `get` / `search` / listing |
| `backend/src/legallens/core/embeddings.py` | `VoyageEmbedder` |
| `backend/src/legallens/law/refs.py` | Act aliases, reference formatting and parsing, `find_references` |
| `backend/sources/*.json` | Recorded patches, notes on Provisions, verification notes, accepted differences, and the date each Act's text is current to (`currency.json`) |
| `backend/data/raw/` | Source PDFs and dataset (gitignored) |
| `backend/data/chroma/` | Built Corpus (gitignored) |
| `backend/scripts/verify_*.py` | Checks of the parsed text against independent evidence, and of the built store against the parse |
| `backend/scripts/corpus_diff.py` | Which Provisions a change to parsers or sources touches |
| `backend/scripts/smoke_retrieval.py` | Retrieval check for Contract Act ss.27 and 74 on the built store |
| `backend/scripts/compare_embeddings.py` | Embedding-model comparison |
| `backend/scripts/deploy_image.py` | Builds the backend image, with the Corpus, for deployment |
| `scripts/deploy-wizard.sh` | Guided deployment; calls `deploy_image.py` |
| `backend/evaluation/golden_set.json` | Evaluation Queries, used to compare embedding models |
| `backend/fixtures/sample_provisions.json` | 3-Provision sample used when no Corpus is built |
