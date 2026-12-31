# Results of the acceptance runs

Runs of 2026-12-30 and 2026-12-31, one per arm, with `voyage-4-large` and `gemini-3.5-flash-lite`, no backup model. The reports are in `results/`.

| | A, today (top 10) | B, top 15 | C, picks |
|---|---|---|---|
| Expected Provisions sent, 40 cases | 95% | 100% | 100% at most |
| Expected Provisions sent, 14 remedies cases | 86% | 100% | 100% at most |
| Right Verdicts | 41 of 44 | 43 of 45 | not run |
| False Fallbacks | 3 of 39 | 2 of 40 | not run |
| False passes | 0 of 5 | 0 of 5 | not run |

C's coverage is its "Recall (25 candidates)".

- **B against A:** `rem-wages` went from ambiguous (0.50) to correct (1.00), and `rem-consumer-appeal` from a retrieval miss (0.00) to correct (1.00). No Verdict got worse. `hi-mta-deposit` fell from 1.00 to 0.80, still correct. `rem-deposit` and `rem-injury` stay ambiguous at 0.50 in both.
- **Decision rule:** B sends every expected remedies Provision, so C cannot send more, and the early stop applies: ship B and skip Steps 3 to 7. The Grader was not run on C, since no result could change that.
- **Not measured:** whether B's answers are better than A's, how long B's answers take, and whether C's order would improve answers.
