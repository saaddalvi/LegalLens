# Remove the Contract features: plan

**Goal:** LegalLens only answers Queries about Indian law, with nothing left that only served Contracts.

**Architecture:** Work from the outside in, so every commit is green: the frontend stops using the Contract fields before the backend stops sending them, and the code stops using the tables before a migration drops them.

**Spec:** `.scratch/remove-contracts/spec.md`

## Global constraints

- "Contract" is also the Indian Contract Act. No bulk replacing and no deleting by filename.
- Do not touch `backend/evaluation/claims_to_label.md` or `claims_judged.json`.
- Never run `legallens.migrate`, or point `TEST_DATABASE_URL`, at the database in `backend/.env`.
- Do not change the text of any Ask prompt.

## Review focus

1. A Law conversation saved before this change, whose Points have a `clauses` field, still opens (Task 3).
2. Migrating a database that holds Contracts keeps its users and Law conversations (Task 4).
3. Signing in again after a session expires on Ask comes back to Ask, not to `/contracts` (Task 1).
4. An old `/contracts/...` link gives "not found" without asking the visitor to sign in (Task 1).
5. A user deleted in Clerk still loses all their data (Task 4).

## Tasks

- [x] **1. Frontend.** Move the shared parts out of `contracts/` and `clause-links.tsx` (confirm-delete, sign-in-again, `isModifiedClick`, the test fakes). Delete `contracts/`, the Clause components and types. Trim the answer view, the copied text, Markers, Trust labels, header, protected routes and landing page. Tests, lint, types and a production build pass.
- [x] **2. Evaluation.** Delete the Contract evaluation, its flags, sample Contracts, tests and its section of `report.md`. Tests pass.
- [x] **3. Backend.** Delete the `contracts` package and the `reembed_contracts` command. Trim the app module, LLM module, models, daily caps, Gemini embedder and the parameters of `shared.py` that only Contracts used. New test: a saved answer whose Points have `clauses` still loads. Drop `python-multipart`. Tests pass, with Postgres.
- [x] **4. Migration 0007.** Drops `contract_messages`, `contract_conversations`, `clauses`, `contracts` and `usage`. New test: from revision 0006 with a user, a Contract and a Law conversation, upgrading leaves the user and the Law conversation. Run only on the test database.
- [x] **5. Documents.** ADR 0009; README, `.env.example`, deploy wizard, `GLOSSARY.md`, `PRODUCT.md`, `DESIGN.md`, `.impeccable`, the guides. Delete `docs/guides/CONTRACTS.md`.
- [x] **6. Check.** Every remaining mention of "contract" or "clause" is about the Act, history or ordinary English. The running app: landing page, Ask, a saved conversation, `/contracts`.
- [ ] **7. The real database.** Only after the user says so: run migration 0007, which deletes the stored Contracts.
