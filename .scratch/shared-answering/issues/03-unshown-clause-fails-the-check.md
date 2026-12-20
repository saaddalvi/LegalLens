# 03: Fail the check when an answer names a Clause it was not shown

**What to build:** when the model names a Clause although none was shown to it, the check fails: the answer is regenerated once and then blocked, as already happens when Clauses were shown. A blocked Contract answer gets its own message. See `../spec.md`.

**Blocked by:** 01

**Status:** done

- [x] A Clause number returned when no Clause was shown triggers one regeneration. A clean second answer is shown, and a second failure is blocked.
- [x] This includes web-only Contract answers, which skip the check today. They now run the `citation_check` Stage, so the reader sees one more Stage.
- [x] `test_a_clause_the_model_was_not_shown_cannot_be_quoted` is updated to the new outcome. This is the one existing assertion meant to change.
- [x] A blocked Contract answer says, in English or Hindi, that a reference to the Contract or the law could not be verified. Blocked Law answers keep today's message.
- [x] Citations named when no Provision was shown are still discarded without failing the check.
- [x] The code comment, and sections 5.8 and 5.10 of `CONTRACTS.md`, describe what the code does.
- [x] The backend suite passes with a test Postgres running.
- [x] After tickets 02 and 03 are both done, ask the user before rerunning the Contract evaluation. It spends Gemini quota. If it runs, look for answers that are newly blocked.

## Comments

2026-12-20: Checked against the code. The Contract evaluation run after the change is recorded in `cd192ba`. Backend suite: 720 passed with a test Postgres. Frontend: 302 passed.
