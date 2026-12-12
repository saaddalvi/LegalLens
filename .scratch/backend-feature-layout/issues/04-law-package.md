# 04: Law package

**What to build:** the law package owns the Corpus and browsing it: the Corpus, provision references, ingestion and Corpus building, the browse models (Act summary, Provision summary, Act index), and the browse router (the Acts list, one Act's index, and one Provision). `python -m legallens.build_corpus` keeps working through a thin top-level shim. The law tests move into a law tests folder. Module paths in the ingestion and data-flow guides are updated. See `../spec.md`.

**Blocked by:** 01, 02

**Status:** ready-for-agent

- [x] The Corpus, references, ingestion and Corpus-building modules live in law, moved with history kept and with no logic changes.
- [x] The browse models live in law's models. The browse routes are defined in law's router and mounted by the app factory from the shared context.
- [x] The Acts, Act index and Provision routes answer exactly as before.
- [x] `python -m legallens.build_corpus` still builds the Corpus, through a shim at the old location.
- [x] Law imports only from core and law.
- [x] Law's tests (ingestion, source adapters, mapping tables, record patches, references, Corpus, browse endpoints) live in a law tests folder.
- [x] Module paths in the ingestion and data-flow guides are updated.
- [x] The full suite passes, with no change to what any existing test asserts.
