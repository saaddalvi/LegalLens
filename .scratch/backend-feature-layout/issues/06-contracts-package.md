# 06: Contracts package

**What to build:** the contracts package owns Contracts end to end: intake, Clauses, the Contract brief, Contract answering, re-embedding, the Contract models (Clause, Contract answer, brief terms, obligations, Flagged clause, Contract brief, Contract summary and detail), the Contract mixin with its four tables, and the contracts router (upload, list, open, ask, open and delete Contract conversations, delete a Contract). `python -m legallens.reembed_contracts` keeps working through a thin top-level shim. The contracts tests move into a contracts tests folder. Module paths in the Contracts guide are updated. See `../spec.md`.

**Blocked by:** 05

**Status:** ready-for-agent

- [x] The Contract modules live in contracts, moved with history kept and with no logic changes.
- [x] The Contract models live in contracts' models. The Contract mixin and its tables live in contracts and are still composed into `Database`, and the table-set test still passes.
- [x] The contracts routes are defined in contracts' router and mounted by the app factory. Every Contract route, including the streamed upload, answers exactly as before, daily caps included.
- [x] `python -m legallens.reembed_contracts` still works, through a shim at the old location.
- [x] Contracts imports only from core, law, ask and contracts.
- [x] Contracts' tests (Contracts, Clauses, Contract conversations, prompts, document reading, deletion and caps, re-embedding, conversation migration) live in a contracts tests folder.
- [x] Module paths in the Contracts guide are updated.
- [x] The full suite passes, with no change to what any existing test asserts.
