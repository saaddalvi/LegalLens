# 01: Follow-up rewrite recall against the raw Query

**What to build:** `python -m legallens.evaluate --follow-ups` runs a first set of hand-written two-turn Law conversation cases (pronoun or ellipsis, and named-Provision switch) and reports, in its own report section, how well the app's rewrite of each Follow-up finds the expected Provisions compared with searching the raw Query. See `../spec.md`.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] A case file beside the golden set holds cases with an id, a kind, hand-written pinned earlier turns, the Follow-up, expected Provisions and reference points. A first handful of cases covers pronoun or ellipsis and named-Provision Follow-ups.
- [ ] The run takes each Follow-up through the app's own rewrite and retrieval steps with the pinned history, and the raw Query with no history, and reports Recall@10 for both, overall and per case.
- [ ] Per-case detail shows the rewrite text and the rank of each expected Provision.
- [ ] No answer cache is read or written.
- [ ] A failed call is retried, then reported and excluded; the run is throttled like the other evaluations.
- [ ] An expected Provision missing from the Corpus is reported as a case-set error and excluded.
- [ ] The section states the run date and the models, and a run replaces only its own section; other runs leave it alone.
- [ ] The option excludes `--contracts` and `--retrieval`.
- [ ] Tests drive `run_followup_evaluation()` with fakes, covering a rewrite that recovers a Provision the raw Query misses, the exclusions and the section rendering. A drift test holds the evaluation's rewrite and retrieval to the app's answer path.
