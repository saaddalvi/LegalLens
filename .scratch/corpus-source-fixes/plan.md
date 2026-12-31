# Corpus Source Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every Provision in the Corpus carries the central law as it stands, says so when part of it is not in force, and a build fails when a known kind of defect comes back.

**Architecture:** One-off defects are fixed as recorded data, applied at build time, as the IPC's already are; only defects that follow a pattern are fixed in a parser. A new optional `note` on a Provision says what is not in force, apart from the statute's own words. Each task compares a fresh parse with the one before it, so a fix that touches any other Provision is seen at once. The Corpus is rebuilt once, at the end.

**Tech Stack:** Python 3.14, pypdf, Chroma, pytest, ruff; TypeScript, Next.js, vitest. No new dependency.

**Spec:** [spec.md](spec.md): the findings, the evidence and the sources with their hashes.

## Decisions

Each one can be changed at review.

1. **Law that is enacted but not in force gets a `note`, not a new Status.** A Status covers a whole Provision, and only sub-section (2) of BNS 106 is not in force. Leaving the words out would send a hit-and-run Query to the web. The note is English in both languages, like the Provision's text; only its label is translated.
2. **The Constitution stays on the open dataset plus patches.** About 45 Articles need an edit. A parser for the official PDF would put all 499 at risk. The official text to check against moves from May 2022 to May 2024, with the Gazette for what came later.
3. **The 106th and 107th Amendments are added from the Gazette**, with a note that no seat is reserved for women yet. The 107th has been in force only since 12 December 2026.
4. **Article 370 holds only the paragraph that is operative.** The old text leaves the Corpus.
5. **Section 106 of the Transfer of Property Act rests on two unofficial copies that agree.** India Code does not serve the Act.
6. **Schedules are documented as missing, not added.** That needs its own plan.
7. **Each Act in force is checked for later amendments before the rebuild** (Task 8). The audit had missed the 107th Amendment, so the others may have gaps too.
8. **One rebuild, at the end, and only after the user says yes.**

## Global Constraints

- Branch: `corpus-source-fixes`, from `main`. Commands run from `backend/` with its `.venv` active, unless a step says otherwise.
- A correction is data with a `reason`. One that no longer fits fails the build.
- `text` holds only the statute's words. Nothing of LegalLens's own goes in it.
- Layering (ADR 0008): `core` imports nothing from `law`, `ask` or `evaluation`.
- No live call to Gemini, Voyage or Tavily before Task 11.
- `main` has 2 ruff errors and 4 unformatted files. Leave them; add none.
- Tests that need the PDFs skip when `backend/data/raw/` lacks them, as `test_criminal_sources.py` does.

## Review Focus

1. A Provision read from the store built before this change has no `note`: it loads with `None` (Task 3).
2. An answer saved before this change has Citations with no `note`: it still opens (Task 3).
3. A Hindi reader who opens BNS 106 is warned as an English reader is (Task 3).
4. A State amendment block with no closing `[Vide …]` line stops the build, instead of dropping the rest of the Act (Task 4).
5. A correction whose text now appears twice, or not at all, stops the build and names the section (Tasks 2 and 6).

---

### Task 1: A script that shows which Provisions a change touches

**Files:**
- Modify: `backend/src/legallens/law/build_corpus.py:42-66, 90-115`
- Create: `backend/scripts/corpus_diff.py`
- Test: `backend/tests/law/test_corpus_diff.py`

**Interfaces:**
- Produces, in `legallens.law.build_corpus`:
  - `read_sources(raw_dir: Path, patches: Path) -> dict`: keyword arguments for `parse_all`
  - `parse_all(constitution_records, patches, criminal_codes=None, mappings=None, everyday_acts=None) -> list[Provision]`: what `build` does before `corpus.add`. `build` keeps its signature and calls it.
- Produces, in `scripts/corpus_diff.py`: `changes(before: list[Provision], after: list[Provision]) -> list[str]`

- [ ] **Step 1: Write the failing test**

```python
def test_changes_names_each_provision_and_what_differs():
    before = [p("1", text="a"), p("2", chapter="Chapter I"), p("3")]
    after = [p("1", text="b"), p("2", chapter="Chapter II"), p("4")]
    assert changes(before, after) == [
        "Act 1: text", "Act 2: chapter", "Act 3: removed", "Act 4: added",
    ]
```

- [ ] **Step 2: Run it.** `pytest tests/law/test_corpus_diff.py -v`. Expected: FAIL, no module `corpus_diff`. Load the script by path with `importlib`, as `scripts/` is not a package.
- [ ] **Step 3: Implement** the two functions and the script. `python scripts/corpus_diff.py save FILE` writes the parse as JSON; `python scripts/corpus_diff.py compare FILE` prints one line per change, then the total. Compare every field of `Provision`.
- [ ] **Step 4: Check it on the real sources.** `python scripts/corpus_diff.py save /tmp/corpus-0.json && python scripts/corpus_diff.py compare /tmp/corpus-0.json`. Expected: `0 changes`. Then `pytest tests/law`: all pass.
- [ ] **Step 5: Commit** as "Add a script that shows which Provisions a change touches".

**In every later task**, save a parse before starting, and compare at the end. The changed Provisions must be exactly the ones the task lists.

---

### Task 2: Corrections for any Act, and the two wrong sections

**Files:**
- Modify: `backend/src/legallens/law/ingestion/record_patches.py`, `backend/src/legallens/law/ingestion/sources.py:265-330`
- Create: `backend/sources/act_patches.json`
- Modify: `backend/sources/criminal_codes.json` (remove `accepted_differences.bnss.480`)
- Test: `backend/tests/law/test_record_patches.py`, `backend/tests/law/test_act_patches.py` (create)

**Interfaces:**
- Produces, in `record_patches`:
  - `replace_once(text: str, find: str, new: str, where: str) -> str`: the matching that replacements use today (any whitespace matches a space; exactly one match, else `ValueError` starting with `where`)
  - a fourth patch list, `endings`: `{"section", "text", "reason"}`. The section's text must end with `text`, whitespace-flexible; it is removed. Otherwise, or if nothing would be left, `ValueError` naming the section.
- Produces, in `sources`: `ACT_PATCHES: Path`; `load_criminal_codes(raw_dir, ipc_patches=IPC_PATCHES, act_patches=ACT_PATCHES)` and `load_everyday_acts(raw_dir, act_patches=ACT_PATCHES)`, which apply each Act's patches after its adapter.
- `act_patches.json` is `{"<act key>": {"source": "...", "replacements": [...], "endings": [...]}}`, with the keys of `CRIMINAL_ACTS` and `EVERYDAY_ACTS`. An unknown key is a `ValueError`. The IPC keeps its own file.

- [ ] **Step 1: Write the failing tests**

```python
def test_an_ending_is_removed_only_from_the_end():
    recs = [rec("23", "Void agreements are listed.\nVoid agreements")]
    out = apply_record_patches(recs, spec(endings=[{"section": "23", "text": "Void agreements"}]))
    assert out[0]["text"] == "Void agreements are listed."

@pytest.mark.parametrize("text", ["Void agreements are listed.", "Void agreements"])
def test_an_ending_that_does_not_fit_is_an_error(text):
    with pytest.raises(ValueError, match="23"):
        apply_record_patches([rec("23", text)], spec(endings=[{"section": "23", "text": "Void agreements"}]))

# test_act_patches.py, on the real sources
def test_a_tenancy_notice_need_not_expire_with_the_month():
    text = section("tpa", "106")
    assert "expiring with the end" not in text
    assert re.findall(r"(?m)^\((\d)\)", text) == ["1", "2", "3", "4"]
    assert "shall commence from the date of receipt of notice" in text

def test_bail_sub_sections_are_whole_and_in_order():
    text = section("bnss", "480")
    assert re.findall(r"(?m)^\((\d)\)", text) == ["1", "2", "3", "4", "5", "6", "7"]
    assert (
        "at the discretion of such officer or Court, on the execution by him of a bond "
        "for his appearance as hereinafter provided."
    ) in " ".join(text.split())

def test_patches_for_an_unknown_act_are_an_error(tmp_path): ...  # match="nonsuch"
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** `replace_once`, `endings` and the loading.
- [ ] **Step 4: Add the corrections** to `act_patches.json`.
  - `tpa` 106, five replacements that turn the old text into the one the 2002 Act substituted:
    - "In the absence" becomes "(1) In the absence", and "immoveable" becomes "immovable" in both places
    - "by six months' notice expiring with the end of a year of the tenancy" becomes "by six months' notice"
    - "by fifteen days' notice expiring with the end of a month of the tenancy. Every notice under this section must" becomes:

```text
by fifteen days' notice.
(2) Notwithstanding anything contained in any other law for the time being in force, the period mentioned in sub-section (1) shall commence from the date of receipt of notice.
(3) A notice under sub-section (1) shall not be deemed to be invalid merely because the period mentioned therein falls short of the period specified under that sub-section, where a suit or proceeding is filed after the expiry of the period mentioned in that sub-section.
(4) Every notice under sub-section (1) must
```

  - `bnss` 480, two replacements: put the whole of sub-section (2) where the stray "the execution by him of a bond for his appearance as hereinafter provided." now stands before (3), and remove the broken (2), from "(2) If it appears" to "Court, o n", before (6). Read the result against the page image of `bnss_gaz.pdf` page 145 and the NCRB copy.
- [ ] **Step 5: Verify.** `pytest tests/law` passes. `python scripts/verify_criminal_codes.py` prints no `FAIL` with the 480 exception gone. `corpus_diff.py compare` lists exactly Transfer of Property Act 106 and BNSS 480.
- [ ] **Step 6: Commit** as "Give the lease notice and bail sections their current text".

---

### Task 3: A note on a Provision that is not wholly in force

**Files:**
- Modify: `backend/src/legallens/core/models.py:39-62`, `backend/src/legallens/law/corpus.py:68-99`, `backend/src/legallens/core/llm.py:172-182, 330-342`, `backend/src/legallens/evaluation/answer.py:569-592`, `backend/src/legallens/law/build_corpus.py`
- Create: `backend/src/legallens/law/ingestion/notes.py`, `backend/sources/provision_notes.json`
- Modify: `frontend/src/lib/ask-types.ts:7-15`, `frontend/src/app/provision-notes.tsx`, `frontend/src/lib/answer-text.ts:18-26`, `frontend/src/lib/answer-words.tsx`, `GLOSSARY.md`
- Test: `backend/tests/law/test_notes.py` (create), `backend/tests/law/test_browse.py`, `backend/tests/core/test_llm_prompt.py`, `backend/tests/evaluation/test_evaluation.py`, `frontend/src/app/law/law-views.test.tsx`, `frontend/src/lib/answer-text.test.ts`

**Interfaces:**
- Produces: `note: str | None = None` on `Provision` and on `Citation` (`Citation(**provision.model_dump())` drops a field it does not have); `apply_notes(provisions: list[Provision], notes: list[dict]) -> list[Provision]` in `ingestion/notes.py`; `notes` as a new keyword of `parse_all` and a key of `read_sources`.
- `provision_notes.json` is a list of `{"act", "number", "note", "checked", "source"}`. A note for a Provision that does not exist, or two for one Provision, is a `ValueError`.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_note_is_stored_and_read_back(tmp_path): ...       # Corpus.add, then get().note == NOTE
def test_a_provision_stored_before_notes_has_none(tmp_path): ...  # upsert metadata with no "note" key; get().note is None
def test_a_note_for_a_missing_provision_is_an_error(): ...   # match="Bharatiya Nyaya Sanhita 999"

def test_the_prompt_gives_a_provisions_note_apart_from_its_text():
    assert GeminiLLM._format([provision("in_force", note="Sub-section (2) is not in force.")]) == (
        "[Act: Model Tenancy Act | Section: 11] (note: Sub-section (2) is not in force.) Deposit."
    )
```

```ts
it("shows a Provision's note in either language", ...)   // en: label "Note"; hi: label "टिप्पणी", note text with lang="en"
it("renders a citation saved without a note", ...)       // no note field: no role="note" element
it("copies the note with the Citation", ...)             // answerAsText contains "(Note: Sub-section (2) is not in force.)"
```

- [ ] **Step 2: Run them.** `pytest tests/law tests/core tests/evaluation`, and `npm test` from `frontend/`. Expected: the new ones FAIL.
- [ ] **Step 3: Implement the backend.** Store the note as `p.note or ""` and read it with `m.get("note") or None`. Do not embed it. In `provision_evidence`, add it to the Status line, so the judge knows what the model was told. Add this rule to the prompt after the one on "model" Provisions:

```text
A "note" on a Provision is LegalLens's own, not statute text. It says that part of the Provision
is not in force, or has no effect yet. Whenever you rely on that part, say so plainly, and never
state it as the law today.
```

- [ ] **Step 4: Implement the frontend.** `note?: string | null` on `Citation`. `ProvisionNotes` shows it in the same box as the model Act warning, under `words.note` ("Note" / "टिप्पणी"), with `lang="en"` on the text.
- [ ] **Step 5: Add the first note**, for Bharatiya Nyaya Sanhita 106, `checked` 2026-12-18: "Sub-section (2) is not in force: it was left out when this Act came into force on 1 July 2024. Sub-section (1) is in force."
- [ ] **Step 6: Define it in `GLOSSARY.md`**, after Status: "**Note**: LegalLens's own sentence on a Provision, saying that part of it is not in force or has no effect yet. Never part of its text."
- [ ] **Step 7: Verify.** Backend tests pass; `npm test`, `npm run typecheck` and `npm run lint` pass; `corpus_diff.py compare` lists exactly BNS 106 (note).
- [ ] **Step 8: Commit** as "Say when part of a Provision is not in force".

---

### Task 4: Parser fixes for defects that follow a pattern

**Files:**
- Modify: `backend/src/legallens/law/ingestion/pdf_text.py:162-228, 270-335, 351-372, 796-890`
- Test: `backend/tests/law/test_crpc_adapter.py`, `test_iea_adapter.py`, `test_contract_act_adapter.py`

- [ ] **Step 1: Write the failing tests**, on short real excerpts in the style of each file:

```python
# IEA and Contract Act
def test_a_state_amendment_is_left_out_and_the_act_goes_on(): ...
    # "STATE AMENDMENT" to "[Vide Chhattisgarh Act 25 of 2015, s. 14.] " is gone, no 114B, 115 follows whole
def test_a_state_amendment_that_never_closes_is_an_error(): ...   # match="STATE AMENDMENT"
def test_deleted_words_leave_no_stars(): ...    # "whole of India 3*** and" -> "whole of India and"; "\n7* * * * *" -> gone; "2[ 3***]" -> gone
def test_a_spaced_amendment_mark_is_dropped(): ...  # "representative of 10 [the Central Government]" -> "representative of the Central Government"
def test_a_footnote_digit_after_a_full_stop_is_dropped(): ...  # Contract Act: "joint promisors.1" -> "joint promisors."
# CrPC
@pytest.mark.parametrize("line, chapter", [
    ("2[CHAPTER VIIA ", "Chapter VIIA"), ("1[CHAPTER XXIA ", "Chapter XXIA"), ("CHAPTER XXXVI1 ", "Chapter XXXVI"),
])
def test_a_chapter_heading_with_an_amendment_mark_starts_a_chapter(line, chapter): ...
def test_a_line_of_digits_inside_a_page_is_kept(): ...   # " 358  " stays; a first line "139 " is dropped
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** Each rule was tried on a copy of the code on 28 December 2026 and gave the changes in Step 4.
  - **State amendments** (IEA, Contract Act): once `lines` is built, drop from a line starting `STATE AMENDMENT` to the next line that starts `[Vide` and ends `]`, inclusive. Raise if there is none. The CrPC keeps its own rule.
  - **Stars** (IEA, CrPC): remove `\s?\d*\s?\*(?:\s*\*)*\.?(?=[\s,:;\]]|$)` before the brackets are tidied. The `]` matters: Evidence Act 1 and CrPC 416 have the stars just inside a bracket.
  - **Spaced marks** (`_tidy_iea`): the digits before `[` may be followed by one space.
  - **Contract Act digits**: also remove `(?<=[a-z]\.)\d{1,2}(?=\n|$)`.
  - **CrPC chapters**: a pattern of its own, `^(?:\d+\[)?CHAPTER\s+([IVXL]+[A-Z]{0,2})\d?\s*$`. Leave `_CHAPTER` alone: the Gazette Acts use it.
  - **CrPC page numbers**: a line of digits is one only if it is the page's first line that is not blank.
- [ ] **Step 4: Verify.** `pytest tests/law` passes, and `corpus_diff.py compare` lists exactly:
  - text: IEA 1, 26, 37, 57, 79, 85, 86, 114A, 155; Contract Act 5, 44, 45, 55, 56, 64, 68, 161; CrPC 1, 18, 105, 110, 125, 176, 265, 320, 347, 416, 466
  - chapter: CrPC 105A–105L (now Chapter VIIA), 265A–265L (XXIA), 467–473 (XXXVI)
- [ ] **Step 5: Commit** as "Leave State amendments and amendment marks out of the statute text".

---

### Task 5: Stray headings and leftover notes

**Files:**
- Modify: `backend/sources/act_patches.json`, `backend/sources/ipc_patches.json`
- Modify: `backend/sources/criminal_codes.json` (`trailing_heading`), `backend/scripts/verify_everyday_acts.py:81` (`TRAILING_HEADING`)
- Test: `backend/tests/law/test_act_patches.py`

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.parametrize("act, number, last_words", [
    ("contract", "23", "under the Indian Penal Code (45 of 1860)."),
    ("bsa", "50", "reputation or disposition has been shown."),
    ("iea", "16", "through the Dead Letter Office, are relevant."),
    ("osh", "58", "or any class of contractors."),
    ("mta", "40", "the question of title or ownership of premises."),
    ("ipc", "95", "would complain of such harm."),
])
def test_a_section_ends_with_its_own_words(act, number, last_words): ...
```

- [ ] **Step 2: Run it.** Expected: FAIL for all six.
- [ ] **Step 3: Add the `endings`.** Each section below ends in a heading that belongs to what follows. Print the section, copy the heading as it stands, and give the reason "Heading of what follows, printed in the text column".

| Act | Sections | Ends in |
|---|---|---|
| `contract` | 23, 39, 45, 50, 58, 61, 171, 179, 189, 195, 200, 210, 221, 225 | a sub-heading, from "Void agreements" to "Effect of agency on contracts with third persons" |
| `bsa` | 3, 14, 25, 27, 32, 33, 38, 45, 73, 77 | a sub-heading, from "Closely connected facts" to "Presumptions as to documents" |
| `bsa` | 2, 50, 103 | "PART II"; "PART III ON PROOF"; "PART IV PRODUCTION AND EFFECT OF EVIDENCE" |
| `bsa` | 170 | "THE" |
| `iea` | 16, 31, 33, 38, 39, 44, 51, 73A, 78 | a sub-heading in capitals, from "ADMISSIONS" to "PRESUMPTIONS AS TO DOCUMENTS" |
| `osh` | 58, 65, 66, 73, 77, 78, 91 | "PART II INTER-STATE MIGRANT WORKERS" to "PART VIII PLANTATION" |
| `mta` | 40 | "barred in respect of certain matters." |
| `ipc` | 95 | "Of the Right of Private Defence" |
| `ipc` | 153AA, 153B, 166A, 174A | the "Ins. by Act …" note (153AA keeps its "]", which closes a bracket) |

- [ ] **Step 4: Add the `replacements`.**

| Act | Section | Change |
|---|---|---|
| `mta` | 19, 35, 38 | drop "of violation of duties." before (f); "Rent Court Rent Tribunal" before (e); "order" between "by––" and (a) |
| `iea` | 1, 3, 5, 25, 26, 30 | drop the footnote digits: "affidavits 8"; "Judges 9", "Magistrates 10", "A writing 3", "3Words"; "Procedure 5" twice; "police-officer 3"; "Magistrate 4"; "the offence.2" |
| `contract` | 225 | "injurycaused" becomes "injury caused" |
| `ipc` | 376 | drop the note "(Subs. by Act 22 of 2018 … (w.e.f. 21-4-2018)", and start "(2) Whoever" on a new line |
| `ipc` | 216B | put back the start of the repeal note, "[Definition of “harbour” in sections 212, 216 and 216A.] Rep. by the", from `ipc_ik.pdf` page 57 |
| `crpc` | 378 | "under clause (a) or an order" becomes "under clause (a)] or an order", in both places |
| `ss` | 41 | "dependant or disablement benefit" becomes "dependants' benefit or disablement benefit" (corrigenda, 29-9-2020) |
| `ss` | 53 | "(Condition of Service)" becomes "(Conditions of Service)" (corrigenda) |
| `ss` | 142 | "Aadhaar (The Targeted Delivery" becomes "Aadhaar (Targeted Delivery" (corrigenda) |
| `ss` | 154 | "competnet" becomes "competent" |

- [ ] **Step 5: Empty the exceptions.** `trailing_heading` goes from `criminal_codes.json` and `TRAILING_HEADING` from `verify_everyday_acts.py`, with the code that reads them.
- [ ] **Step 6: Verify.** `pytest tests/law` passes; both statute verify scripts are clean (update `ipc_verification` if a section changes list); `corpus_diff.py compare` lists exactly the sections in the two tables.
- [ ] **Step 7: Commit** as "Drop the headings and notes left at the end of sections".

---

### Task 6: Find the official words our Constitution lacks

**Files:**
- Create: `backend/src/legallens/law/ingestion/compare.py`
- Modify: `backend/scripts/verify_constitution.py`, `backend/scripts/verify_criminal_codes.py:60-95`, `backend/src/legallens/law/ingestion/constitution.py:59-92`
- Test: `backend/tests/law/test_compare.py` (create), `backend/tests/law/test_ingestion.py`

**Interfaces:**
- Produces, in `compare`: `words(text) -> list[str]`, `recall(ours, official) -> float`, `lost_words(ours, official) -> list[str]`, moved from the two scripts that each have a copy (the NCRB page-footer clean-up stays in its script); and `lost_text(ours, official) -> list[str]`: `lost_words` without the runs made only of footnote marks, that is of `\d{1,2}[a-z]?` or single letters.
- Produces a third patch op in `constitution.py`: `{"op": "edit", "number", "find", "replace", "reason"}`, using `replace_once` from Task 2. Several edits to one Article apply in order.

- [ ] **Step 1: Write the failing tests**

```python
def test_lost_text_ignores_footnote_marks_but_not_numbers_of_articles():
    assert lost_text("under article shall", "under 2 article 331 shall") == ["331"]

def test_an_edit_changes_only_the_words_it_names(): ...
def test_an_edit_that_fits_nowhere_or_twice_is_an_error(): ...    # match="Article 19"
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** In `verify_constitution.py`:
  - the PDF argument defaults to `data/raw/coi_2024.pdf`, and its hash is checked against the spec's
  - ignore contents-list numbers above 395 (the 2024 edition yields a "1950")
  - fail when `lost_text` finds anything in an Article that `accepted_missing_words`, a new object in `constitution_patches.json`, does not list with a reason
  - skip both checks for the Articles in `not_in_edition`, another new object there, which gives the reason for each: the text is newer than the edition, or the edition prints it only in a note. Task 7's tests prove those instead.
- [ ] **Step 4: Download `coi_2024.pdf`, `a106.pdf` and `a107.pdf`** from the spec's addresses to `backend/data/raw/`, and check the hashes. Then run `python scripts/verify_constitution.py`. Expected: it fails and lists, among others, 19, 35, 81, 168, 239AA, 240, 248, 249, 250, 269, 270, 271, 366, 368 and 371D. That list is Task 7's work.
- [ ] **Step 5: Commit** as "Check the Constitution for official words we lack".

---

### Task 7: Correct the Constitution

**Files:**
- Modify: `backend/sources/constitution_patches.json`, `backend/sources/provision_notes.json`
- Test: `backend/tests/law/test_constitution_corrections.py` (create)

- [ ] **Step 1: Write the failing test**, on the real dataset

```python
@pytest.mark.parametrize("number, words", [
    ("19", "to form associations or unions or co-operative societies;"),
    ("35", "make laws for prescribing punishment for the acts referred to in sub-clause (ii);"),
    ("81", "article 331"), ("248", "Subject to article 246A"), ("270", "(1B)"),
    ("366", "(12A)"), ("366", "(26C)"), ("371D", "State of Telangana"), ("239AA", "(bc)"),
    ("330A", "(3) As nearly as may be, one-third"), ("332A", "Legislative Assembly of every State"),
    ("334A", "after the first delimitation exercise undertaken upon the commencement"),
    ("54", "Union territory of Jammu and Kashmir"), ("55", "until the year 2051"),
    ("81", "not more than eight hundred and fifteen members"), ("81", "not more than thirty-five members"),
    ("82", "in accordance with article 334A"), ("170", "not more than six hundred and fifty"),
    ("330", "until the year 2051"), ("332", "takes effect after the year 2051"),
    ("370", "All provisions of this Constitution, as amended from time to time"),
])
def test_the_constitution_has_the_official_words(number, words): ...   # whitespace collapsed

def test_article_370_no_longer_has_its_old_clauses(): ...   # "article 238" and "Constituent Assembly" not in its text
def test_no_article_keeps_a_footnote_mark(): ...            # no r"\b\d{1,2} ?\["; every "[" has its "]"

@pytest.mark.parametrize("number, gone, present", [...])     # one row for every correction in Step 4
def test_a_wrong_word_is_gone_and_the_right_one_is_there(number, gone, present): ...
    # e.g. ("372", "brining", "bringing"), ("273", "Orissa", "Odisha"), ("101", " or 5", "article 102, or")
def test_the_womens_seats_articles_say_they_have_no_effect_yet(): ...   # note set on 239AA, 330A, 332A
```

- [ ] **Step 2: Run it.** Expected: FAIL.
- [ ] **Step 3: Add the missing words**, as `edit`s unless marked. Copy them from the page given of `coi_2024.pdf`, without footnote marks and brackets.

| Article | Page | Change |
|---|---|---|
| 19(1) | 40 | (c): add "or co-operative societies"; (e): add "and" at the end |
| 35(a) | 51 | add "and Parliament shall, as soon as may be after the commencement …", 27 words |
| 64, 82, 142 | 60, 69, 96 | "Council of the States" at its first mention; "House of the People" in (i); "or" before "order so made" |
| 81 | 68 | add "331" after "article" |
| 168 | 107 | add "Tamil Nadu, Telangana" |
| 239AA | `a106.pdf`, 2 | add (2)(ba), (bb) and (bc) |
| 240 | 148 | (c) becomes "Dadra and Nagar Haveli and Daman and Diu"; (d) goes |
| 248, 249, 250 | 177, 177, 178 | add "Subject to article 246A,"; "goods and services tax provided under article 246A or", twice |
| 269, 270, 271 | 185, 186, 187 | add "except as provided in article 269A"; "269A" to the list, (1A) and (1B); "except the goods and services tax under article 246A," |
| 366 | 255, 257 | add (12A), (26A), (26B) and (26C) |
| 368 | 259 | (a) becomes "article 54, article 55, article 73, article 162, article 241 or article 279A; or" |
| 371D | 268, 269 | the wording for Andhra Pradesh and Telangana, five places |
| 330A, 332A | `a106.pdf`, 2 | `add` |
| 370 | 402 | `replace` with the one operative paragraph, without its leading "370." |

  Then apply the 107th Amendment. `a107.pdf` states each change as the words to replace and their replacement, so make one `edit` for each: 54 (which also gives "Puducherry"), 55, 81, 82, 170, 330 and 332. In 332(3A) our text has "readjustment" where the Act quotes "re-adjustment". `add` 334A as section 9 of that Act prints it, not as the 106th did.
- [ ] **Step 4: Correct the wrong and repeated words.** An `edit` that removes a mark such as `1 [` also removes the bracket that closes it.
  - Footnote marks: 19, 31A, 31C, 55, 81, 164, 172, 276, 304, 330, 341 and 371B (`N [`); 101 ("or 5"), 190 ("rules1"), 217 ("High Court 3"), 342 ("State 4", "notification6") and 372 ("order1").
  - Half of a bracket pair: 16 (two), 19 (clauses 2 and 3), 31A, 80 (two), 102, 128, 134, 145, 158, 240, 246A, 269, 341, 368, 371 and 394A. Remove it.
  - Repeats: 101 ("his seat shall thereupon become vacant:"), 170 ("published"), 148 ("the"), 243ZK ("term of the").
  - Typing errors: 372 ("brining", "contiue"), 338B ("it any").
  - One word: 221, 243ZL, 243ZO, 335, 338A, 361B. Take the official word unless the page itself has the typing error.
  - Names: "Odisha" in 164 and 273.
- [ ] **Step 5: Add the notes**, `checked` with the day you do this. Check first that no delimitation under the 2026 Act has been completed; if one has, the notes are wrong.
  - 330A and 332A: "In force since 16 April 2026, but no seat is reserved yet. Under Article 334A, the reservation starts after the first delimitation undertaken since 12 December 2026."
  - 239AA: "Clause (2)(ba), (bb) and (bc), on seats for women, have been in force since 16 April 2026, but no seat is reserved under them yet. Under Article 334A, the reservation starts after the first delimitation undertaken since 12 December 2026."
- [ ] **Step 6: Correct the file's own notes.** `verified_against` names the May 2024 edition. The note that Article 370 "matches the official text" says instead what it now holds and why. `accepted_missing_words` lists 60, 69 and 159 (the oath prints two forms of words side by side), 127, 224 and 224A (the 99th Amendment was struck down) and 243ZL (an Act citation). `not_in_edition` lists 54, 55, 81, 82, 170, 330, 332 and 334A (the 107th Amendment) and 370 (operative text only in Appendix III).
- [ ] **Step 7: Verify.** `python scripts/verify_constitution.py` exits 0. Read by hand the eight Articles whose headings it cannot find: 31D, 32A, 238, 239A, 268A, 329A, 359A and 371I. `corpus_diff.py compare` lists only Articles named in this task. The Constitution now has 502 Provisions.
- [ ] **Step 8: Commit** as "Bring the Constitution up to the 107th Amendment".

---

### Task 8: Check that every Act in force is current

**Files:**
- Create: `backend/sources/currency.json`
- Modify: `backend/sources/act_patches.json`, `backend/sources/provision_notes.json`, if anything is found
- Test: `backend/tests/law/test_act_patches.py`

The Acts: BNS, BNSS, BSA, Contract Act, Consumer Protection Act, Chapter V of the Transfer of Property Act, and the four Labour Codes. The Model Tenancy Act is a template, and the repealed codes no longer change.

- [ ] **Step 1: Search for amending Acts and commencement notifications** for each, from the date of its source to today: the Gazette, India Code, PRS India and the Legislative Department. Look also at Acts that amend many others at once, such as the Jan Vishwas Acts, and at whether BNS 106(2) has been started. Read the amending text itself; a press report is only a lead.
- [ ] **Step 2: Record the result** in `currency.json`: `{"act", "current_to", "checked", "sources": [...], "amendments": [...]}`, one entry for each Act in force, the Constitution included (`current_to` 2026-12-12). Where nothing could be confirmed, say so in the entry instead of giving a date.
- [ ] **Step 3: Report to the user** what was found, before changing anything. A change to up to about ten sections is corrected here, through `act_patches.json` or a note, with a test for each section as in Task 2. A larger one gets its own plan.
- [ ] **Step 4: Add the test** `test_every_act_in_force_says_what_date_it_is_current_to`: the Acts in `currency.json` are exactly those with an `in_force` Provision in the parse.
- [ ] **Step 5: Verify.** `pytest tests/law` passes, and `corpus_diff.py compare` lists only the sections named in the report.
- [ ] **Step 6: Commit** as "Record the date each Act's text is current to".

---

### Task 9: Make the build refuse these defects

**Files:**
- Modify: `backend/src/legallens/law/ingestion/report.py`, `backend/scripts/verify_criminal_codes.py`, `backend/scripts/verify_everyday_acts.py`
- Create: `backend/scripts/verify_store.py`
- Test: `backend/tests/law/test_ingestion.py`

**Interfaces:**
- Produces, in `report`: `out_of_order(text: str) -> bool`. It looks at lines that start `(<number>)`, but only where the line before ends in one of `. ; : — – -`, or there is none, so that a wrapped "sub-section / (2)" does not count. True if a number is lower than the one before it and is not 1. On the Corpus of 28 December 2026 this is true of BNSS 480 only.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("text", ["STATE AMENDMENT\nUttar Pradesh", "x\n[Vide Act 1]", "more than 4 [five hundred]", "any other law]which"])
def test_the_report_flags_text_that_is_not_the_acts_own(text): ...

def test_the_report_flags_sub_sections_out_of_order():
    assert out_of_order("(1) a.\n(3) b.\n(2) c.")
    assert not out_of_order("(1) a.\n(3) under sub-section\n(2) of this Act.")
    assert not out_of_order("(1) a.\n(2) b.\n(1) a list of its own.")
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** `build_report` warns on `STATE AMENDMENT|\[Vide|\b\d{1,2} ?\[`, on a `[` or `]` without its pair, and on `out_of_order`. A warning already stops the store from being replaced.
- [ ] **Step 4: Check sentence endings in all 14 statutes**, not only the Gazette's. The accepted ones go in the sources files with a reason: IPC 13, 15, 16 and 163 (repeal notes) and 326B, 376 and 376AB (no full stop in the print); IEA 15 (the same).
- [ ] **Step 5: Write `scripts/verify_store.py [--store PATH]`.** It compares every field of every Provision in the store, `note` included, with a fresh `parse_all`, prints the differences and exits 1 if there are any. It makes no Voyage call.
- [ ] **Step 6: Verify.** `pytest` passes in full; both statute verify scripts are clean; `corpus_diff.py compare` shows 0 changes; `verify_store.py` on today's store lists the Provisions changed in Tasks 2 to 8.
- [ ] **Step 7: Commit** as "Refuse a build with State amendments or sub-sections out of order".

---

### Task 10: Say what the Corpus holds

**Files:**
- Modify: `README.md:66-90, 412-420`, `docs/guides/INGESTION.md`, `docs/guides/DATA_FLOW.md:35-40`, `docs/guides/INTERVIEW_GUIDE.md:68, 110`, `backend/sources/everyday_acts.json`, `backend/src/legallens/law/ingestion/everyday_acts.py:12-18`, `backend/src/legallens/law/ingestion/report.py:16`

- [ ] **Step 1: Add to the README's Limits:** Schedules are left out, so the Corpus cannot say which offences are bailable or which court tries them; each Act is current to the date in INGESTION.md, not to today.
- [ ] **Step 2: Update INGESTION.md:** the `edit` and `endings` operations, `act_patches.json` and `provision_notes.json` (section 4); the new build checks and scripts (section 5); what is still not verified, from the spec; the date each Act is current to, from `currency.json`; the `note` in what is stored (section 6.2); how to record a note (section 9).
- [ ] **Step 3: Correct the Labour Codes' dates** in `everyday_acts.json` and `everyday_acts.py`: the Social Security Code came into force in stages, section 142 on 3 May 2021, parts of 15, 16, 143 and 164 on 3 May 2023 (S.O. 2060(E)), and the rest on 21 November 2025.
- [ ] **Step 4: Update the counts** from 499 to 502 and from 3,693 to 3,696 wherever they describe the Corpus today. Leave them where they record a past run: ADR 0007 and `evaluation.md`.
- [ ] **Step 5: Verify.** `grep -rnE "3,693|\b499\b" ../README.md ../docs` shows only those past runs and the IPC's section 499. `pytest` still passes.
- [ ] **Step 6: Commit** as "Document what the Corpus leaves out".

---

### Task 11: Rebuild

**Ask the user before Step 2 and again before Step 5.** The rebuild calls Voyage for about 80 minutes on the free tier.

- [ ] **Step 1: Run every check once more:** `pytest`, the three `verify_*` source scripts, and `npm test` from `frontend/`. All clean.
- [ ] **Step 2: Build beside the live store:** `python -m legallens.build_corpus --out data/chroma-next`. Expected: `Built Corpus at … (3696 Chunks stored)` and no `WARNING`.
- [ ] **Step 3: Check it.** `python scripts/verify_store.py --store data/chroma-next` finds no difference. `CHROMA_PATH=data/chroma-next python scripts/smoke_retrieval.py` passes. `CHROMA_PATH=data/chroma-next python -m legallens.evaluate --retrieval` is no worse than the retrieval figures in `evaluation/report.md`; that run replaces its section of the report, so review the change before keeping it. Task 3 changed the answering prompt, so ask the user whether to run the full evaluation too; it also calls Gemini and Tavily.
- [ ] **Step 4: Swap,** with the local backend stopped: `mv data/chroma data/chroma.before-source-fixes && mv data/chroma-next data/chroma`. Then ask in the app about ending a monthly tenancy, bail in a non-bailable case, a hit and run, Article 370, and seats for women in the Lok Sabha, and read the five answers.
- [ ] **Step 5: Go live** with a new image: `python scripts/deploy_image.py IMAGE --push`. The store is baked into it, so production keeps the old text until then.
