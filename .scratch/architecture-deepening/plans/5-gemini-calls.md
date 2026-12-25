# Gemini Calls Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One module calls Gemini, for the app and for the judge, and the evaluation's pacing counts every request.

**Architecture:** `core/gemini.py` owns the model, retries, the backup model, timeouts and pacing behind `ask(schema, prompt)`. `GeminiLLM` and `GeminiJudge` are given one and keep only their prompts.

**Tech Stack:** Python 3.14, langchain-google-genai 4.5, google-genai 3.3, pytest.

**Spec:** `.scratch/architecture-deepening/spec.md`, change 5

## Global Constraints

- No prompt text and no output schema changes.
- The app's calls keep: temperature 0, 30 seconds, `max_retries=3`, then `GEMINI_FALLBACK_MODEL` once.
- The judge's calls keep: temperature 0, `max_retries=1`, 30 seconds (60 for faithfulness), and never the backup model.
- `GeminiLLM()` with no arguments still works: `main.py` and its tests rely on it.
- No test may reach Google. Tests use a fake chat model or a server on 127.0.0.1.
- Branch: `gemini-calls`, from `main` with change 4 merged. Before starting: `docker start legallens-test-pg`.

## Review Focus

1. Gemini answers 503 and the client tries again: each try waits its turn (Task 1).
2. `GEMINI_FALLBACK_MODEL` is set while the evaluation runs: the judge still uses only its own model (Task 2).
3. Waiting for a turn takes longer than the timeout: the call does not time out because of it (Task 1).
4. Both models fail while an answer is being rewritten: the first answer is still kept. The existing tests in `test_answering.py` cover it and must pass unchanged but for how they build `GeminiLLM` (Task 1).

---

### Task 1: The caller

**Files:**
- Create: `backend/src/legallens/core/gemini.py`, `backend/tests/core/test_gemini.py`
- Modify: `backend/src/legallens/core/llm.py:285-345`, `backend/tests/core/test_llm_prompt.py`, `backend/tests/ask/test_answering.py:671-672`

**Interfaces:**
- Produces:

```python
# core/gemini.py
class Gemini:
    def __init__(self, model: str | None = None, *, fallback_model: str | None = None,
                 single_model: bool = False, max_retries: int = 3,
                 pace: Callable[[], None] | None = None,
                 chat_factory: Callable[[str], Any] | None = None): ...
    model_name: str                    # `model`, or GEMINI_MODEL, or "gemini-3.5-flash-lite"
    fallback_model_name: str | None    # `fallback_model`, or GEMINI_FALLBACK_MODEL
    def ask[T: BaseModel](self, schema: type[T], prompt: str, *, timeout: int = 30) -> T: ...

# core/llm.py
class GeminiLLM:
    def __init__(self, gemini: Gemini | None = None): ...   # None: Gemini()
```

`fallback_model_name` is None with `single_model`, and when it equals `model_name`. `pace` is called before every HTTP request. `chat_factory` is for tests: it is given the model's name only.

- [ ] **Step 1: Write the tests** in `test_gemini.py`.
  - Move there from `test_llm_prompt.py`: `FakeChat`, `llm_with` and the tests of the secondary model and of retries, except `test_a_failed_answering_call_is_one_kind_of_error...`, which stays. They now build `Gemini` and call `ask(RelevanceScore, "p").score`, with the same assertions.
  - New: `test_a_single_model_ignores_the_secondary_from_the_environment`: with `GEMINI_FALLBACK_MODEL` set, `Gemini("primary", single_model=True, ...)` has `fallback_model_name is None`, and a primary failure is raised.
  - New: `test_each_timeout_has_a_model_of_its_own`: record what `ChatGoogleGenerativeAI` is made with. Asking with 30, 60 and 30 makes two models, with timeouts 30 and 60.
  - New, against a local server. The fixture starts `http.server.HTTPServer(("127.0.0.1", 0), ...)`, sets `GOOGLE_GEMINI_BASE_URL` to it and `GOOGLE_API_KEY` to `"test"`, and answers 503 for the first `failures` requests, then `{"candidates": [{"content": {"role": "model", "parts": [{"text": "{\"score\": 0.5}"}]}, "finishReason": "STOP"}]}`:

```python
def test_every_try_waits_its_turn(gemini_server):
    server, turns = gemini_server(failures=1), []
    gemini = Gemini("m", max_retries=2, pace=lambda: turns.append(1))
    assert gemini.ask(RelevanceScore, "p").score == 0.5
    assert (server.requests, len(turns)) == (2, 2)

def test_a_call_to_the_secondary_model_waits_its_turn_too(gemini_server):
    server, turns = gemini_server(failures=1), []
    gemini = Gemini("m", fallback_model="n", max_retries=1, pace=lambda: turns.append(1))
    assert gemini.ask(RelevanceScore, "p").score == 0.5
    assert (server.requests, len(turns)) == (2, 2)

def test_waiting_for_a_turn_does_not_use_up_the_timeout(gemini_server):
    gemini_server(failures=0)
    gemini = Gemini("m", max_retries=1, pace=lambda: time.sleep(1.5))
    assert gemini.ask(RelevanceScore, "p", timeout=1).score == 0.5
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest -q tests/core/test_gemini.py`. Expected: a collection error, no module `legallens.core.gemini`.
- [ ] **Step 3: Implement.** Pacing is one argument to `ChatGoogleGenerativeAI`, given only when there is a `pace`:

```python
client_args={"event_hooks": {"request": [lambda _request: pace()]}}
```

This was tried on the installed versions: the hook ran once per request the server received, retries included. Chat models are kept per (name, timeout). LangChain is still imported on first use, so starting the app does not load it.

- [ ] **Step 4:** `GeminiLLM` calls `self._gemini.ask(...)`, and loses `_chat`, `_structured` and `_gemini_chat`. `model_name` and `fallback_model_name` pass through, as the runner prints them. `generate` still turns any failure of the call into `AnsweringCallFailed`, with the cause kept. In the tests, `GeminiLLM("m", chat_factory=f)` becomes `GeminiLLM(Gemini("m", chat_factory=f))`.
- [ ] **Step 5:** Run `.venv/bin/python -m pytest -q`. Expected: all pass, none skipped.
- [ ] **Step 6:** Commit: `Call Gemini through one module`

### Task 2: The judge and the evaluation use it

**Files:**
- Modify: `backend/src/legallens/evaluation/answer.py:623-745`, `backend/src/legallens/evaluation/runner.py:84-87,132-139,337-346`
- Test: `backend/tests/evaluation/test_evaluation.py`, `test_followup_evaluation.py:411-423,784,795-820`, `test_retrieval_evaluation.py:606-621`, `test_labels.py:366`
- Docs: `docs/guides/evaluation.md:74`, `docs/guides/pipeline.md:278`, `docs/guides/INTERVIEW_GUIDE.md:377`

**Interfaces:**
- Consumes: `Gemini` from Task 1
- Produces: `GeminiJudge(gemini: Gemini | None = None, *, show_citations: bool = False)`, where None means `judging_gemini()`; `judging_gemini(pace: Callable[[], None] | None = None) -> Gemini`, which is `Gemini(single_model=True, max_retries=1, pace=pace)`, in `evaluation/answer.py`

- [ ] **Step 1: Write the tests.**
  - `test_the_injection_check_...` stops patching LangChain: it gives `GeminiJudge` a `Gemini("fake", single_model=True, chat_factory=...)`, with the same assertions.
  - New in `test_evaluation.py`: `test_the_judge_never_uses_the_backup_model`: with `GEMINI_FALLBACK_MODEL` set, `judging_gemini().fallback_model_name is None`.
  - New in `test_evaluation.py`: `test_the_faithfulness_judge_is_given_a_minute`: a stub with `ask(schema, prompt, *, timeout=30)` records its timeouts. `verdict` gives 30 and `faithfulness` gives 60.
  - New in `test_followup_evaluation.py`: `test_the_answers_and_the_judge_share_one_pace`: fakes for `GeminiLLM` and `GeminiJudge` keep the `Gemini` they are given, `Gemini` is replaced in both modules by a recorder of its keyword arguments, and after `run_followups` both have the same `pace`, not None.
- [ ] **Step 2:** Run the evaluation tests. Expected: the new and changed tests FAIL.
- [ ] **Step 3: Implement.** The runner makes one `RateLimiter(args.per_minute)` per run and passes `limiter.wait` as `pace` to both. Delete `ThrottledLLM` and `ThrottledJudge`; `RateLimiter` stays. In the tests, the stand-ins for `GeminiLLM` and `GeminiJudge` now accept the `Gemini` they are given (`FakeGemini.__init__(self, gemini=None)`, `FakeModel.__init__(self, *args, **kw)`, `lambda gemini, **kw`).
- [ ] **Step 4:** Run `grep -rnE "Throttled|ChatGoogleGenerativeAI" src`. Expected: only `core/gemini.py`. Then run `.venv/bin/python -m pytest -q`. Expected: all pass, none skipped.
- [ ] **Step 5: Docs.** `--per-minute`: "Spaces every request to Gemini, retries and calls to the backup model included." Point `pipeline.md` and `INTERVIEW_GUIDE.md` at `core/gemini.py`.
- [ ] **Step 6:** Commit: `Judge through the same module, and pace every request`

### Task 3: A Follow-up rewrite takes no language

**Files:**
- Modify: `backend/src/legallens/core/llm.py:134-139,417-431`, `backend/src/legallens/ask/pipeline.py`
- Test: `tests/core/test_llm_prompt.py:414`, `tests/ask/test_answering.py`, `tests/ask/test_law_conversations.py:320,399,470`, `tests/evaluation/test_followup_evaluation.py:106,196,252` (all under `backend/`)

**Interfaces:**
- Produces: `LLM.standalone_law_query(self, query: str, history: Sequence[LawTurn]) -> str`: "rewritten in English, whatever its language, so that it can be understood without the earlier turns"

- [ ] **Step 1:** Before changing anything, save the rewrite prompt for one English and one Hindi Follow-up to the scratchpad, using the prompt-recording fake chat of `test_llm_prompt.py`.
- [ ] **Step 2:** Drop the argument in the protocol, in `GeminiLLM`, in the pipeline and in every fake. In `test_followup_evaluation.py`, the language recorded in `asked` goes, with any assertion on it.
- [ ] **Step 3:** Compare the two prompts with the saved ones. Expected: identical.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest -q`. Expected: all pass, none skipped.
- [ ] **Step 5:** Commit: `Stop promising a rewrite in a language the prompt never used`

### After merging

Ask the user before running `python -m legallens.evaluate --retrieval --grader` (35 Gemini calls, plus Voyage tokens). It is the smallest run through the new caller against the real service. It replaces the retrieval and Grader sections of `report.md`: compare them with the committed ones before keeping them.
