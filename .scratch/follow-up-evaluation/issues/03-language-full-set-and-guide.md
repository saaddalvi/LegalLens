# 03: Hindi and answer-dependent Follow-ups, the full set, and the guide

**What to build:** the Follow-up evaluation covers Hindi Follow-ups and Follow-ups that depend on an earlier answer, reaches about 20 cases, breaks every figure down by case kind, and is documented in the evaluation guide. See `../spec.md`.

**Blocked by:** 01, 02

**Status:** ready-for-agent

- [ ] The rewrite is checked to be in the Follow-up's language, using the app's own language detection, and the check is reported with counts.
- [ ] Cases are added for a Hindi Follow-up on an English first turn and for Follow-ups whose meaning comes from the earlier answer rather than the earlier Query, bringing the set to about 20 hand-written cases covering every kind in the spec.
- [ ] Every figure (scope-check correctness, recall with and without the rewrite, language check, accuracy) is broken down by case kind, with counts.
- [ ] `--follow-ups` accepts a case-kind filter, and a filtered run replaces the whole section, as the other sections do.
- [ ] The evaluation guide has a row for the new evaluation, a description of its command, data and scoring, and its limits: a small hand-written set, an unvalidated judge, a single run and pinned history.
- [ ] If a real run has been done, its figures are added to the guide; otherwise the guide says none is recorded yet.
- [ ] Tests cover the language check, the per-kind breakdown and the kind filter.
