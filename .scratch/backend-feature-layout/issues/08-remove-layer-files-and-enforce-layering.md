# 08: Remove the old layer files and enforce the layering

**What to build:** the contract step. The old top-level models and database modules are now empty, or nearly so. Delete them, and move anything left to its owning package. Add the layering test so the dependency order `evaluation → contracts → ask → law → core` is enforced from now on. Update the auth-and-database guide and the README where they name module paths, and record the layout and the layering rule as the next ADR. See `../spec.md`.

**Blocked by:** 07

**Status:** ready-for-agent

- [x] The top-level models and database modules no longer exist. Nothing imports them.
- [x] The top level holds only the app module, the migration runner, the migrations and the three command shims.
- [x] A layering test walks the backend package's imports and fails if any module imports from a package later in `evaluation → contracts → ask → law → core`. The shims and the app module are exempt as the composition root.
- [x] The table-set test still passes, and autogenerate proposes no changes.
- [x] The auth-and-database guide and the README name the new module locations.
- [x] An ADR records the package layout, the layering rule and the deferred follow-ups (splitting the LLM client per feature, and separate database stores).
- [x] The full suite passes, with no change to what any existing test asserts.
