# Show which source backs each point of an answer

**Status:** done, except the hand labels by a person (see `plan.md`, Task 8). The Contract and Follow-up evaluations were not rerun, by the user's choice.

From the discussion of 2026-12-23. Terms are defined in `GLOSSARY.md`; "Point" and "Marker" are new and defined below.

## Problem Statement

An answer makes several points, but its Citations are one list at the end. A reader cannot tell which point rests on which Citation, unless the sentence happens to name the Provision. The model returns one list for the whole answer, so the link is never recorded. Web sources are never tied to a point.

Nor is the link measured. The live check proves only that a cited Provision is in the Corpus. The evaluation judges each claim against all the cited Provisions together, by a judge that has not been compared with human labels.

## Solution

Each point ends with a small number for each source it rests on. The same number stands beside that source in the list at the end, and pressing it opens the source.

**New terms, to be added to `GLOSSARY.md` with this work**

- **Point:** one paragraph of an answer, with the sources it rests on.
- **Marker:** the number at the end of a Point that leads to one of its sources.

## Goals

- A reader can get from any Point to the text behind it in one press.
- A Point with no source is visibly without one.
- The evaluation says how often a Marker is right.

**Must not happen:** a Marker that leads nowhere, or wording that says a Marker proves the Point. It means "the model says this Point rests on this source".

## Approaches considered

1. **Citations only at the end (today).** Clean, but Points cannot be matched to sources.
2. **The Provision's name after each Point, such as [BNS 318].** Says more at a glance, but clutters the text and repeats.
3. **Markers, with the full text at the end (chosen).** Easy to read and precise. The model must report sources per Point.

For checking, running the AI judge on every live answer was considered and **put off**: it slows each answer, costs another model call, and the judge has not been validated. Revisit it once the hand labels below exist.

## Decisions

**What the model returns**

- Each paragraph comes with the sources it rests on: Provisions, and also Clauses (in a Contract conversation) and web sources. A Point may have several sources or none.
- The prompt tells it to name only sources that state what the Point says, and to leave the list empty otherwise.
- The answer's Citations and Clause references are gathered from its Points, so the two cannot disagree.
- Points are no longer numbered "1.", "2.", "3." in the text. Beside Markers those numbers would be read as sources.

**The live check**

- Every Marker leads to a source the model was shown for this Query. Today a Law answer may cite any Provision in the Corpus, shown or not. The check is a lookup, with no extra model call unless it fails.
- A Provision not in the Corpus: regenerate once, then block, as now.
- A Provision in the Corpus that was not shown: regenerate once, then drop it as a source and keep the answer. Blocking would lose good answers: the prompt asks the model to mention the old equivalent of an in-force Provision, which is often not among those shown. The prompt also says such a Provision may be mentioned but not named as a source.
- A Clause that was not shown: regenerate once, then block, as now.
- A web source that was not shown: treated like a Provision that was not shown. The check therefore now runs on web-only answers too, which today are not checked at all.
- When no Provision was shown, a Provision the model names anyway is dropped without failing the check.
- A regeneration for a source that was not shown is counted apart from Hallucinated citations, which stay defined as Provisions missing from the Corpus.
- A Point with no source does not fail the check.
- The sentence LegalLens itself adds when a Contract is silent is a Point with no source.
- The Trust label rule does not change. The Fallback still counts whenever its sources were given to the model.

**On screen**

- Markers count from 1 in order of first appearance, in one series across Clauses, Provisions and web sources. A source keeps its number throughout the answer.
- Pressing a Marker opens the folded sources if needed, opens the text, scrolls to it and moves focus there, as Provision names in the text already do. Those names stay links. A web source's Marker leads to its entry in the list, not straight to the site.
- Markers appear when the text has settled, with the sources.
- A source no Point names has no number: a Superseding provision LegalLens added, or a web source that was found but not used. It is listed after the numbered ones in its group.
- Violet stays reserved for what was checked against the Corpus, so only Provision Markers are violet. Clause and web Markers are in ink.
- A screen reader hears the source's name, not only a number.
- Hindi answers use the same digits.
- A repealed Provision's notice, and the "replaces" note on the Provision that took its place, give the date 1 July 2024. The answer often states it, and today a reader who opens the source does not find it there. This holds for the Indian Penal Code, the Code of Criminal Procedure and the Indian Evidence Act only. The Corpus also holds repealed Articles of the Constitution, which ended on other dates.
- The answering prompts date every repeal to 1 July 2024 today, which is wrong for those Articles (a limitation already listed in `pipeline.md`). They are corrected to name the three codes.
- "Copy answer" keeps the numbers, as [1], in the text and in the lists.
- Answers saved before this keep their present look. Their Points were never recorded.

**The evaluation**

- The judge is told which Provisions each Point names, and judges each claim against only those. It also says when another cited Provision supports the claim instead.
- Every generated answer with Points is judged, even one with no Citations, which today is skipped. Refusals and "cannot answer" messages are not.
- New figures: claims supported by the Provision their own Marker names; claims with the wrong Marker; claims about the law in Points with no source. Every such claim is listed in the report.
- A Point resting only on web sources is counted apart, not as unsupported.
- The judge is told that the old criminal codes were repealed on 1 July 2024, for Provisions of those codes and the ones that replaced them. The answering prompt gives the model that date but the judge never sees it, and 7 of the 12 CRAG claims not fully supported on 2026-12-18 mention it. This will raise the score by itself, so new figures are not to be compared with older runs, and the guide says so.

**Hand labels**

- About 30 claims from a run are written to a file, each with its Point and the text of the Provisions it names. Only claims whose Point names a Provision are drawn, since the others have no law to read. It takes in every claim the judge did not mark supported, up to half, and a random draw of the rest.
- The judge's verdict is left out of that file, and the order is shuffled, so that nothing sways the reader. A person marks each claim supported, partial or unsupported.
- A command compares the labels with the judge and reports how often they agree, separately for each judge verdict, and each disagreement. One overall figure would mislead, since the sample holds more doubtful claims than a run does.
- Labelling is a person's work. The feature can ship before it is done, but the guide keeps calling the judge unvalidated until then.

## Testing Decisions

- Law answers are tested at the `Answerer`, Contract answers over HTTP through the app factory, as now. Contract conversation tests need a test Postgres.
- Cases to cover: a source that was not shown; a Point with none; one source shared by Points; a repealed Provision; a silent Contract; a web-only answer; an answer saved before this change.
- Run the evaluation before and after. Compare accuracy, and how often answers are regenerated or blocked. None should get worse because the model now also reports sources.

## Out of Scope

- The AI judge on live answers.
- Judging Follow-up and Contract answers for faithfulness.
- The Contract brief, which already ties each Flagged clause to its sources.
- Adding Markers to saved answers.

## Left to the builder

The shape of the new fields, how sources are labelled in the prompt, and the look of the Marker (the mockup of 2026-12-23 used a small outlined number).

## Comments
