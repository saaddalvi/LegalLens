# 01: Move both answerers onto one shared module

**What to build:** a refactor. Build the shared synchronous module in the ask package and move `Answerer` and `ContractAnswerer` onto it. Answers, Trust labels, Citations, Clause references, Stages, streaming frames and request log fields all stay the same. See `../spec.md`.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

Two differences are intended:

- If loading a Contract conversation's earlier turns fails, the user gets a 503 before the stream starts, not an `error` frame inside it.
- A failed web search for a Contract Query is logged by type only.

- [ ] The run, the Corpus part, the check loop and the Trust label decision each exist once, in the ask package.
- [ ] The Law pipeline has one path into generation instead of five.
- [ ] Nothing in the ask package mentions Clauses or Contracts because of this change, and the layering test passes.
- [ ] `ContractAnswerer` is synchronous and takes earlier turns and a save step, as `Answerer` does. Its store only reads and searches Clauses.
- [ ] The Contract ask route loads the earlier turns before it counts the Query against the daily cap, so a 404 or 503 costs the user nothing.
- [ ] A conversation that is missing or not the caller's is still a 404 before any work.
- [ ] A reader who leaves during any Stage, the last one included, saves nothing, for both kinds of Conversation.
- [ ] The Fallback still never receives Contract text (ADR 0006), and its existing tests pass unchanged.
- [ ] Today's Trust label rules are kept for now, including the difference between Clauses and Provisions. Ticket 02 changes them.
- [ ] No existing test changes what it asserts about an answer. The inline store in the "left during the last Stage" test may change shape.
- [ ] New tests cover the 503 for earlier turns that cannot be loaded, and type-only logging of a failed Contract web search.
- [ ] `docs/guides/pipeline.md`, `CONTRACTS.md` and any other guide that names the moved code are updated.
- [ ] The whole backend suite passes with a test Postgres running.
