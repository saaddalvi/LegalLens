# Private Logs and Empty Answers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Text from a Query or a model reply never reaches the server log through an error, and an answer with no Points is never shown, saved or cached.

**Architecture:** A new `core/errors.py` describes an exception without its message, and the three handlers in `ask/` that log a traceback use it instead. An answer with no Points becomes a failed model call inside `GeminiLLM`: it asks once more, then raises `AnsweringCallFailed`, which the pipeline and the Answerer already handle.

**Tech Stack:** Python 3.14, pytest, ruff. No new dependency and no frontend change.

**Spec:** none; this plan fixes two findings of the review of 2026-12-27:

1. `ask/answering.py:194`, `ask/pipeline.py:167` and `ask/pipeline.py:203` call `log.exception`. The traceback includes the messages of chained errors, and a parsing error quotes the model's reply.
2. When Gemini returns `{"points": []}`, or only blank Points, the reader gets a Trust label with no text. The blank answer is saved, and one with web sources is cached for 24 hours. A Hallucinated citation whose rewrite is empty ends the same way.

## Decisions

- **An empty answer that stays empty is an error, not a "cannot answer" message.** `CANNOT_ANSWER_RELIABLY` blames the citations, which would be untrue. As an error, nothing is saved or cached, and the reader sees "The service is unavailable right now" with "Try again".
- **There is one second try, inside `GeminiLLM`, not the pipeline.** The model runs at temperature 0, so it may well come back empty again; what matters is that the reader then gets an error they can retry. A second try in the pipeline would show the `citation_recheck` Stage, "A citation could not be verified", which would also be untrue, and would count in the evaluation's recheck rates.
- **The evaluation treats an empty answer as a failed case.** Until now it was scored as an answer. It will be retried, then left out of the averages and reported as failed, like any other failed call. Keep this in mind when comparing with earlier results.
- **Tracebacks are given up in `ask/` only.** In their place the log has the error types, any HTTP status, and the file and line in our code.
- **Out of scope:** `main.py`'s `log.exception` calls (they handle no Query or reply), the evaluation's (its cases are hand-written), and blank answers already saved.

## Global Constraints

- The JSON schema and the prompts sent to Gemini do not change.
- No Stage, `Decisions` field, API field or on-screen text is added or changed.
- Layering (ADR 0008): `core` imports nothing from `law`, `ask` or `evaluation`.
- No live calls to Gemini, Voyage or Tavily.
- Branch: `private-logs-and-empty-answers`, from `main`. Commands run from `backend/`.
- `main` already has 2 ruff errors and 4 unformatted files. Leave them; add none.

## Review Focus

1. A missing or spent key can still be diagnosed: `VOYAGE_API_KEY is not set` and a 429 from Gemini both show in the log (Task 1).
2. A Query in the error of a failed Follow-up rewrite or web search stays out of the log, though the answer itself succeeds (Task 1).
3. A reply whose Points are all blank text counts as empty (Task 2).
4. A Hallucinated citation whose rewrite is empty fails, instead of showing a blank answer (Task 2).
5. An empty rewrite of an answer that was usable still leaves the first answer (Task 2).

---

### Task 1: Errors are logged without their text

**Files:**
- Create: `backend/src/legallens/core/errors.py`
- Modify: `backend/src/legallens/ask/answering.py:189-196`, `backend/src/legallens/ask/pipeline.py:161-204, 267-274, 287-291`
- Modify: `docs/guides/DATA_FLOW.md:236`
- Test: `backend/tests/core/test_errors.py` (create), `backend/tests/ask/test_answering.py`

**Interfaces:**
- Produces: `error_summary(exc: BaseException) -> str` in `legallens.core.errors`

Its format is `"<Type>[ <status>][ (<message>)][ <- <cause, the same way>]...[ at <file>:<line>]"`:
- **Chain:** follow `__cause__`, else `__context__` unless `__suppress_context__` is set. Stop at an exception already seen.
- **Status:** `exc.code` when it is an `int` (`google.genai` errors), else `exc.response.status_code` when there is one (`httpx.HTTPStatusError`).
- **Message:** for `EmbeddingError` only, whose docstring promises that it never quotes the texts sent.
- **Place:** going from the last exception in the chain back to the first, the last `legallens` frame of the first traceback that has one. File name only. Left out when none has one, since a library's own `main.py` or `errors.py` would read as ours. The last exception alone is not enough: LangChain catches Gemini's error and raises its own, so the original has no frame of ours.

- [ ] **Step 1: Write the failing tests** in `backend/tests/core/test_errors.py`

```python
SECRET = "my husband beats me"


def caught(raise_it) -> BaseException:
    try:
        raise_it()
    except Exception as exc:
        return exc
    raise AssertionError("nothing was raised")


def test_a_chain_is_named_by_type_and_place_without_its_text():
    class UnreadableChat:
        def with_structured_output(self, schema):
            return RunnableLambda(lambda _: RelevanceScore.model_validate({"score": SECRET}))

    llm = GeminiLLM(Gemini("m", chat_factory=lambda name: UnreadableChat()))
    summary = error_summary(caught(lambda: llm.generate("q", [])))
    # Ours, not the library's file where it was raised.
    assert summary.startswith("AnsweringCallFailed <- ValidationError at gemini.py:")
    assert SECRET not in summary


def test_an_error_the_library_wrapped_is_still_placed_in_our_code():
    def reply(_prompt):
        try:
            raise ValueError(SECRET)
        except ValueError as exc:
            raise RuntimeError(SECRET) from exc

    class WrappingChat:
        def with_structured_output(self, schema):
            return RunnableLambda(reply)

    llm = GeminiLLM(Gemini("m", chat_factory=lambda name: WrappingChat()))
    summary = error_summary(caught(lambda: llm.generate("q", [])))
    assert summary.startswith("AnsweringCallFailed <- RuntimeError <- ValueError at gemini.py:")
    assert SECRET not in summary


def test_an_http_status_is_kept():
    request = httpx.Request("POST", "https://api.tavily.com/search")
    response = httpx.Response(429, request=request)
    # Neither error passed through our code, so neither has a place.
    assert error_summary(caught(response.raise_for_status)) == "HTTPStatusError 429"
    gemini = errors.ClientError(429, {"error": {"message": SECRET, "status": "RESOURCE_EXHAUSTED"}})
    assert error_summary(gemini) == "ClientError 429"


def test_an_embedding_error_keeps_its_message():
    assert error_summary(EmbeddingError("VOYAGE_API_KEY is not set")) == (
        "EmbeddingError (VOYAGE_API_KEY is not set)"
    )


def test_a_chain_that_loops_ends():
    a, b = ValueError(), KeyError()
    a.__cause__, b.__cause__ = b, a
    assert error_summary(a) == "ValueError <- KeyError"
```

`errors` is `google.genai.errors`.

- [ ] **Step 2: Run them to see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_errors.py -q`
Expected: a collection error, `No module named 'legallens.core.errors'`

- [ ] **Step 3: Implement `error_summary`** in `backend/src/legallens/core/errors.py`, as specified under Interfaces

- [ ] **Step 4: Run them to see them pass**

Run: `.venv/bin/python -m pytest tests/core/test_errors.py tests/core/test_layering.py -q`
Expected: PASS

- [ ] **Step 5: Write the failing tests of the three handlers** at the end of `backend/tests/ask/test_answering.py`

`QuotingLLM(FakeLLM)` takes `score` and `fails`, the name of one method. That method raises `ValueError(f"cannot parse: {QUERY}")`, and the others behave as in `FakeLLM`. `standalone_law_query` returns the Query unless it is the one that fails.

```python
@pytest.mark.parametrize(("fails", "stage"), [("classify", "scope_check"), ("grade", "grading"), ("generate", "generation")])
def test_a_failed_stage_is_logged_without_what_its_error_quotes(make_answerer, caplog, fails, stage):
    with pytest.raises(StageFailed):
        ask(make_answerer(QuotingLLM(score=0.9, fails=fails)))
    assert QUERY not in caplog.text
    assert f"answering failed in stage {stage}: ValueError at " in caplog.text


@pytest.mark.parametrize(
    ("fails", "history", "logged"),
    [("standalone_law_query", EARLIER, "follow-up rewrite failed"), ("rewrite", (), "web Fallback failed")],
)
def test_a_failure_the_answer_survives_is_logged_without_what_it_quotes(make_answerer, caplog, fails, history, logged):
    answered = ask(make_answerer(QuotingLLM(score=0.5, fails=fails)), history=history)
    assert answered.response.answer
    assert QUERY not in caplog.text
    assert f"{logged}: ValueError at " in caplog.text
```

- [ ] **Step 6: Run them to see them fail**

Run: `.venv/bin/python -m pytest tests/ask/test_answering.py -q -k "quotes"`
Expected: 5 failed, each on `assert QUERY not in caplog.text`

- [ ] **Step 7: Use `error_summary` in the handlers**, at level `error`, with these messages:
  - `answering.py`: `"answering failed in stage %s: %s"`. The branch for a failed save stays as it is.
  - `pipeline.py`: `"follow-up rewrite failed: %s"` and `"web Fallback failed: %s"`
  - `pipeline.py`, `"rewrite failed, first answer kept: %s"` (stays a warning): use `error_summary` here too, and delete `_error_name`.
  - Beside the one in `answering.py`, keep the reason: `# No traceback: an error may quote the Query or the model's reply.`

- [ ] **Step 8: Correct the guide.** Replace the first bullet at `docs/guides/DATA_FLOW.md:236` with:

```markdown
- **`/ask`**, its web Fallback included, logs a failure as the types of its errors, any HTTP status, and the file and line (`error_summary` in `core/errors.py`). It leaves out the messages and the traceback, because an error can quote the Query or the model's reply. Only an embedding error keeps its message, which never quotes the texts sent.
```

- [ ] **Step 9: Run everything and commit**

Run: `.venv/bin/python -m pytest -q && .venv/bin/ruff check src/legallens/core src/legallens/ask tests/core tests/ask`, then `.venv/bin/ruff format --diff src/legallens/core src/legallens/ask tests/core tests/ask`
Expected: all pass; `All checks passed!`; the only formatting difference is the existing one at `tests/ask/test_answering.py:173`

```bash
git add src/legallens/core/errors.py src/legallens/ask tests/core/test_errors.py tests/ask/test_answering.py ../docs/guides/DATA_FLOW.md
git commit -m "Log a failed answer without the text its error quotes"
```

---

### Task 2: An answer with no Points is a failed call

**Files:**
- Modify: `backend/src/legallens/core/llm.py:118-129, 276-306`
- Modify: `docs/guides/pipeline.md:63` and the table in its section 7
- Test: `backend/tests/core/test_llm_prompt.py`, `backend/tests/ask/test_answering.py`

**Interfaces:**
- Consumes: from Task 1, a log line that names the cause of an `AnsweringCallFailed`
- Produces: `class NoPoints(Exception)` in `core/llm.py`. `GeminiLLM.generate` returns a `Generation` with at least one Point, or raises `AnsweringCallFailed`.

- [ ] **Step 1: Give the existing fakes a Point.** `GeminiLLM.generate` is about to refuse the `schema(points=[])` that three fakes in `test_llm_prompt.py` (lines 140, 157 and 295) return. Replace each with `schema(points=[A_POINT])`, and call `generated(A_POINT, sources=...)` in `test_web_sources_are_listed_with_ids_from_1`, where:

```python
A_POINT = {"text": "An answer.", "provisions": [], "web_sources": []}
```

Run: `.venv/bin/python -m pytest tests/core/test_llm_prompt.py -q`
Expected: PASS, as before

- [ ] **Step 2: Write the failing tests** in `test_llm_prompt.py`

`RepliesChat(*replies)` answers each call with the next list of points, as `schema(points=reply)`, and counts its `calls`. Build the LLM as the other tests do, with `GeminiLLM(Gemini("primary", chat_factory=lambda name: chat))`.

```python
BLANK = {"text": "  ", "provisions": [], "web_sources": []}


@pytest.mark.parametrize("empty", [[], [BLANK]], ids=["no_points", "blank_points"])
def test_an_empty_answer_is_asked_for_once_more(empty):
    chat = RepliesChat(empty, [A_POINT])
    assert llm_of(chat).generate("q", []).answer == "An answer."
    assert chat.calls == 2


def test_an_answer_that_stays_empty_is_a_failed_call():
    chat = RepliesChat([], [])
    with pytest.raises(AnsweringCallFailed) as caught:
        llm_of(chat).generate("q", [])
    assert isinstance(caught.value.__cause__, NoPoints)
    assert chat.calls == 2
```

- [ ] **Step 3: Write the failing tests of what the reader gets** in `test_answering.py`, after `test_a_failed_rewrite_of_a_hallucination_fails_the_request`

First extend `ScriptedChat`: a reply of `EMPTY` (`EMPTY = "empty"`) returns `{"points": []}`. Its other replies are unchanged.

```python
def test_an_empty_answer_is_neither_saved_nor_cached(make_answerer, caplog):
    cache, saved = AnswerCache(), []
    answerer = make_answerer(gemini(ScriptedChat(EMPTY, EMPTY)), cache=cache)
    with pytest.raises(StageFailed) as caught:
        ask(answerer, save=saved.append)
    assert caught.value.stage == "generation"
    assert saved == [] and cache.get(QUERY) is None
    assert "AnsweringCallFailed <- NoPoints" in caplog.text


def test_a_hallucination_with_an_empty_rewrite_fails_the_request(ask_wages):
    with pytest.raises(StageFailed) as caught:
        ask_wages(gemini(ScriptedChat([GHOST], EMPTY, EMPTY)))
    assert caught.value.stage == "citation_recheck"


def test_an_empty_rewrite_leaves_a_usable_first_answer(ask_wages):
    _, answered = ask_wages(gemini(ScriptedChat([SHOWN, NOT_SHOWN], EMPTY, EMPTY)))
    assert answered.response.answer == "First."
    assert rechecks(answered) == (False, True, False)
```

- [ ] **Step 4: Run them to see them fail**

Run: `.venv/bin/python -m pytest tests/core/test_llm_prompt.py tests/ask/test_answering.py -q -k "empty"`
Expected: `test_llm_prompt.py` cannot import `NoPoints`. Add the class (Step 5) and run again: 5 failed, as no second call is made. `test_an_empty_rewrite_leaves_a_usable_first_answer` passes already: it guards behaviour that must not change.

- [ ] **Step 5: Implement in `core/llm.py`**
  - `class NoPoints(Exception)`, with the docstring `"""The model's reply had no Point with any text in it."""`
  - `_write_answer(self, schema, prompt: str) -> Generation`: up to 2 calls of `self._gemini.ask`, returning the first `Generation` that has Points. After two without, `raise AnsweringCallFailed() from NoPoints()`. A call that raises fails at once, as now: `Gemini` has already retried it.
  - Add "or a reply with no Points, twice" to the docstring of `AnsweringCallFailed`, and "Never without Points: raises AnsweringCallFailed" to that of `LLM.generate`.
  - Leave `_worse_supported` in `pipeline.py` as it is: it still guards other `LLM` implementations.

- [ ] **Step 6: Run them to see them pass**

Run: `.venv/bin/python -m pytest tests/core/test_llm_prompt.py tests/ask/test_answering.py -q`
Expected: PASS

- [ ] **Step 7: Correct the guide**, `docs/guides/pipeline.md`
  - Line 63, after "Retries and the optional second model (section 3)", add: ", and one more try when an answer comes back with no Points,"
  - Section 7, a new row after "The model call for that rewrite fails...":

```markdown
| The model writes an answer with no Points | Asked once more. If that is empty too, the call has failed: HTTP 503 or an SSE `error` event, and nothing is saved or cached. In a rewrite, it is handled as a failed rewrite |
```

- [ ] **Step 8: Run everything, with the database tests, and commit**

Run: `docker start legallens-test-pg`, then `.venv/bin/python -m pytest -q && .venv/bin/ruff check src/legallens/core src/legallens/ask tests/core tests/ask`, then the `ruff format --diff` command of Task 1
Expected: all pass, no database test skipped; `All checks passed!`; the same single formatting difference

```bash
git add src/legallens/core/llm.py tests/core/test_llm_prompt.py tests/ask/test_answering.py ../docs/guides/pipeline.md
git commit -m "Treat an answer with no Points as a failed model call"
```

---

## After merging

The backend does not redeploy on a push. Build and push a new image (README, Deploy, step 3) and set it in Railway. The restart also clears any blank answer still in the cache.
