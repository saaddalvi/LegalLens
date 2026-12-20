# 01: Move both answerers onto one shared module

**What to build:** a refactor. Build the shared synchronous module in the ask package and move `Answerer` and `ContractAnswerer` onto it. Answers, Trust labels, Citations, Clause references, Stages, streaming frames and request log fields all stay the same. See `../spec.md`.

**Blocked by:** None (can start immediately)

**Status:** done

Two differences are intended:

- If loading a Contract conversation's earlier turns fails, the user gets a 503 before the stream starts, not an `error` frame inside it.
- A failed web search for a Contract Query is logged by type only.

- [x] The run, the Corpus part, the check loop and the Trust label decision each exist once, in the ask package.
- [x] The Law pipeline has one path into generation instead of five.
- [x] Nothing in the ask package mentions Clauses or Contracts because of this change, and the layering test passes.
- [x] `ContractAnswerer` is synchronous and takes earlier turns and a save step, as `Answerer` does. Its store only reads and searches Clauses.
- [x] The Contract ask route loads the earlier turns before it counts the Query against the daily cap, so a 404 or 503 costs the user nothing.
- [x] A conversation that is missing or not the caller's is still a 404 before any work.
- [x] A reader who leaves during any Stage, the last one included, saves nothing, for both kinds of Conversation.
- [x] The Fallback still never receives Contract text (ADR 0006), and its existing tests pass unchanged.
- [x] Today's Trust label rules are kept for now, including the difference between Clauses and Provisions. Ticket 02 changes them.
- [x] No existing test changes what it asserts about an answer. The inline store in the "left during the last Stage" test may change shape.
- [x] New tests cover the 503 for earlier turns that cannot be loaded, and type-only logging of a failed Contract web search.
- [x] `docs/guides/pipeline.md`, `CONTRACTS.md` and any other guide that names the moved code are updated.
- [x] The whole backend suite passes with a test Postgres running.

## Comments

2026-12-20: Checked against the code. The Trust label rule this ticket kept unchanged was then changed by ticket 02. Backend suite: 720 passed with a test Postgres. Frontend: 302 passed.
