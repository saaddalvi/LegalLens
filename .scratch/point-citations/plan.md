# Point citations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** End each Point of an answer with a number for each source it rests on, check those numbers live, and measure how often they are right.

**Architecture:** The model returns an answer as Points, each naming its sources. The backend checks the names against what the model was shown, gathers the answer's Citations and Clause references from them, and returns `points` beside the existing `answer`. The frontend numbers the sources; the evaluation judges each claim against its own Point's Provisions.

**Tech Stack:** Python 3.14, FastAPI, Pydantic, LangChain with Gemini, pytest; Next.js 16, React 19, TypeScript, Tailwind 4, vitest.

**Spec:** `.scratch/point-citations/spec.md` (read it first; terms are in `GLOSSARY.md`)

## Global Constraints

- Work on a branch, not `main`. No new dependencies.
- Packages import one way only: evaluation → contracts → ask → law → core. The shared ask module knows nothing about Clauses.
- `AskResponse.answer` stays, as the Points' texts joined by a blank line. History, the cache and saved answers use it.
- An answer with no `points` (saved earlier, a refusal, a "cannot answer" message) looks exactly as it does today, except for the repeal date on source cards and in copied text.
- The Trust label rule does not change.
- Violet (`stamp`) is for Provision Markers only. Clause and web Markers are in `ink`.
- Never say that a Marker proves a Point.
- Contract text is never logged.
- `1 July 2024` applies only to the Indian Penal Code, the Code of Criminal Procedure and the Indian Evidence Act.
- Backend commands run from `backend/` with `.venv/bin/python`, frontend ones from `frontend/`. Contract conversation tests need the test Postgres (see `README.md`); a skipped run proves nothing.

## Review Focus

1. **A follow-up in a long conversation:** two answers on a page both have a [1]. Pressing the second opens the second answer's source. (Task 5)
2. **A saved conversation from before this change:** it loads and shows no Markers. (Tasks 2 and 5)
3. **A paragraph with a blank line inside it:** it stays one Point, so later Markers do not shift to the wrong paragraph. (Task 1)
4. **A web source id of 0, a negative one, or one past the end:** it is a source that was not shown, never a crash or the last source by accident. (Task 2)
5. **Every source of an answer is dropped:** the answer stays, its Trust label says nothing backs it, and it is not cached. (Task 2)

## Files

| File | Responsibility |
|---|---|
| `backend/src/legallens/core/models.py` | `ProvisionKey`, `Point`, `AskResponse.points`, `repeal_date` |
| `backend/src/legallens/core/llm.py` | `DraftPoint`, `Generation`, prompts and schemas |
| `backend/src/legallens/ask/citation_check.py` | `check_points` |
| `backend/src/legallens/ask/shared.py` | the check loop with its three outcomes, `Decisions` |
| `backend/src/legallens/ask/pipeline.py`, `contracts/answering.py` | build the response from checked Points |
| `backend/src/legallens/evaluation/answer.py` | the judge per Point, the new figures |
| `backend/src/legallens/evaluation/labels.py` (new) | the hand-label file: draw, read, compare |
| `frontend/src/lib/markers.ts` (new) | which number each source has |
| `frontend/src/lib/answer-text.ts` | numbers in copied text |
| `frontend/src/app/answer-view.tsx`, `clause-quote.tsx`, `citation-card.tsx`, `provision-notes.tsx` | Markers, numbered sources, the repeal date |

---

### Task 0: Baseline evaluation

Makes about 400 Gemini calls and takes 30 minutes or more. **Ask the user before running it.**

- [x] **Step 1:** Run `cp evaluation/report.md /tmp/pc-before.md && .venv/bin/python -m legallens.evaluate --report /tmp/pc-before.md` with `backend/.env` loaded into the environment. Expected: "Wrote /tmp/pc-before.md", few or no errored cases. Do not commit it. 
- [x] **Step 2:** The Contract and Follow-up prompts change too. Their baseline is the latest results in `evaluation/report.md`; note their run dates.

If the user declines Step 1, Task 8 compares with the 2026-12-18 run instead and says so.

**Result (2026-12-23, `gemini-3.5-flash-lite` with `gemini-3.1-flash-lite` as fallback):** all 41 cases scored in both modes. CRAG accuracy 78% (32 of 41), plain RAG 71%; 0% hallucinated Citations before blocking, nothing blocked. For Step 2: Follow-ups were last run on 2026-12-18 (`gemini-3.5-flash-lite`), Contracts on 2026-12-19 (`gemini-3.1-flash-lite`, no fallback). Task 8 uses the same model as each baseline.

---

### Task 1: The model returns Points

**Files:** Modify `core/models.py`, `core/llm.py`, `contracts/answering.py` (it uses `ContractGeneration`), `tests/conftest.py` and every test that builds a `Generation` or `ContractGeneration` (`git grep -nE '(Contract)?Generation\('` lists them). Test: `tests/core/test_llm_prompt.py`, `tests/contracts/test_contract_prompt.py`.

**Interfaces, produced:**

```python
# core/models.py
class ProvisionKey(BaseModel):
    act: str
    number: str

REPEAL_DATE = "1 July 2024"
def repeal_date(act: str) -> str | None: ...  # REPEAL_DATE for the three old codes, else None

# core/llm.py
class DraftPoint(BaseModel):          # as the model wrote it, unchecked
    text: str
    citations: list[ProvisionRef] = []
    clause_numbers: list[str] = []
    web_sources: list[int] = []       # ids as listed in the prompt, from 1

class Generation(BaseModel):          # replaces ContractGeneration too
    points: list[DraftPoint]
    # read-only properties, each without repeats, in order of first appearance:
    answer: str                       # texts joined by "\n\n"
    citations: list[ProvisionRef]
    clause_numbers: list[str]

# tests/conftest.py
def generation(answer, citations=(), clause_numbers=(), web_sources=()) -> Generation  # one Point
```

- [x] **Step 1: Write the failing tests** in `tests/core/test_llm_prompt.py`. Use a fake chat that returns a given `_LawOut` and records the prompt, as `Capture` does in `test_contract_prompt.py`.

```python
def test_a_point_keeps_its_own_sources_and_the_answer_joins_the_texts():
    # model output: "A." citing BNS 318; "B." citing BNS 318 and web source 1; "" citing BNS 1
    assert gen.answer == "A.\n\nB."
    assert [p.web_sources for p in gen.points] == [[], [1]]
    assert [c.number for c in gen.citations] == ["318"]

def test_a_blank_line_inside_a_point_does_not_split_it():
    # model output: one Point, text "A.\n\n  \nB."
    assert gen.points[0].text == "A.\nB."

@pytest.mark.parametrize("raw, text", [
    ("1. Report it.", "Report it."), ("2) Report it.", "Report it."),
    ("7.2 Notice is due.", "7.2 Notice is due."), ("2019 was the year.", "2019 was the year."),
])
def test_a_list_number_is_taken_off_a_point(raw, text): ...

def test_web_sources_are_listed_with_ids_from_1():
    assert '<web_source id="1" title=' in prompt and '<web_source id="2" title=' in prompt

def test_the_repeal_date_is_given_for_the_three_old_codes_only():
    assert repeal_date("Indian Penal Code") == "1 July 2024"
    assert repeal_date("Constitution of India") is None
    for prompt in (_PROMPT, _CONTRACT_PROMPT):
        assert 'marked "repealed" are no longer law since' not in prompt
```

- [x] **Step 2:** Run `.venv/bin/python -m pytest tests/core/test_llm_prompt.py -q`. Expected: FAIL on the missing names.
- [x] **Step 3: Implement.** The model fills in private schemas `_LawOut` and `_ContractOut`, each `points: list[...]` with a `to_generation()`. Their Point has `text`, `provisions: list[ProvisionRef]` and `web_sources: list[int]`; only the Contract one has `clause_numbers: list[str]`, so a Law answer is never asked for Clauses. `to_generation` strips each text, turns blank lines inside it into one newline, removes a leading list number (`^\d{1,2}[.)]\s+`) and drops Points with no text. Delete `_GenerationOut` and `ContractGeneration`.
- [x] **Step 4: Change both answering prompts** and the schema descriptions:
  - Drop every instruction to number paragraphs. Ask for a short lead-in, then one Point per paragraph, with no list numbers.
  - Replace "cite" instructions for the whole answer with: "For each point, name every source that states what the point says: Provisions by exact Act name and number, web sources by id[, Clauses by number]. Name only sources listed below. If no listed source states it, leave its sources empty. You may mention an old equivalent that is not listed, but never name it as a source."
  - `_WEB_NOTE`: web sources are named by id in `web_sources`, never as Provisions.
  - Repeal: "Provisions marked "repealed" are no longer law: say so ... The Indian Penal Code, the Code of Criminal Procedure and the Indian Evidence Act were repealed on 1 July 2024. Do not give that date for any other repealed Provision."
  - Keep every other rule, including the rules on personal advice, model Acts and untrusted text.
- [x] **Step 5:** Move the tests' fakes to `generation(...)`. Their assertions do not change. Run the whole backend suite: `.venv/bin/python -m pytest -q`. Expected: PASS with the Contract conversation tests run, not skipped.
- [x] **Step 6: Try the real model** (about 25 Gemini calls; ask the user first). From a throwaway script outside the repo, ask five Queries through the answerers' LLM calls and print each Point with its sources: one English, one Hindi, IPC 302, one web-only, and one on a sample Contract. Expected: Points that state law name a source, and no Point starts with a list number. If law comes back with no sources, fix the prompt before Task 2: everything after rests on this.
- [x] **Step 7:** Commit: "Have the model write answers as Points with their own sources".

**Result of Step 6 (2026-12-23):** five Queries, 19 Gemini calls. All 18 Points named a source, and every named source had been shown.

---

### Task 2: Check Points live, for Law answers

**Files:** Modify `core/models.py`, `ask/citation_check.py`, `ask/shared.py`, `ask/pipeline.py`, `ask/request_log.py`; `contracts/answering.py` only as far as the new loop signature needs. Test: `tests/ask/test_citation_check.py`, `test_answering.py`, `test_request_log.py`, `test_law_conversations.py`.

**Interfaces, consumed:** Task 1. **Produced:**

```python
# core/models.py
class Point(BaseModel):
    text: str
    citations: list[ProvisionKey] = []
    clauses: list[str] = []
    web: list[str] = []               # urls, each one of the answer's fallback_sources
class AskResponse: points: list[Point] = []

# ask/citation_check.py  (check_citations stays: the evaluation's guard uses it)
class CheckedPoints(BaseModel):
    points: list[Point]               # one per DraftPoint, same order; `clauses` left empty
    citations: list[Citation]         # shown and named, in order of first appearance
    hallucinated: list[ProvisionRef]  # not in the Corpus
    unshown: bool                     # a Provision or web source that was not shown was dropped
def check_points(points: Sequence[DraftPoint], *, corpus: Corpus,
                 provisions: Sequence[Provision], sources: Sequence[FallbackSource]) -> CheckedPoints

# ask/shared.py
CheckOutcome = Literal["ok", "unshown", "failed"]
def generate_checked[Generated, Checked](
    generate: Callable[[], Generated],
    check: Callable[[Generated], tuple[CheckOutcome, Checked]],
    *, stage, decisions, against_statutes: bool = True,
) -> tuple[Generated, Checked] | None
class Decisions: unshown_recheck: bool | None = None
```

The loop's rules:

| First try | Second try | Result |
|---|---|---|
| ok | not made | first |
| unshown | ok or unshown | second |
| unshown | failed | first (its bad source is already dropped) |
| failed | ok or unshown | second |
| failed | failed | None, `citation_blocked = True` |

`citation_recheck` is whether the first try **failed**, `unshown_recheck` whether it was **unshown**. With `against_statutes=False` (no Provision shown) the `citation_check` Stage is not named and `citation_recheck` stays None, so the Stages of a web-only answer and the evaluation's hallucination rate keep their meaning.

- [x] **Step 1: Write the failing tests.** In `test_citation_check.py`, with ART_21 shown, IPC_302 in the Corpus but not shown, and WEB as source 1:

```python
def test_a_shown_provision_and_web_source_are_kept_on_their_own_point(): ...
    # points[0].citations == [ART_21's key]; points[1].web == [WEB.url]; unshown False
def test_a_provision_in_the_corpus_that_was_not_shown_is_dropped():
    # points[0].citations == [], citations == [], hallucinated == [], unshown is True
def test_a_provision_not_in_the_corpus_is_hallucinated(): ...
def test_with_no_provision_shown_a_named_one_is_dropped_without_failing():
    # even IPC 420, not in the Corpus: hallucinated == [], unshown is False
@pytest.mark.parametrize("source_id", [0, -1, 2])
def test_a_web_source_id_that_was_not_listed_is_unshown(source_id): ...
    # points[0].web == [], unshown is True
```

In `test_answering.py`, with a fake that returns given Generations in turn. Its Corpus holds both Provisions, and its embedder or Grader setup must leave IPC 302 unshown (a Corpus with more than ten closer Provisions does):

```python
def test_an_unshown_source_is_rewritten_once_then_dropped_and_the_answer_kept():
    # two calls; answer text kept; points[0].citations == []; citation_blocked False;
    # unshown_recheck True; citation_recheck False
def test_a_rewrite_that_hallucinates_leaves_the_first_answer(): ...
def test_an_answer_left_with_no_source_is_labelled_none_and_not_cached(): ...
def test_a_web_only_answer_ties_its_points_to_web_sources():
    # points[0].web == [WEB.url], trust_label "fallback", citation_recheck None
def test_a_point_with_no_source_does_not_cause_a_rewrite(): ...
def test_a_cannot_answer_message_and_a_refusal_have_no_points(): ...
```

In `test_request_log.py`: `unshown_recheck` is logged as `True` only when it happened. In `test_law_conversations.py`: a stored payload without `points` reads back with `points == []`.

- [x] **Step 2:** Run those four files. Expected: FAIL.
- [x] **Step 3: Implement.** `_answer` in `pipeline.py` always passes a check, with `against_statutes=bool(provisions)`: "failed" if anything is hallucinated, else "unshown" if set, else "ok". It fills `points` from the check. `contracts/answering.py` returns "ok" or "failed" for its present boolean, for now.
- [x] **Step 4:** Run the whole backend suite. Expected: PASS.
- [x] **Step 5:** Commit: "Check that each Point's sources were shown to the model".

---

### Task 3: Check Points live, for Contract answers

**Files:** Modify `contracts/answering.py`. Test: `tests/contracts/test_contract_conversation.py`.

**Interfaces, consumed:** `check_points`, `generate_checked`, `Point` from Task 2.

- [x] **Step 1: Write the failing tests:**

```python
def test_a_point_names_its_clause_and_its_provision_apart():
    # two Points: Clause "3"; ART_21. points[0]["clauses"] == ["3"], points[1]["clauses"] == []
def test_a_clause_named_as_clause_3_is_read_as_3(): ...       # clause_number() still applies
def test_an_unshown_provision_is_dropped_but_an_unshown_clause_twice_blocks(): ...
def test_a_silent_contract_starts_with_a_point_that_has_no_source():
    # points[0]["text"] == CONTRACT_SILENT["en"], with no sources;
    # "\n\n".join(p["text"] for p in points) == answer
```

- [x] **Step 2:** Run the file. Expected: the four FAIL, and nothing is skipped.
- [x] **Step 3: Implement.** `checked` calls `check_points`, then fills each Point's `clauses` itself. "failed" for any unshown Clause or hallucinated Citation, else as `check_points` says.
- [x] **Step 4:** Run the whole backend suite. Expected: PASS.
- [x] **Step 5:** Commit: "Tie each Point of a Contract answer to its Clauses".

---

### Task 4: Number the sources, and copy them

**Files:** Create `frontend/src/lib/markers.ts`, `markers.test.ts`. Modify `ask-types.ts`, `corpus.ts`, `answer-text.ts`, `answer-text.test.ts`.

**Interfaces, produced:**

```ts
// ask-types.ts
export type Point = { text: string; citations: { act: string; number: string }[]; clauses: string[]; web: string[] };
// AskResponse gains: points?: Point[]

// markers.ts
export const clauseKey: (number: string) => string;       // "clause|7.2"
export const citationKey: (c: ProvisionKey) => string;    // "provision|" + provisionKey(c)
export const webKey: (url: string) => string;             // "web|https://..."
export function pointKeys(p: Point): string[];            // Clauses, then Provisions, then web
export function markerNumbers(points?: Point[]): Map<string, number>;
export function numberedFirst<T>(items: T[], keyOf: (t: T) => string, numbers: Map<string, number>): T[];
```

- [x] **Step 1: Write the failing tests.**

```ts
it("counts from 1 by first appearance, in one series, and keeps a source's number", () => {
  // Points: [BNS 318] / [Clause 7, BNS 318] / [web u]
  expect([...markerNumbers(points)]).toEqual([
    ["provision|Bharatiya Nyaya Sanhita|318", 1], ["clause|7", 2], ["web|https://u.test", 3]]);
});
it("numbers nothing without points", () => expect(markerNumbers(undefined).size).toBe(0));
it("puts sources with no number last, in their given order", () => { /* numberedFirst */ });
```

  In `answer-text.test.ts`: with Points, a Point reads `It is a crime. [1]`, one with two sources ends ` [1] [2]`, one with none is unchanged. A numbered source starts `[1] Bharatiya Nyaya Sanhita, Section 318` where it now starts `- `; an unnumbered one keeps `- `. A repealed old code's note reads ` (repealed on 1 July 2024; now ...)`, a repealed Article's keeps ` (repealed)`. The existing tests, which have no `points`, pass unchanged but for those that assert the old repeal note.
- [x] **Step 2:** Run `npm test -- markers answer-text`. Expected: FAIL.
- [x] **Step 3: Implement.** Add `repealDate(act: string): string | null` to `lib/corpus.ts`, mirroring `repeal_date` in the backend. Apply `numberedFirst` in all three lists.
- [x] **Step 4:** Run the same tests, then `npm run typecheck`. Expected: PASS.
- [x] **Step 5:** Commit: "Number an answer's sources and keep the numbers when it is copied".

---

### Task 5: Markers on screen

**Files:** Modify `answer-view.tsx`, `clause-quote.tsx`, `citation-card.tsx`, `provision-notes.tsx`. Test: `ask/ask-view.test.tsx`, `contracts/[id]/contract-conversation.test.tsx`.

**Interfaces, consumed:** Task 4.

- [x] **Step 1: Write the failing tests.** Marker names are `Source 1: Bharatiya Nyaya Sanhita, Section 103`, `Source 2: Your Contract, Clause 7` and `Source 3: <web title>`.

```tsx
it("ends each Point with a Marker that opens its source", async () => {
  // before the click the sources are folded; after it the card is aria-expanded, its text is
  // visible and its button has focus; a second click leaves it open
});
it("shows no Marker on a Point with no source", ...);
it("shows no Marker until the text has settled", ...);
it("shows an answer without points as before", ...);        // no button named /^Source \d/
it("keeps Provision names in the text as links beside the Markers", ...);
it("opens the second answer's own source when both answers have a [1]", ...);
it("shows Markers in a Hindi answer", ...);
it("moves to a web source's entry in the list without leaving the page", ...); // its link has focus
it("lists a source no Point names last, without a number", ...);
it("dates the repeal of an old code but not of an Article of the Constitution", ...);
```

  In the Contract test: a Clause Marker moves focus to that Clause's quote in the same answer.
- [x] **Step 2:** Run `npm test -- ask-view contract-conversation`. Expected: the new tests FAIL.
- [x] **Step 3: Implement.**
  - `RevealedParagraphs` draws a Point's Markers after its paragraph once settled. Points and paragraphs are matched by position; if their counts differ, draw no Markers rather than wrong ones.
  - Generalise `goToCitation` into one function that unfolds the sources, opens the card if the source is a Provision, scrolls, and moves focus. Every target id starts with `scope`.
  - A Marker is a `<button>` with `lang="en"`, at least 24 px square, that never wraps apart from the last word before it. Show the same number beside each source, hidden from screen readers there.
  - `ProvisionNotes` needs the Provision's `act`: "This Provision was repealed on 1 July 2024." for the old codes. `ReplacesNote` ends "..., repealed on 1 July 2024."
- [x] **Step 4:** Update the older tests that assert the undated repeal notices, which also show on the Act pages. Run `npm test`, `npm run typecheck` and `npm run lint`. Expected: PASS.
- [x] **Step 5:** Look at it in the running app, light and dark, at phone width and in Hindi: a Law answer, a web-only answer and a Contract answer. Fix what looks wrong.
- [x] **Step 6:** Commit: "Show which source backs each Point of an answer".

---

### Task 6: Judge each claim against its own Marker

**Files:** Modify `evaluation/answer.py`. Test: `tests/evaluation/test_evaluation.py`.

**Interfaces, consumed:** `Point`, `Decisions.unshown_recheck`, `repeal_date`. **Produced:**

```python
class ClaimVerdict(BaseModel):   # what the judge fills in
    claim: str
    point: int                   # from 1
    evidence: str
    support: Support             # by the Provisions that Point names, and no others
    other: str                   # another cited Provision that states the claim, or ""

Basis = Literal["marker", "none", "web"]
class JudgedClaim(ClaimVerdict):
    basis: Basis                 # Point names a Provision / nothing / web sources only
    cited: str                   # the Provisions its Point names, "; "-joined, or "none"

class CaseOutcome: claims: list[JudgedClaim] | None; response: AskResponse | None
                   unshown_recheck: bool | None; blocked: bool
```

| Report row | `Metrics` field | Meaning |
|---|---|---|
| Claims fully supported by their Marker | `marker_support_rate` | supported ÷ claims with basis marker |
| Claims with the wrong Marker | `wrong_marker_rate` | not supported but `other` set ÷ claims with basis marker |
| Claims with no source | `unsourced_claim_rate` | basis none ÷ claims with basis marker or none |
| Answers with an unsupported claim | `answers_with_unsupported_claim_rate` | answers with a claim of basis marker or none, unsupported and `other` empty |
| Claims resting on web sources only (not judged) | `web_only_claims` | a count |
| Answers rewritten for a source not shown | `unshown_recheck_rate` | |
| Answers blocked | `blocked_rate` | |

`marker_support_rate` replaces `claim_support_rate`.

- [x] **Step 1: Write the failing tests.**

```python
def test_the_judge_is_shown_which_provisions_each_point_names():
    # prompt holds "Point 1 (rests on: Constitution of India 21): ..." and "Point 2 (rests on: nothing): ..."
def test_the_judge_is_told_the_repeal_date_of_the_old_codes_only():
    # in the block of IPC 302 and of BNS 103 (supersedes it), not of a repealed Article
def test_an_answer_with_points_and_no_citations_is_judged(): ...
def test_refusals_and_blocked_answers_are_not_judged(): ...
def test_figures_for_a_mix_of_claims():
    # marker: supported; marker: partial; marker: unsupported with other set; none: unsupported;
    # web: unsupported
    assert m.marker_support_rate == 1 / 3 and m.wrong_marker_rate == 1 / 3
    assert m.unsourced_claim_rate == 1 / 4 and m.web_only_claims == 1
    assert m.answers_with_unsupported_claim_rate == 1.0
def test_a_wrong_marker_alone_is_not_an_unsupported_claim(): ...
def test_a_verdict_on_a_point_that_does_not_exist_counts_as_a_failed_judgement():
    # retried, then claims is None; the case keeps its other scores
def test_the_report_lists_every_weak_wrong_or_unsourced_claim_and_what_is_wrong(): ...
```

- [x] **Step 2:** Run the file. Expected: FAIL.
- [x] **Step 3: Implement.** Judge an outcome when `response.points` is not empty. The judge's prompt keeps its present rules on what is a claim and on using only the cited text. It writes `support` after `evidence`, and is told to leave `other` empty when the Point's own Provisions support the claim. Update the older faithfulness tests to the new fields; the test that only cited answers are judged is replaced.
- [x] **Step 4:** Run the whole backend suite. Expected: PASS.
- [x] **Step 5:** Commit: "Judge each claim against the Provisions its own Point names".

---

### Task 7: Hand labels

**Files:** Create `evaluation/labels.py`, `tests/evaluation/test_labels.py`. Modify `evaluation/runner.py`.

**Interfaces, consumed:** `JudgedClaim`, `CaseOutcome` from Task 6. **Produced:**

```python
def draw_claims(outcomes: list[CaseOutcome], *, size: int = 30, seed: int = 0) -> list[LabelItem]
def render_label_file(items) -> str
def read_labels(text: str) -> dict[str, Support | None]
def render_agreement(labels, verdicts: dict[str, Support], items) -> str
```

- `--draw-labels`, with the ordinary run, writes `evaluation/claims_to_label.md` (no verdicts) and `evaluation/claims_judged.json` (verdicts by id, plus the run date and model). It draws from the CRAG outcomes only, since that is the app, and only claims with basis marker: the others have no Provision to read.
- `--score-labels` compares the two and prints the result. It needs no keys and no Corpus.
- Each claim in the file, so that it can be filled in by someone who does not code. The law is quoted with `> ` on every line, so nothing in it is read as a label:

```
## c01
Question: ...
Point: ...
Claim: ...
Label:

> Bharatiya Nyaya Sanhita, Section 318
> In force; replaces Indian Penal Code 420 (repealed on 1 July 2024)
> (1) Whoever, by deceiving any person ...
```

  The line under the name is what the judge is told of the Provision's Status, replacement and repeal date. Both come from one helper: if the two saw different evidence, they would disagree for that reason alone.

  The file opens with how to fill it in: `supported` if the law below states the claim, `partial` if it states only part, `unsupported` if it does not. Use only the law shown, including the line under its name.

- [x] **Step 1: Write the failing tests.**

```python
def test_weak_claims_are_all_drawn_up_to_half_and_the_rest_at_random(): # 4 weak of 100 -> 4 + 26; 40 weak -> 15 + 15
def test_fewer_claims_than_asked_for_are_all_drawn(): ...
def test_the_file_never_shows_the_judges_verdict_and_ids_follow_the_shuffled_order(): ...
def test_the_label_file_gives_the_same_status_and_repeal_date_as_the_judge_sees(): ...
def test_labels_are_read_back_and_a_label_line_inside_the_law_is_ignored(): ...
def test_an_unknown_label_is_refused_with_its_id(): ...     # "c07: 'maybe' is not a label"
def test_agreement_is_given_for_each_verdict_with_every_disagreement_listed(): ...
def test_unlabelled_claims_are_counted_and_left_out(): ...   # "28 of 30 labelled"
def test_drawing_again_refuses_to_overwrite_a_file_that_has_labels(): ...  # before any Gemini call
```

- [x] **Step 2:** Run the file. Expected: FAIL.
- [x] **Step 3: Implement**, with no single overall agreement figure anywhere.
- [x] **Step 4:** Run the whole backend suite. Expected: PASS.
- [x] **Step 5:** Commit: "Compare the faithfulness judge with labels made by hand".

---

### Task 8: Documents, and the run after

**Main run done (2026-12-24, `gemini-3.5-flash-lite` with `gemini-3.1-flash-lite` as fallback, commit `0d549e2`):** CRAG accuracy 38 of 41 (baseline 32), plain RAG 34 (baseline 29); 0% hallucinated Citations, nothing blocked, no answer rewritten for a source not shown, no Trust label changed, no case failed. Not worse by Step 4's rule. `claims_to_label.md` holds 30 claims. The user chose to **skip the `--contracts` run**, so Contract answers have not been measured since they became Points. At the user's request Claude labelled the 30 claims, blind to the verdicts; this is not the human check of Step 6, so the sentence that the judge is not validated stays. The user also chose to **skip the `--follow-ups` run**, so Follow-up answers have not been measured since they became Points. Closed on 2026-12-24. Only the human labels of Step 6 are open.

**Before the runs (2026-12-24):** all code and documents are finished, reviewed and committed. Steps 3 to 6 are left. The user does not have enough Gemini requests for the runs yet, so **ask again before starting**. Notes for whoever runs them:

- Baseline to compare with: `.superpowers/sdd/plan/pc-before.md` (a copy of `/tmp/pc-before.md`, not in git) and the Result under Task 0.
- Use the models of each baseline: the main run as in `backend/.env`; `--follow-ups` with `GEMINI_MODEL=gemini-3.5-flash-lite` and no fallback; `--contracts` with `GEMINI_MODEL=gemini-3.1-flash-lite` and no fallback.
- Load `backend/.env`, then unset `DATABASE_URL`. For `--contracts` use the migrated `legallens_eval` database in the local `legallens-test-pg` container.
- Save stderr of all three runs. Blocked answers in the Follow-up and Contract runs show only there, as `citation_blocked`.
- Before comparing, check the report for cases that failed or could not be judged. A run cut short by the daily limit does not count.
- Do not show the user the claims table or `claims_judged.json` before the claims are labelled.

- [x] **Step 1:** Add **Point** and **Marker** to `GLOSSARY.md` as the spec defines them, and correct the **Decisions** entry (a source that was not shown can also force a regeneration).
- [x] **Step 2:** Bring these up to date: `API_ROUTES.md` (`points`), `pipeline.md` and `CONTRACTS.md` (the check, and the prompt rules), `DATA_FLOW.md` (step 7, and that web-only answers are now checked), `FRONTEND.md` (Markers), `evaluation.md` (new rows, how to label, and that figures are not comparable with earlier runs). Remove the limitation "The repeal date is applied too widely" from `pipeline.md`, `DATA_FLOW.md` and `INTERVIEW_GUIDE.md`. Commit.
- [x] **Step 3 (main run only; the user skipped the other two): Ask the user**, then run `.venv/bin/python -m legallens.evaluate --draw-labels`. Expected: the report, `claims_to_label.md` and `claims_judged.json` are written. Then run it with `--follow-ups` and with `--contracts` (needs `EVAL_DATABASE_URL`; never the production database).
- [x] **Step 4 (main run only):** Compare with Task 0: answer accuracy, the hallucination rate and answers labelled `none`. Compare the Follow-up and Contract results with their recorded ones. If accuracy falls by more than 2 cases, any answer is newly blocked, or more answers are labelled `none`, stop and show the user those cases before going on.
- [x] **Step 5:** Record the run in `evaluation.md`, keeping the sentence that the judge is not validated. Set the spec's status to `done` except for the labels. Commit.
- [ ] **Step 6: For the user** (the committed labels are Claude's and do not count; get the blank file back with `git checkout 8c58bb3 -- backend/evaluation/claims_to_label.md`; the user has since seen some verdicts, so a properly blind check needs another person or a new draw)**:** fill in `claims_to_label.md`, then run `--score-labels`. Only then may `evaluation.md` drop that sentence.
