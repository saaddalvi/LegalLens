# 01: Core package and shared model vocabulary

**What to build:** a prefactor with no visible change. A new core package holds the shared infrastructure that no feature owns: auth, rate limiting, language detection, embeddings and the LLM client. Core also gets its own models module holding the shared vocabulary that the LLM client and several features use: Provision, Citation, Fallback source, Trust label, Conversation reference and summary, both conversation turn types (Contract and Law), and Clause reference. All importers, in source and tests, point at the new locations. No re-export shims are left behind. The tests for these modules move into a core tests folder. A table-set test goes in now, before anyone touches the database. See `../spec.md`.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [x] The five infrastructure modules live in core and are moved with history kept (`git mv`), with no logic changes.
- [x] The shared vocabulary lives in core's models. Feature-specific models stay in the old top-level models module for now.
- [x] Nothing in core imports from outside core.
- [x] A new test asserts the declarative base's metadata holds exactly the 8 tables: `users`, `contracts`, `clauses`, `contract_conversations`, `contract_messages`, `law_conversations`, `law_messages`, `usage`.
- [x] The tests for the moved modules live in a core tests folder, and the shared test configuration stays at the tests root.
- [x] The full suite passes, with no change to what any existing test asserts.
