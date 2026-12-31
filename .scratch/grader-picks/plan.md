# Grader Picks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Grader reads 25 candidates instead of 10 Provisions, and names the 10 that generation answers from.

**Architecture:** `Corpus.candidates()` returns each Provision with its best-matching piece. `ask/retrieval.py` gets a `Found` object that holds what the Query names and the candidates, and builds either today's list or the picked one. `grade()` returns a score and picks; the pipeline and both evaluations use them.

**Tech Stack:** Python 3.14, pydantic, Chroma, pytest, ruff. No new dependency and no frontend change.

**Spec:** `.scratch/grader-picks/spec.md`

## Global Constraints

- `TOP_K = 10` and the Verdict thresholds (0.7 and 0.3) do not change. New: `CANDIDATES = 25`.
- Plain RAG, the Fallback, `Decisions`, the request log's fields and the API do not change.
- Layering (ADR 0008): `evaluation → ask → law → core`.
- Tasks 2 to 6 make no live calls. Task 1 makes one Voyage run. Task 7 uses live Gemini, Voyage and Tavily quota and needs the user's go-ahead.
- Do not rebuild the Corpus or change the prompt between arms of Task 7.
- Leave the user's uncommitted `README.md` and `docs/guides/HIGH_LEVEL_DESIGN.md` alone.
- Branch `grader-picks`, from `main`, in its own worktree. Commands run from `backend/`, with the main checkout's `.venv`; put the worktree's `backend/src` first on `PYTHONPATH`.
- Baseline on `main` (2026-12-30): 782 passed, 44 skipped (no test Postgres); ruff reports 2 errors and 4 unformatted files. Add none.

## Review Focus

1. "What is IPC 302?": IPC 302 and BNS 103 are shown to the Grader and reach generation, even when neither is a candidate (Tasks 3 and 4).
2. The model writes a label loosely (`c7`, `[C07]`): it still counts. A bare `7` does not, since it may be a section number (Task 4).
3. The model returns more than 10 picks: the first 10 are used (Task 3).
4. The Corpus gives fewer than 10 candidates, or none: no error and no padding (Task 3).
5. A repealed pick and its Superseding provision are both picked: the in-force one comes first and appears once (Task 3).

---

### Task 1: Ten new remedies cases

Committed first, so the prompt cannot be written around them, and so every arm of Task 7 has them.

**Files:**
- Modify: `backend/evaluation/golden_set.json`

- [ ] **Step 1: Add these cases** after `rem-defective`, each with `"category": "remedies"`. The expected Provisions were checked against the Corpus text on 2026-12-30.

| id | query | expected | reference |
|---|---|---|---|
| `rem-fir` | The police refused to register my complaint about a theft. What can I do? | Bharatiya Nagarik Suraksha Sanhita 173 | The substance of the information can be sent in writing and by post to the Superintendent of Police, and failing that an application can be made to the Magistrate (BNSS 173(4)). |
| `rem-gratuity` | I resigned after seven years and my employer will not pay my gratuity. What can I do? | Code on Social Security 53; 56 | Gratuity is payable after five years' continuous service, on resignation too (Code on Social Security 53). It must be paid within thirty days of becoming payable, with interest if late, and a dispute goes to the competent authority (56). |
| `rem-retrenched` | My factory retrenched me after three years with no notice and no money. What can I do? | Industrial Relations Code 70 | A worker with a year's continuous service must get one month's written notice or wages in its place, and compensation of fifteen days' average pay for each completed year (Industrial Relations Code 70). |
| `rem-injury` | I was injured by a machine at work and cannot work now. What can I do? | Code on Social Security 74 | The employer is liable to pay compensation for an injury by accident arising out of and in the course of employment, with some exceptions (Code on Social Security 74). |
| `rem-misleading-ad` | A company's advertisement makes false claims about its product. Where can I complain? | Consumer Protection Act 17 | A complaint about a false or misleading advertisement can be sent, in writing or electronically, to the District Collector, the Commissioner of the regional office or the Central Authority (Consumer Protection Act 17). |
| `rem-detained` | The police have kept my brother in custody for three days without taking him to a magistrate. What can we do? | Constitution of India 22; Bharatiya Nagarik Suraksha Sanhita 58 | An arrested person must be produced before a magistrate within twenty-four hours, excluding travel time (Constitution 22, BNSS 58). |
| `rem-rights` | A government office is violating my fundamental rights. Which court can I go to? | Constitution of India 32; 226 | The Supreme Court can be moved to enforce fundamental rights (Article 32), and a High Court can issue writs for the same purpose (Article 226). |
| `rem-consumer-appeal` | The District Commission rejected my consumer complaint. What can I do now? | Consumer Protection Act 41 | An appeal lies to the State Commission within forty-five days of the order (Consumer Protection Act 41). |
| `rem-electricity-hi` | मेरे मकान मालिक ने मेरे घर की बिजली काट दी है। मैं क्या कर सकता हूँ? | Model Tenancy Act 20 | मकान मालिक आवश्यक सेवाएँ नहीं रोक सकता। किरायेदार रेंट अथॉरिटी को आवेदन दे सकता है, जो सेवा बहाल करने का अंतरिम आदेश दे सकती है (मॉडल टेनेंसी एक्ट 20)। यह एक मॉडल कानून है, जो राज्य के अपनाने पर ही लागू होता है। |
| `rem-maternity-hi` | मेरी कंपनी मुझे मातृत्व लाभ नहीं दे रही है। मैं क्या कर सकती हूँ? | Code on Social Security 72 | महिला इंस्पेक्टर-कम-फैसिलिटेटर से शिकायत कर सकती है, जो जाँच के बाद भुगतान का आदेश दे सकता है (कोड ऑन सोशल सिक्योरिटी 72)। |

- [ ] **Step 2: Check them.** Run `python -m pytest tests/evaluation -q`. Expected: all pass.
- [ ] **Step 3: Record today's ranks.** With `backend/.env` exported and `CHROMA_PATH` set to the main checkout's `backend/data/chroma`, run `python -m legallens.evaluate --retrieval --report ../.scratch/grader-picks/results/before-retrieval.md`. Expected: 40 cases measured, 0 excluded. An excluded case means a wrong Act name or number in Step 1.
- [ ] **Step 4: Commit** the golden set and that report: `Add ten remedies cases to the golden set`. Tag it `grader-picks-baseline` (local only).

---

### Task 2: The Corpus returns candidates with their pieces

**Files:**
- Modify: `backend/src/legallens/core/models.py`, `backend/src/legallens/law/corpus.py`
- Test: `backend/tests/law/test_candidates.py` (create)

**Interfaces:**
- Produces: `class Candidate(BaseModel)` in `core/models.py`, with `provision: Provision` and `piece: str`; `Corpus.candidates(query: str, k: int) -> list[Candidate]`, closest first.

- [ ] **Step 1: Write the failing tests,** using `make_corpus`:
  - `test_a_long_provision_comes_with_the_piece_that_matched`: one Provision over 800 characters whose last line alone holds the Query's words. Assert `c.provision.text` is the whole text, `c.piece` contains that last line, and `len(c.piece) < len(c.provision.text)`.
  - `test_search_returns_the_same_provisions_as_candidates`: `corpus.search(q, 5) == [c.provision for c in corpus.candidates(q, 5)]`.
  - `test_an_empty_corpus_has_no_candidates`: `== []`.
- [ ] **Step 2: Run them.** Expected: FAIL, `Corpus` has no attribute `candidates`.
- [ ] **Step 3: Implement.** Move the body of `search` into `candidates`, also asking Chroma for `documents`; the first piece seen for a Provision is its best. `search` keeps its signature and returns the Provisions of `candidates`.
- [ ] **Step 4: Run** `python -m pytest tests/law tests/ask/test_retrieval.py -q`. Expected: all pass.
- [ ] **Step 5: Commit:** `Return each Provision with the piece that matched`.

---

### Task 3: Retrieval holds candidates and applies picks

**Files:**
- Modify: `backend/src/legallens/ask/retrieval.py`
- Test: `backend/tests/ask/test_retrieval.py`

**Interfaces:**
- Consumes: `Candidate`, `Corpus.candidates`.
- Produces, in `ask/retrieval.py`:
  - `CANDIDATES = 25`
  - `find(query: str, corpus: Corpus) -> Found`: one search, `corpus.candidates(query, CANDIDATES)`.
  - `Found.kept: list[Provision]`: Provisions the Query names, then their Superseding provisions.
  - `Found.candidates: list[Candidate]`: search matches not in `kept`, closest first.
  - `Found.closest() -> list[Provision]`: exactly today's list, from the first `TOP_K` search matches.
  - `Found.picked(picks: list[Provision]) -> list[Provision]`: the list for generation.
  - `retrieve(query, corpus)` stays, as `find(query, corpus).closest()`.

Rules for `picked`: no picks gives `closest()`. Otherwise take the first `TOP_K` picks, fill to `TOP_K` from `candidates` in order, stable-sort superseded ones behind, put the named Provisions in front, and append any missing Superseding provisions. It ignores a pick that is not a candidate, and repeats.

- [ ] **Step 1: Write the failing tests:**
  - `test_picks_come_first_in_their_order_then_the_closest_fill_up`: 30 ranked Provisions, picks 12 and 20. Assert numbers `["12", "20", "1", "2", "3", "4", "5", "6", "7", "8"]`.
  - `test_no_picks_gives_todays_list`: `found.picked([]) == found.closest() == retrieve(query, corpus)`.
  - `test_only_the_first_ten_picks_count`: 12 picks give 10 Provisions, the first 10 picked.
  - `test_unknown_and_repeated_picks_are_ignored`: picks `[12, 12, a Provision outside the candidates]` give 12 once, then the closest 9.
  - `test_a_small_corpus_is_not_padded`: 3 Provisions, 1 pick: 3 results, the pick first. An empty Corpus gives `[]` from both methods.
  - `test_named_provisions_and_their_superseding_ones_are_kept`: "What is IPC 302?" in a Corpus where 30 others match better. `kept` is IPC 302 then BNS 103; both are in `picked([...])`, IPC 302 first, and neither is in `candidates`.
  - `test_a_repealed_pick_goes_behind_its_superseding_one_and_neither_repeats`.
- [ ] **Step 2: Run them.** Expected: FAIL on importing `find`.
- [ ] **Step 3: Implement** `Found` as a frozen dataclass and the functions above. `Found` also needs the raw first `TOP_K` matches, the named Provisions and the Corpus, as private fields.
- [ ] **Step 4: Run** `python -m pytest tests/ask -q`. Expected: all pass, with no existing test changed.
- [ ] **Step 5: Commit:** `Hold retrieval candidates and apply picks to them`.

---

### Task 4: The Grader picks, and generation gets the picks

**Files:**
- Modify: `backend/src/legallens/core/llm.py`, `backend/src/legallens/ask/pipeline.py`, `backend/src/legallens/evaluation/retrieval.py`, `backend/src/legallens/evaluation/followup.py`
- Modify every fake with a `grade` method or a `RelevanceScore`: `tests/conftest.py`, `tests/core/test_errors.py`, `tests/core/test_gemini.py`, `tests/ask/test_answering.py`, `tests/ask/test_ask_stream.py`, `tests/ask/test_law_conversations.py`, `tests/evaluation/test_evaluation.py`, `tests/evaluation/test_retrieval_evaluation.py`
- Test: `backend/tests/core/test_grading.py` (create), `backend/tests/ask/test_answering.py`, `backend/tests/evaluation/test_followup_evaluation.py`

**Interfaces:**
- Consumes: `find`, `Found`, `Candidate`.
- Produces:
  - `RelevanceScore` gains a required `picks: list[str]`, declared before `score`.
  - `@dataclass(frozen=True) class Grading` in `core/llm.py`: `score: float`, `picks: list[Provision]`, `dropped: int = 0`.
  - `grade(self, query: str, kept: list[Provision], candidates: list[Candidate]) -> Grading`, in `LLM`, `GeminiLLM` and the evaluation's `Grader`.
  - `SearchReport.closest: list[Provision] | None = None`: the embedding top 10, never replaced.

The prompt:

```
You are choosing which Provisions of Indian law to answer a question from.

Always used:
{kept}

Candidates, each shown by its most relevant part:
{candidates}

1. picks: the labels (such as C07) of the {count} candidates most useful for answering the
question, most useful first. Include both the rule itself and any Provision saying where or how
a person can claim or complain. Give labels only, never section numbers.
2. score: from 0.0 to 1.0, how well the Provisions always used and your picks answer the
question (1.0 = they directly answer it, 0.5 = partly relevant or incomplete, 0.0 = irrelevant).

Question: {query}
```

`{kept}` uses today's `_format`. A candidate is `[C07 | Act: … | Section: …]`, then the Status as `_format` shows it, then the piece. `{count}` is 10, or the number of candidates if smaller.

Reading labels: strip spaces and square brackets, ignore case and leading zeros after the `C`. `C7`, `c07` and `[C07]` are all `C07`. Anything else, a bare number included, is dropped. `dropped` counts unknown and repeated labels.

- [ ] **Step 1: Write the failing Grader tests** in `test_grading.py`, giving `Gemini` a `chat_factory` that records the prompt and returns a chosen reply:
  - `test_labels_become_the_candidates_they_name`: `["C03", "C01"]` gives candidates 3 and 1, `dropped == 0`.
  - `test_loosely_written_labels_count`: `["c3", "[C01]", " C02 "]` gives 3, 1, 2.
  - `test_other_labels_are_dropped_and_counted`: `["35", "C99", "C01", "C01"]` gives candidate 1 and `dropped == 3`.
  - `test_the_prompt_shows_kept_provisions_whole_and_candidates_by_piece`: the kept text and the piece are in the prompt; the rest of the candidate's text is not.
  - `test_nothing_retrieved_scores_zero_without_a_call`: `Grading(0.0, [])`, no call made.
  - `test_the_score_is_clamped`: 1.4 gives 1.0.
- [ ] **Step 2: Write the failing Answerer tests** in `test_answering.py`, with a fake whose `grade` returns chosen picks:
  - `test_generation_gets_the_picks_in_order`: 30 Provisions, picks 12 and 20; `llm.seen` starts with them and has 10. `report.provisions` equals `llm.seen`, and `report.closest` is numbers 1 to 10.
  - `test_a_named_repealed_provision_is_shown_to_the_grader_and_answered_from`: for "What is IPC 302?" the fake's `kept` is IPC 302 and BNS 103, and both are in `llm.seen`.
  - `test_a_failed_grader_call_still_reports_what_was_found`: with `BrokenLLM`, the raised `StageFailed` has `report.provisions == report.closest != []`.
  - `test_plain_rag_sends_the_ten_closest_and_never_grades`.
- [ ] **Step 3: Write the failing Follow-up test:** `test_the_rewrite_is_measured_without_the_picks`: a fake that picks the expected Provision from rank 12 still has it "not retrieved" in `with_rewrite`.
- [ ] **Step 4: Run the new tests.** Expected: FAIL.
- [ ] **Step 5: Implement.** In `_consult_corpus`: call `find`; set `report.closest` and `report.provisions` to `closest()`; return those for plain RAG; otherwise grade, then set `report.provisions` to `picked(grading.picks)` and use that list. In `followup.py`, read `report.closest` where it reads `report.provisions`. In `evaluation/retrieval.py`, only call `find` once per case, pass `kept` and `candidates` to the Grader and use `.score`.
- [ ] **Step 6: Update the fakes.** A fake that returned a score returns `Grading(score, [])`. Two existing expectations change on purpose: in `test_the_measured_and_the_poor_retrieval_cases_are_graded_on_what_was_retrieved` the Grader now sees all 12, and in `test_the_grader_is_given_what_the_answer_path_gives_it` replace the count of 12 with a check that `kept` holds IPC 302.
- [ ] **Step 7: Run the whole suite and lint:** `python -m pytest -q`, `ruff check .`, `ruff format --check .`. Expected: no failures; lint no worse than the baseline.
- [ ] **Step 8: Commit:** `Let the Grader pick the Provisions to answer from`.

---

### Task 5: The evaluation measures the picks

**Files:**
- Modify: `backend/src/legallens/evaluation/retrieval.py`, `backend/src/legallens/evaluation/runner.py` (docstring and `--grader` help)
- Test: `backend/tests/evaluation/test_retrieval_evaluation.py`

**Interfaces:**
- Consumes: `Found`, `Grading`.
- Produces: `RetrievalMetrics.recall_candidates: float | None`; `GraderOutcome.final: list[ExpectedRank]`, `.dropped: int`, `.filled: int`; `GraderEvaluation.final: RetrievalMetrics`.

Definitions:
- **Recall (candidates):** the share of expected Provisions in `kept` plus `candidates`. It is the most the Grader can reach.
- **Final:** ranks in `picked(grading.picks)`, over the cases that have expected Provisions.
- **Filled:** how many of the final 10 semantic places came from embedding order.
- **Label:** a case is answerable when an expected Provision is in `kept` plus `candidates`, since that is what the Grader now reads. Reword the report's explanation to match.

- [ ] **Step 1: Write the failing tests,** with a `THIRTY` list like `TWELVE`:
  - `test_candidate_recall_counts_what_the_grader_could_pick`: expecting 1, 12 and 30 gives Recall@10 of 1/3 and `recall_candidates` of 2/3.
  - `test_the_final_ranks_follow_the_picks`: picking 12 ranks it 1 in `final`, while the retrieval section still says "not retrieved".
  - `test_dropped_and_filled_places_are_counted`: 2 picks and 1 dropped label give `filled == 8`, `dropped == 1`.
  - `test_uncovered_cases_are_not_in_the_final_recall`.
  - `test_the_reports_show_the_new_figures`: the retrieval table has `Recall (25 candidates)`; the Grader section has final Recall@5, Recall@10 and MRR, total dropped and filled, and the lowest score among answerable cases.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** Make `_metrics` take lists of `ExpectedRank` so both sections share it. The `label` cases in `test_each_case_is_labelled_and_given_the_apps_verdict` move to `THIRTY`, with 30 as the Provision that is missed.
- [ ] **Step 4: Run** the suite and lint as in Task 4. Expected: the same.
- [ ] **Step 5: Commit:** `Measure the Grader's picks in the retrieval evaluation`.

---

### Task 6: Documents

**Files:**
- Modify: `docs/adr/0002-one-chunk-per-provision.md`, `docs/adr/0004-llm-scored-verdict-and-tavily-fallback.md`, `docs/guides/pipeline.md`, `docs/guides/evaluation.md`, `GLOSSARY.md`

- [ ] **Step 1: ADR 0004:** a dated amendment: the Grader also picks 10 of 25 candidates; why one call does both; `TOP_K = 15` and Voyage `rerank-3` as the alternatives, with the trial's figures and limits from the spec.
- [ ] **Step 2: ADR 0002:** amend: the Grader reads a candidate's best piece; generation and Citations still use whole Provisions.
- [ ] **Step 3: `pipeline.md`:** update the retrieval and grading sections. "The pipeline only ever sees whole Provisions, never pieces" is no longer true, and the "whole retrieved set at once" paragraph needs the picks. Also `evaluation.md`: the new figures and the new meaning of "answerable".
- [ ] **Step 4: `GLOSSARY.md`:** add **Candidate**: a Chunk that search found and the Grader may pick. **Decisions** stays as it is.
- [ ] **Step 5: Commit:** `Document the Grader's picks`.

---

### Task 7: Acceptance runs and the decision

_Corrected 2026-12-30 after the final review. The first version did not save the answers that Step 7 reads, let the backup model mix into the arms, and did not work out the cost. The user approved the early stop and the two added conditions in Step 9 on 2026-12-30, before any run._

**Ask the user before starting.** Ask them to read the daily limit for `gemini-3.5-flash-lite` in AI Studio first; `docs/guides/evaluation.md` records 500 requests a day. The live site may share the quota.

| Step | Gemini requests (estimate) |
|---|---|
| 1 Coverage | none (Voyage only) |
| 2 The Grader: C three times, A and B once | 225 |
| 3 The backup model | 45, on that model's own quota |
| 4 Remedies answers, three times per arm | 1,200 |
| 5 The other answers, once per arm | 1,000 to 1,100 |
| 6 Grader time | about 110 |
| 7 Follow-up answers, A and C | 80 to 120 |
| **All, without the backup model** | **2,600 to 2,800, so six days at 500 a day** |

Never start a run that cannot finish on that day's quota.

**Files:**
- Create: `.scratch/grader-picks/results/` (one folder per run) and `.scratch/grader-picks/results.md`

Arms, each in its own worktree, never two at once:
- **A, today:** the tag `grader-picks-baseline`.
- **B, top 15:** the same tag with `TOP_K = 15`, uncommitted.
- **C, picks:** the tip of `grader-picks`.

Rules for every run:
- The same `CHROMA_PATH` and `GEMINI_MODEL=gemini-3.5-flash-lite` in all arms, and `GEMINI_FALLBACK_MODEL` set to empty, so that one model serves every call. The recorded runs differ by up to 9 cases between the two models.
- `PYTHONPATH` is that worktree's own `backend/src`. The shared `.venv` has an editable install of the main checkout, so without this an arm silently runs other code. Print `legallens.__file__` and `TOP_K` first and check both.
- Create the run folder first, and give `--report` an absolute path. At the tag, a missing folder loses the run after every call is spent.
- Steps 4 and 5 use one throwaway runner outside the repo, the same file for all arms: it calls `run_evaluation` as `evaluation/runner.py` does, saves `result.model_dump_json()` in the run folder, then renders the report. `evaluation/answer.py` and the golden set are the same at the tag and at the tip.
- A case that ends in an error is run again, in both modes, before anything is counted.

- [ ] **Step 1: Coverage, B and C:** `python -m legallens.evaluate --retrieval --report <run folder>/report.md`. Compare B's "Recall (all retrieved)" with C's "Recall (25 candidates)", by category and case by case. C's figure is close to the most its picks can reach.
- [ ] **Step 2: The Grader:** the same with `--grader`, three times on C and once each on A and B. On the 35 original cases every run on C needs at most 2 false Fallbacks and 0 false passes; count them from the per-case table, because the printed rates cover all 45. Record the lowest answerable score. Compare C's "Final Recall (all sent)" with B's "Recall (all retrieved)". If a run fails this, stop and report; do not tune the prompt on these cases.
  - **Early stop:** if in no run C sends more of the expected remedies Provisions than B, ship B and skip Steps 3 to 7. C then has only its order to offer, which Steps 4 and 5 are too small to measure.
- [ ] **Step 3: The backup model, once on C:** Step 2's command with `GEMINI_MODEL=gemini-3.1-flash-lite`. Record it; it has no pass mark.
- [ ] **Step 4: Remedies answers, three times per arm** (14 cases).
- [ ] **Step 5: The answers outside remedies, once per arm** (37 cases; the other five categories). Plain RAG is the same code in A and C, so the difference between those two columns shows how much runs vary by themselves.
- [ ] **Step 6: Grader time, A and C:** the evaluation paces its calls, which would inflate the figure. Instead use a throwaway script outside the repo that asks an unpaced `Answerer` the 14 remedies Queries 20 seconds apart and reads `stages_ms.grading` from the request log record. Compare medians and maximums.
- [ ] **Step 7: Follow-up answers, once each on A and C:** `python -m legallens.evaluate --follow-ups --report <run folder>/report.md`. They now answer from the picks too. Record it, and have a person read the answers that differ.
- [ ] **Step 8: Write `results.md`:** a table per step, then the cases whose CRAG answers were judged differently between arms, with the answers' differences read by a person and not only by the judge.
- [ ] **Step 9: Apply the decision rule and bring it to the user.** C ships only if all hold, otherwise ship B:
  - Over the three remedies runs, C has at least 3 more correct CRAG answers than B, out of 42.
  - In Step 5, C has at most 2 fewer correct CRAG answers than B.
  - The gain comes from at least two different cases. The 42 are 14 cases asked three times, so one case could otherwise decide it alone.
  - What ships, B or C, has at most 2 fewer correct CRAG answers than A in Step 5, and over the three remedies runs no fewer than A. Otherwise A stays.

  The user decides, and also decides on merging and deploying. If B ships, change `TOP_K` and its comment on a new branch from the tag, and set the spec's status to `wontfix` with the reason.
