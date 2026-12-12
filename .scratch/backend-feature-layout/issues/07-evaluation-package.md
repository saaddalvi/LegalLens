# 07: Evaluation package

**What to build:** the evaluation package owns the answer, retrieval and Contract evaluations, their report, and the evaluation runner. `python -m legallens.evaluate` keeps working through a thin top-level shim that also re-exports what existing callers import (the runner's entry and the retrieval run). The evaluation tests move into an evaluation tests folder. The README's evaluation section is updated if it names module paths. See `../spec.md`.

**Blocked by:** 06

**Status:** ready-for-agent

- [x] The four evaluation modules and the runner live in evaluation, moved with history kept and with no logic changes.
- [x] `python -m legallens.evaluate` runs as before, through a shim at the old location.
- [x] Evaluation's tests (evaluation, retrieval evaluation, Contract evaluation, report) live in an evaluation tests folder.
- [x] The full suite passes, with no change to what any existing test asserts.
