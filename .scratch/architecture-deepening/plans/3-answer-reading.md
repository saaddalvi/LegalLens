# Answer Reading Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The screen and the copied text present one reading of an answer, so they cannot disagree.

**Architecture:** A plain module, `lib/answer-reading.ts`, turns an `AskResponse` into paragraphs with numbered sources and ordered source lists. `answer-view.tsx` draws it and `answer-text.ts` writes it as text.

**Tech Stack:** TypeScript, React 19, Next 16, Vitest.

**Spec:** `.scratch/architecture-deepening/spec.md`, change 3

## Global Constraints

- The look, the reveal and the wording do not change.
- An answer without Points shows whole, with no numbers: refusals, and answers saved before Points were recorded.
- Numbers run from 1 in one series, by first appearance. Within a Point, Provisions come before web sources.
- Provisions are matched whatever the case of the letters in their number.
- Branch: `answer-reading`, from `main` with change 2 merged.
- Checks, in `frontend/`: `npx vitest run`, `npx tsc --noEmit`, `npx eslint`, `npm run build`.

## Review Focus

1. A Point whose text holds a blank line keeps its own Marker, and so do the Points after it (Task 1).
2. An answer saved with `points` missing altogether, not empty, still opens (Task 1).
3. Typing the next Query does not redraw the answers above. The test that guards this counts calls to a mocked `splitMentions`, and would pass for the wrong reason if the call moved out of the mock's reach (Task 2).
4. The same repealed Provision named twice gets its note only the first time, across paragraphs (Task 1).

---

### Task 1: The reading

**Files:**
- Create: `frontend/src/lib/answer-reading.ts`, `frontend/src/lib/answer-reading.test.ts`

**Interfaces:**
- Consumes: `provisionKey`, `ProvisionKey` from `./provision-names`; `splitMentions`, `repealedProvisions`, `Repealed` from `./mentions`
- Produces:

```ts
export type PointSource =
  | { kind: "provision"; n: number; item: Citation }
  | { kind: "web"; n: number; item: FallbackSource };
export type Paragraph = { text: string; sources: PointSource[] };
export type Listed<T> = { item: T; n: number | undefined };  // no number: no Point names it
export type AnswerReading = {
  paragraphs: Paragraph[];
  citations: Listed<Citation>[];   // numbered first, in order, then the rest as they were
  web: Listed<FallbackSource>[];
};
export function readAnswer(result: AskResponse): AnswerReading;
export function paragraphsOf(text: string): string[];        // from answer-view.tsx

export type TextSegment =
  | { text: string }
  // `first`: no earlier segment of the answer names this Provision.
  | { text: string; act: string; number: string; first: boolean; repealed?: Repealed };
export function readMentions(paragraphs: string[], citations: Citation[]): TextSegment[][];
```

- [x] **Step 1: Write the tests**, with `bns318`, `art14` as Citations, `used` and `unused` as web sources, and `answer(over)` building an `AskResponse`:

```ts
const point = (text: string, citations: ProvisionKey[] = [], web: string[] = []) => ({ text, citations, web });
const numbersOf = (r: AnswerReading) => r.paragraphs.map((p) => p.sources.map((s) => s.n));

describe("readAnswer", () => {
  it("numbers sources from 1 by first appearance, and lists the numbered ones first", () => {
    const r = readAnswer(answer({
      points: [point("One.", [bns318]), point("Two.", [bns318, art14], [used.url]), point("Three.")],
      citations: [art14, bns318], fallback_sources: [unused, used],
    }));
    expect(numbersOf(r)).toEqual([[1], [1, 2, 3], []]);
    expect(r.citations).toEqual([{ item: bns318, n: 1 }, { item: art14, n: 2 }]);
    expect(r.web).toEqual([{ item: used, n: 3 }, { item: unused, n: undefined }]);
  });
  it("takes each Point as one paragraph, though its text holds a blank line", () => {
    const r = readAnswer(answer({
      answer: "One.\n\nStill one.\n\nTwo.", citations: [bns318],
      points: [point("One.\n\nStill one."), point("Two.", [bns318])],
    }));
    expect(r.paragraphs.map((p) => p.text)).toEqual(["One.\n\nStill one.", "Two."]);
    expect(numbersOf(r)).toEqual([[], [1]]);
  });
  it.each([["no points", undefined], ["an empty list of them", []]])("shows the whole answer with %s", (_, points) => {
    const r = readAnswer(answer({ answer: "One.\n\nTwo.", points, citations: [art14] }));
    expect(r.paragraphs).toEqual([{ text: "One.", sources: [] }, { text: "Two.", sources: [] }]);
    expect(r.citations).toEqual([{ item: art14, n: undefined }]);
  });
  it("gives no number to a source that is not on the lists", () => {
    const r = readAnswer(answer({
      points: [point("One.", [{ act: "Indian Contract Act", number: "74" }], ["https://gone.test"]), point("Two.", [bns318])],
      citations: [bns318],
    }));
    expect(numbersOf(r)).toEqual([[], [1]]);
  });
  it("finds a Provision whatever the case of its number's letters", () => {
    const upper = { ...bns318, number: "318A" };
    const r = readAnswer(answer({ points: [point("One.", [{ ...upper, number: "318a" }])], citations: [upper] }));
    expect(r.paragraphs[0].sources).toEqual([{ kind: "provision", n: 1, item: upper }]);
  });
});

describe("readMentions", () => {
  it("marks where a repealed Provision is first named, across paragraphs", () => {
    const bns103 = { ...bns318, number: "103", supersedes: "Indian Penal Code 302" };
    const found = readMentions(["IPC 302 is gone.", "See BNS 103, not IPC 302."], [bns103]).flat()
      .filter((s) => "act" in s);
    expect(found.map((s) => [s.number, s.first, !!s.repealed])).toEqual([
      ["302", true, true], ["103", true, false], ["302", false, true],
    ]);
  });
});
```

- [x] **Step 2:** Run `npx vitest run src/lib/answer-reading.test.ts`. Expected: FAIL, module not found.
- [x] **Step 3: Implement.** The key and numbering helpers come from `markers.ts` and are private here. `readMentions` calls the `splitMentions` it imports from `./mentions`, so the mock in `answer-view.test.tsx` still reaches it.
- [x] **Step 4:** Run it again. Expected: PASS.
- [x] **Step 5:** Commit: `Work out an answer's Points and source numbers in one place`

### Task 2: Present it, on screen and as text

**Files:**
- Modify: `frontend/src/app/answer-view.tsx`, `frontend/src/lib/answer-text.ts`, `frontend/src/app/citation-card.tsx`, `frontend/src/app/chat/conversation.tsx:368-376`
- Delete: `frontend/src/lib/markers.ts`, `frontend/src/lib/markers.test.ts` (its cases are in Task 1)
- Test: `frontend/src/app/ask/ask-view.test.tsx:1321-1343`, `frontend/src/app/answer-view.test.tsx`, `frontend/src/lib/answer-text.test.ts`
- Docs: `docs/guides/FRONTEND.md` (section 7, the test table and the file tree)

**Interfaces:**
- Consumes: everything Task 1 produces
- Produces:

```ts
Answer({ result, query, instant?, scope? })
Refusal({ result, onSuggestion, instant? })
CitationCard({ c, open, onToggle, scope, n? })
```

- [x] **Step 1: Change the tests first.**
  - `ask-view.test.tsx`: take the row "whose points do not match its paragraphs" out of the `it.each`. In "shows no Marker for a source that is not on the page", the label becomes `"Source 1: Bharatiya Nyaya Sanhita, Section 103"`, and its comment becomes "It takes no number, on the page or in the copied text."
  - `ask-view.test.tsx`, new, beside the other Marker tests:

```ts
it("keeps each Point's Marker when a Point's text holds a blank line", async () => {
  await answered(pointed([point("One.\n\nStill one."), point("Two.", names(bns103))]));
  expect(markers()).toHaveLength(1);
  expect(within(paragraph("Two.")).getByRole("button")).toBe(markers()[0]);
});
```

  - `answer-text.test.ts`, new: a Point naming a Provision that is not in `citations` is copied as its text alone, with no `[1]` after it.
  - `answer-view.test.tsx`: before `mockClear()`, add `expect(splitMentions).toHaveBeenCalled()`, so the guard cannot pass because the mock is no longer reached.
- [x] **Step 2:** Run those three files. Expected: the changed label, the blank-line test and the copied-text test FAIL. The rest pass.
- [x] **Step 3: Implement.**
  - `useReveal` and `RevealedParagraphs` take `paragraphs: string[]` in place of `text`. `Refusal` passes `paragraphsOf(reason)`.
  - `Answer` calls `readAnswer(result)` and maps each `PointSource` to a `MarkerSource`. Element ids stay `cardId(c, scope)` and `` `${scope}source-${n}` ``.
  - Mentions are read only once the text has settled, as today.
  - `answerAsText` joins the paragraphs with a blank line, each followed by its numbers.
  - Remove `foldSources`, `level`, `Level`, `HEADING` and the card's `heading`. Keep what those props choose today: `h3` headings at `text-xl`, `h4` cards, folded sources, `gap-5`, `-mt-2`, `gap-2`.
- [x] **Step 4:** Delete `markers.ts` and its test. Run `grep -rn "lib/markers\|foldSources" src`. Expected: nothing.
- [x] **Step 5:** Run the four checks. Expected: all pass.
- [x] **Step 6: Look at it.** Run the app and open a saved conversation: one answer with Markers, one with a web source, one refusal. Compare with `main`. Then copy an answer and check that its numbers match the screen. *(Done with made-up answers on a temporary page, drawn by both versions of the code, as saved conversations need the user's sign-in. No saved conversation was opened.)*
- [x] **Step 7: Docs.** In `FRONTEND.md`, Markers and "Order on screen" now describe `readAnswer`. Remove `foldSources` as an option, and update the test table and file tree.
- [x] **Step 8:** Commit: `Draw and copy an answer from the same reading`
