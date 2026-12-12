# 05: Ask package

**What to build:** the ask package owns answering a Query about the law: the corrective pipeline, answering, the answer cache, the Citation check, the Fallback, the request log, the Ask models (Ask request, conversation Ask request, Ask response), the Law-conversation mixin with its tables, and the ask router (one-shot Ask, streamed Ask, and listing, opening and deleting Law conversations). The ask tests move into an ask tests folder. Module paths in the pipeline guide are updated. See `../spec.md`.

**Blocked by:** 03, 04

**Status:** ready-for-agent

- [x] The six answering modules live in ask, moved with history kept and with no logic changes.
- [x] The Ask models live in ask's models. The Law-conversation mixin and its tables live in ask and are still composed into `Database`, and the table-set test still passes.
- [x] The ask routes are defined in ask's router and mounted by the app factory. Ask, streamed Ask and the Law-conversation routes answer and stream exactly as before.
- [x] Ask imports only from core, law and ask.
- [x] Ask's tests (answering, Ask, streaming, answer cache, Citation check, Fallback, request log, Law conversations, Hindi, prompts) live in an ask tests folder.
- [x] Module paths in the pipeline guide are updated.
- [x] The full suite passes, with no change to what any existing test asserts.
