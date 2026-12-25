# Law Answering Without `shared.py` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One Query can be read top to bottom, with no change to any answer.

**Architecture:** Retrieval and the Verdict move to `ask/retrieval.py`. The rest of `shared.py` splits by owner: steps that make the answer go to a per-Query class in `pipeline.py`, and what surrounds them goes into `Answerer.answer`. Imports go answering → pipeline → retrieval.

**Tech Stack:** Python 3.14, pytest.

**Spec:** `.scratch/architecture-deepening/spec.md`, change 1

## Global Constraints

- `Answerer`'s constructor, `answer(...)` and everything in `answering.__all__` keep their names and signatures.
- No prompt, message text, Stage label or log field changes.
- In `tests/ask/test_answering.py`, only import lines may change, and tests may be added. If an existing assertion has to change, behaviour changed: stop.
- Branch: `law-answering`, from `main`. Commit messages are plain sentences, as in `git log`.
- Before starting: `docker start legallens-test-pg`. The full backend run must report no skipped tests. Do not point `TEST_DATABASE_URL` at any other database.

## Review Focus

1. The reader leaves while a Follow-up is being rewritten and that call fails: answering stops, and is not carried on with the raw Query (Task 2).
2. A repeated Query is served from the cache in a signed-in conversation: it is still saved (Task 2).
3. The answer is written but cannot be saved: the request fails, and the answer stays cached, so trying again costs no Gemini call (Task 2).
4. A conversation of more than ten turns: only the last ten reach the model (Task 2).

---

### Task 1: Give retrieval its own module

**Files:**
- Create: `backend/src/legallens/ask/retrieval.py`
- Modify: `ask/shared.py`, `ask/pipeline.py`, `evaluation/retrieval.py:18-24`, `evaluation/followup.py:23` (all under `backend/src/legallens/`), `backend/tests/ask/test_answering.py:33`, `docs/guides/pipeline.md`

**Interfaces:**
- Produces, in `legallens.ask.retrieval`: `TOP_K: int`, `CORRECT_THRESHOLD: float`, `INCORRECT_THRESHOLD: float`, `Verdict`, `verdict_for(score: float) -> Verdict`, `retrieve(query: str, corpus: Corpus) -> list[Provision]`

- [x] **Step 1:** In `test_answering.py`, change line 33 to `from legallens.ask.retrieval import TOP_K`.
- [x] **Step 2:** Run `cd backend && .venv/bin/python -m pytest -q tests/ask/test_answering.py`. Expected: a collection error, `No module named 'legallens.ask.retrieval'`.
- [x] **Step 3:** Move the six names above and the private `_ids` out of `shared.py`, unchanged, comments included. `shared.py` and `pipeline.py` import what they use. Delete `pipeline.py`'s `__all__`. Point both evaluation modules at `..ask.retrieval`.
- [x] **Step 4:** In `pipeline.md`, change `ask/shared.py` to `ask/retrieval.py` where it locates `retrieve()` and the three constants.
- [x] **Step 5:** Run `.venv/bin/python -m pytest -q`. Expected: all pass, none skipped.
- [x] **Step 6:** Commit: `Give retrieval and the Verdict a module of their own`

### Task 2: Fold the rest of `shared.py` into its owners

**Files:**
- Modify: `ask/pipeline.py`, `ask/answering.py`, `ask/request_log.py:19-20`
- Delete: `ask/shared.py`
- Test: `backend/tests/ask/test_answering.py`
- Docs: `docs/guides/pipeline.md`, `docs/guides/INTERVIEW_GUIDE.md:72-76,374-376`

**Interfaces:**
- Consumes: `legallens.ask.retrieval` from Task 1
- Produces, in `legallens.ask.pipeline`: `Cancelled`, `Decisions`, `SearchReport`, `StageCallback` (all as they are today), and

```python
class Pipeline:
    """Answers one Query by Corrective RAG (ADR 0001), or by plain RAG with crag=False."""
    def __init__(self, query: str, *, history: Sequence[LawTurn], corpus: Corpus, llm: LLM,
                 fallback: WebFallback, crag: bool, stage: StageCallback,
                 decisions: Decisions, report: SearchReport): ...
    def answer(self) -> AskResponse: ...
```

- Produces, in `legallens.ask.answering`: `HISTORY_TURNS`, `Stage`, `Answered`, `StageFailed` and `Answerer`, defined here and as they are today

- [x] **Step 1: Pin what no test covers without Postgres.** Add to `test_answering.py`, where `EARLIER`, `FOLLOW_UP`, `ask` and `AnswerCache` are already in scope:

```python
def cannot_save(_response):
    raise RuntimeError("database down")


def test_a_cancel_during_the_follow_up_rewrite_is_not_swallowed(make_answerer):
    cancel, seen = threading.Event(), []

    class LeavesWhileRewriting(FakeLLM):
        def standalone_law_query(self, *args):
            cancel.set()
            raise RuntimeError("provider down")

    with pytest.raises(Cancelled):
        ask(make_answerer(LeavesWhileRewriting()), FOLLOW_UP, history=EARLIER,
            cancel=cancel, on_stage=lambda s: seen.append(s.id))
    assert seen == ["scope_check", "follow_up"]


def test_a_cached_answer_is_saved_and_a_failed_save_fails_it(make_answerer):
    answerer = make_answerer(FakeLLM(), cache=AnswerCache())
    first, saved = ask(answerer).response, []
    assert ask(answerer, save=saved.append).response == first
    assert saved == [first]
    with pytest.raises(StageFailed) as caught:
        ask(answerer, save=cannot_save)
    assert (caught.value.stage, caught.value.report) == (None, None)


def test_an_answer_that_could_not_be_saved_is_still_cached(make_answerer):
    cache = AnswerCache()
    with pytest.raises(StageFailed) as caught:
        ask(make_answerer(FakeLLM(), cache=cache), save=cannot_save)
    assert caught.value.stage == "citation_check"
    assert caught.value.report.provisions
    assert cache.get(QUERY) is not None


def test_only_the_last_turns_reach_the_model(make_answerer):
    got = []

    class Listening(FollowUpLLM):
        def classify(self, query, history=()):
            got.extend(t.query for t in history)
            return super().classify(query, history)

    turns = [LawTurn(query=str(n), response=EARLIER[0].response) for n in range(HISTORY_TURNS + 2)]
    ask(make_answerer(Listening()), history=turns)
    assert got == [str(n) for n in range(2, HISTORY_TURNS + 2)]
```

Import `HISTORY_TURNS` from `legallens.ask.answering`.

- [x] **Step 2:** Run them with `-k "swallowed or saved or last_turns"`. Expected: PASS on the old code, because they record today's behaviour.
- [x] **Step 3: Write `Pipeline`.** `answer()` reads in Stage order: scope check, Follow-up rewrite, the Corpus, generation and check. Move the existing code into private methods:

| Today | Becomes |
|---|---|
| the refusal inside `answer_query` | `_refuse(scope) -> AskResponse` |
| `_standalone_or_original` + `rewrite_follow_up` | `_standalone_query() -> str` |
| `consult_corpus` | `_consult_corpus(search_query) -> tuple[list[Provision], list[FallbackSource]]` |
| `search_fallback` | `_search_web(search_query) -> list[FallbackSource]` |
| `_answer` | `_answer_from(provisions, sources) -> AskResponse` |
| `generate_checked` | `_generate_checked(provisions, sources) -> tuple[Generation, CheckedPoints] \| None` |

`trust_label`, `refusal`, `with_superseding`, `_worse_supported`, `_error_name` and the message constants stay functions and constants of the module.

Three points the move leaves open:
  - `CheckOutcome` goes. "Failed" is `bool(checked.hallucinated)`. "Unshown" is `checked.unshown and not checked.hallucinated`.
  - In `_standalone_query` and `_search_web`, the `try` holds only the model and web calls. No Stage is named inside it, so `Cancelled` cannot be raised there, and both `except Cancelled: raise` guards go.
  - `rewritten.strip() or query` stays outside the `try`. `report.rewrite_failed` is set in the `except`.

- [x] **Step 4: Write the run into `Answerer.answer`.** The body of `shared.run`, with `work` replaced by: use the cache hit, or run `Pipeline(...).answer()` and then `cache.put`. `history` is cut to `HISTORY_TURNS` once, before the `Pipeline` is made. The failed-save log line stays type-only.
- [x] **Step 5:** Delete `shared.py`. In `request_log.py`, replace the `TYPE_CHECKING` block with `from .pipeline import Decisions`.
- [x] **Step 6:** Run `grep -rnE "shared\b" src/legallens/ask src/legallens/evaluation`. Expected: no reference to the module. Then run `.venv/bin/python -m pytest -q`. Expected: all pass, none skipped.
- [x] **Step 7: Docs.** In `pipeline.md`, replace each mention of `ask/shared.py`, `run()`, `answer_query(...)`, `consult_corpus()`, `search_fallback()`, `generate_checked()` and `_standalone_or_original()` with the new name and file. In `INTERVIEW_GUIDE.md`, the `shared.py` row becomes `retrieval.py`: "Retrieval and the Verdict thresholds". Check with `grep -rnE "shared\.py|answer_query|generate_checked|consult_corpus" docs/guides README.md`; expected: nothing.
- [x] **Step 8:** Commit: `Fold the shared answering steps into Law answering`
