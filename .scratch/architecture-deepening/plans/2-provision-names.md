# Provision Names Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One module knows how a Provision is named, so "Article 21" is looked up directly.

**Architecture:** `law/refs.py` gains the Constitution and Articles, and the evaluation drops its own rules. The frontend keeps its copy of the Acts and aliases in one JSON file that a backend test compares with the original.

**Tech Stack:** Python 3.14, pytest, TypeScript, Vitest.

**Spec:** `.scratch/architecture-deepening/spec.md`, change 2

## Global Constraints

- The JSON schema of `ProvisionRef` stays exactly as it is: Gemini is sent it.
- For Queries that name no Article, `find_references` returns what it does today, apart from the "Act, section N" form.
- The stored reference form `"<Act> <number>"` (`format_ref`, `split_refs`) does not change: the built Corpus holds it.
- No evaluation run without the user's go-ahead.
- Branch: `provision-names`, from `main` with change 1 merged. Before starting: `docker start legallens-test-pg`.

## Review Focus

1. "Article 137 of the Limitation Act": the Constitution's Article 137 is not put before the search results (Task 2).
2. "Article 19(1)(a)", with its clause, finds Article 19 (Task 2).
3. A name copied from the app's own screen and pasted into a Query is found, for every Act (Task 2).
4. "IPC article 302" means the IPC only, not also Article 302 (Task 2).
5. Two Provisions listed with a comma, as in "section 302 IPC, section 103 BNS": no third one is made up from the first Act and the second number (Task 2).
6. An Act added to the backend alone fails a test, instead of silently losing its links on screen (Task 3).

---

### Task 1: One name for the Constitution, one written form, one type

No behaviour changes in this task.

**Files:**
- Modify, under `backend/src/legallens/`: `law/refs.py`, `core/llm.py:13-20`, `law/ingestion/constitution.py:8`, `evaluation/labels.py:44-46`, `evaluation/answer.py`, `evaluation/followup.py`, `evaluation/retrieval.py`
- Test: `backend/tests/law/test_refs.py`, `backend/tests/core/test_llm_prompt.py`

**Interfaces:**
- Produces, in `legallens.law.refs`: `CONSTITUTION = "Constitution of India"` and `provision_name(act: str, number: str) -> str`
- Produces, in `legallens.core.llm`: `class ProvisionRef(ProvisionKey)`, with the same two described fields

- [x] **Step 1: Write the tests.**

```python
# test_refs.py
def test_a_provision_is_named_as_the_app_writes_it():
    assert provision_name("Constitution of India", "21A") == "Constitution of India, Article 21A"
    assert provision_name(BNS, "103") == "Bharatiya Nyaya Sanhita, Section 103"

# test_llm_prompt.py
def test_the_schema_gemini_fills_in_for_a_provision_is_unchanged():
    assert issubclass(ProvisionRef, ProvisionKey)
    assert ProvisionRef.model_json_schema() == {
        "title": "ProvisionRef",
        "type": "object",
        "required": ["act", "number"],
        "properties": {
            "act": {"title": "Act", "type": "string", "description":
                "The Act name exactly as listed after 'Act:', without the number"},
            "number": {"title": "Number", "type": "string", "description":
                "Exactly one Provision number as listed after 'Section:' (e.g. 35 or 498A); "
                "one Citation per Provision, never a list"},
        },
    }
```

- [x] **Step 2:** Run both files. Expected: FAIL, on the missing `provision_name` and on `issubclass`.
- [x] **Step 3: Implement.**
  - `ProvisionRef` gets no docstring, because pydantic would put it in the schema. Say why it exists in a comment above it.
  - `constitution.py` uses `from ..refs import CONSTITUTION as ACT`.
  - `labels._law` uses `provision_name`.
  - In `evaluation/`, `expected_provisions`, `ExpectedRank.provision` and similar fields become `ProvisionKey`. The one exception is the list built for `check_citations` in `_evaluate_case`, which stays `ProvisionRef` because `CitationCheckResult` validates that type.
- [x] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass, none skipped.
- [x] **Step 5:** Commit: `Name a Provision in one place in the backend`

### Task 2: Read Articles

**Files:**
- Modify: `law/refs.py`, `evaluation/answer.py:208-240`
- Test: `backend/tests/law/test_refs.py`; create `backend/tests/ask/test_retrieval.py`
- Docs: `docs/guides/pipeline.md` (section 3 "Explicitly named Provisions", and section 8)

**Interfaces:**
- Consumes: `CONSTITUTION`, `provision_name` (Task 1); `legallens.ask.retrieval.retrieve` (change 1)
- Produces: `find_references(query: str) -> list[tuple[str, str]]`, same signature; `ACT_ALIASES` with a first entry `"Constitution of India": ("constitution of india", "constitution")`

- [x] **Step 1: Write the tests.** In `test_refs.py`, replace the row that expects `[]` for "Article 21 of the Constitution", and add:

```python
@pytest.mark.parametrize(("query", "number"), [
    ("What does Article 21 of the Constitution of India say?", "21"),
    ("Article 21", "21"),
    ("Art. 21", "21"),
    ("Article 19(1)(a) of the Constitution", "19"),
    ("Article 21 of India's Constitution", "21"),
    ("Constitution 21", "21"),
    ("अनुच्छेद 21 क्या है", "21"),
])
def test_find_references_to_articles(query, number):
    assert find_references(query) == [("Constitution of India", number)]

@pytest.mark.parametrize("query", [
    "Article 137 of the Limitation Act", "Article 65 Limitation Act",
    "Article 14 of the GDPR", "Article 5 of my rent agreement", "Part 5",
    "Under the BNS, 47 people",
])
def test_an_article_of_something_else_is_not_the_constitutions(query):
    assert find_references(query) == []

def test_an_article_bound_to_an_act_is_that_acts_only():
    assert find_references("IPC article 302") == [(IPC, "302")]

@pytest.mark.parametrize(("query", "expected"), [
    ("section 302 IPC, section 103 BNS", [(IPC, "302"), (BNS, "103")]),
    ("Section 302 IPC, Article 21", [(IPC, "302"), ("Constitution of India", "21")]),
    ("Under the Constitution, section 377 IPC", [(IPC, "377")]),
    ("Section 302 IPC 376", [(IPC, "302"), (IPC, "376")]),
    ("BNS, section 103", [(BNS, "103")]),
])
def test_the_comma_of_a_list_does_not_tie_an_act_to_the_next_number(query, expected):
    assert find_references(query) == expected

@pytest.mark.parametrize("act", ACT_ALIASES)
def test_a_name_the_app_writes_is_read_back(act):
    assert find_references(provision_name(act, "21")) == [(act, "21")]
```

In the new `test_retrieval.py`:

```python
def test_the_apps_own_link_to_an_article_finds_it_by_name(make_corpus):
    """Twelve Provisions that repeat the question's words would otherwise crowd it out."""
    crowd = [
        Provision(act="Code on Wages", chapter="I", number=str(n), status="in_force",
                  text=f"what does article of the constitution of india say {n}")
        for n in range(1, 13)
    ]
    found = retrieve("What does Article 21 of the Constitution of India say?",
                     make_corpus([ART_21, *crowd]))
    assert (found[0].act, found[0].number) == ("Constitution of India", "21")
```

- [x] **Step 2:** Run both files. Expected: the Article, read-back and retrieval tests FAIL.
- [x] **Step 3: Implement in `refs.py`.** These patterns were tried against every case above:

```python
_ARTICLE = r"(?:articles?|art\.?|अनुच्छेद)"
_WORD = rf"(?:{_SECTION}|{_ARTICLE})"  # _SECTION is as it is today
_ACT_FIRST = rf"(?<!\w)({_ALIAS})\s*(?:{_WORD}\s*)?{_NUMBER}\b"
# "BNS, section 103", as the app writes it. "Under the BNS, 47 people" is not a name.
_ACT_COMMA = rf"(?<!\w)({_ALIAS})\s*,\s*{_SECTION}\s*{_NUMBER}\b"
_NUMBER_FIRST = rf"(?<!\w){_WORD}\s*{_NUMBER}\s+(?:of\s+(?:the\s+)?)?({_ALIAS})(?!\w)"
# An Article with no Act beside it is the Constitution's, unless it is "of" something else.
_BARE_ARTICLE = (
    rf"(?<!\w){_ARTICLE}\s*{_NUMBER}\b(?!(?:\s*\([^)]*\))*\s+(?:"
    r"of\s+(?!(?:the\s+|our\s+)?(?:indian\s+|india['’]s\s+)?constitution)"
    r"|(?:the\s+)?limitation\s+act))"
)
```

All four ignore case. Apply them in this order:

1. Keep every `_ACT_FIRST` and `_NUMBER_FIRST` match. They are not checked against each other: "Section 302 IPC 376" must still give both.
2. Keep an `_ACT_COMMA` match only if it overlaps none of those. Otherwise the comma of a list would tie the first Act to the second number.
3. Keep a `_BARE_ARTICLE` match only if it overlaps nothing kept so far.

- [x] **Step 4:** In `evaluation/answer.py`, delete `_CONSTITUTION` and `_ARTICLE`; `_provisions_named` uses `find_references` alone. `_ADDED` and `_COMMA` stay, as they undo the judge's habits and not a user's.
- [x] **Step 5:** Run `.venv/bin/python -m pytest -q`. Expected: all pass, none skipped, including the 27 spellings in `test_evaluation.py`.
- [x] **Step 6: Compare the evaluation's Queries before and after.** Write a throwaway script in the scratchpad that prints `find_references` for every `query` in `golden_set.json` and `follow_up` in `follow_up_cases.json`. Run it on `main` and on this branch. Expected: one difference, "And what does Article 19 say?". Any other difference: stop.
- [x] **Step 7: Docs.** In `pipeline.md`, add Articles to the forms found by name. Replace the "Only some references are recognised" limit with: only the first of "Articles 14 and 21" is found, and an Article written after an Act outside the Corpus ("Limitation Act Article 65") is taken for the Constitution's.
- [x] **Step 8:** Commit: `Find an Article by its number`

### Task 3: One frontend copy, checked against the backend

**Files:**
- Create: `frontend/src/lib/act-names.json`, `frontend/src/lib/provision-names.ts`, `backend/tests/law/test_frontend_names.py`
- Modify: `frontend/src/lib/corpus.ts`, `lib/mentions.ts`, `lib/markers.ts`, `lib/answer-text.ts`, `app/answer-view.tsx`, `app/citation-card.tsx`, `app/provision-notes.tsx`, `app/law/provision-view.tsx`
- Delete: `frontend/src/lib/refs.ts`; rename `refs.test.ts` to `provision-names.test.ts`
- Docs: `docs/guides/INGESTION.md:410`, `docs/guides/FRONTEND.md:290,406,465-468`

**Interfaces:**
- Consumes: `ACT_ALIASES` from Task 2
- Produces, in `@/lib/provision-names`:

```ts
export type ActName = keyof typeof actNames;            // from act-names.json
export const ACT_ALIASES: Record<ActName, string[]>;
export const CONSTITUTION = "Constitution of India";
export type ProvisionKey = { act: string; number: string };
export function provisionKey(c: ProvisionKey): string;       // from mentions.ts
export function provisionName(p: ProvisionKey): string;      // from corpus.ts
export function shortProvisionName(p: ProvisionKey): string; // from corpus.ts
export function parseRefs(value: string | null): ProvisionKey[]; // from refs.ts
```

- [x] **Step 1: Write the failing test.**

```python
# backend/tests/law/test_frontend_names.py
COPY = Path(__file__).parents[3] / "frontend/src/lib/act-names.json"

def test_the_frontends_acts_and_aliases_match_the_backends():
    copy = json.loads(COPY.read_text(encoding="utf-8"))
    assert copy == {act: list(aliases) for act, aliases in ACT_ALIASES.items()}
```

- [x] **Step 2:** Run it. Expected: FAIL, `FileNotFoundError`.
- [x] **Step 3:** Write `act-names.json`: an object from each Act to its aliases, with the Acts in the order of today's `CORPUS_ACTS`, which the landing page and `/law` show. Run the test. Expected: PASS.
- [x] **Step 4:** Create `provision-names.ts` from the moved functions and update the imports. `CORPUS_ACTS` in `corpus.ts` becomes `Object.keys(actNames) as ActName[]`. `mentions.ts` keeps its patterns and `splitMentions`, and imports the aliases. `ProvisionRef` in the frontend goes; `ProvisionKey` replaces it. `askAboutProvision` uses `CONSTITUTION`.
- [x] **Step 5:** In `frontend/`, run `npx vitest run`, `npx tsc --noEmit`, `npx eslint` and `npm run build`. Expected: all pass, with test changes limited to import paths and the rename.
- [x] **Step 6:** Change one alias in the JSON, run the backend test, see it FAIL, and put the alias back.
- [x] **Step 7: Docs.** `INGESTION.md` step 6 becomes: update `frontend/src/lib/act-names.json`; `test_frontend_names.py` fails until it matches. Update the lines in `FRONTEND.md`.
- [x] **Step 8:** Commit: `Keep the frontend's Act names in one file that a test compares`

### After merging

Ask the user before running the one Follow-up case this can change (it needs Gemini and Voyage). Until then, say in `pipeline.md` that the effect on real retrieval has not been measured.
