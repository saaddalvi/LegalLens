# Let the Grader pick the best Provisions

Status: wontfix

Approved 2026-12-30, closed 2026-12-31: `TOP_K = 15` ships instead. See the last comment and `results.md`.

Terms are defined in `GLOSSARY.md`. "Piece" is the searchable part of a long Provision (ADR 0002 amendment).

## Problem

Retrieval keeps the 10 Provisions closest to the Query by embedding. "What can I do?" Queries lose Provisions that way: Code on Wages 45 (where to claim unpaid wages) ranks 12th in English, and Code on Wages 17 ranks 12th in Hindi. Recall@10 is 75% on the four remedies cases and 100% on the English and Hindi ones.

## Solution

Search for 25 candidates instead of 10. The Grader, which already reads what was retrieved, also names the 10 most useful. Generation gets those. There is no new provider and no extra model call.

## Goals and non-goals

- **Goal:** better answers to "What can I do?" Queries, with nothing else getting worse.
- **Non-goals:** new Verdict thresholds, a different Gemini model, any change to plain RAG or to the Fallback.
- **It fails if** Recall improves but answers do not, or if more covered Queries are sent to the web.

## Approaches

| Approach | For | Against |
|---|---|---|
| **Grader picks (chosen)** | No new provider or call; best ranking in the trial | More code; one prompt now does two jobs |
| `TOP_K = 15` | One line; also found every expected Provision | About 50% more Provisions sent to generation |
| Voyage `rerank-3` | A purpose-built ranker; about 0.5 s a Query | The free tier allows about two Queries a minute |

`TOP_K = 15` is the approach to beat (see Acceptance).

## Design

**Flow, CRAG mode**

1. Provisions the Query names, and their Superseding provisions, are found as today. They are always kept, and the Grader is shown them whole.
2. Semantic search returns 25 candidates, leaving out any already kept.
3. The Grader returns a relevance score and up to 10 picks, best first. It picks among the candidates only.
4. The named Provisions and their Superseding provisions come first, then the picks with superseded ones behind, then any missing Superseding provisions.
5. The Verdict comes from the score, with today's thresholds (ADR 0004). Generation gets whole Provisions, as today.

Plain RAG has no Grader and keeps the embedding top 10.

**What the Grader reads.** Each candidate is shown as its best-matching piece (about 800 characters at most, unless one line is longer), not the whole Provision. That is what the trial measured, and it stops 25 candidates from swelling the prompt. `Corpus.search` drops the piece today, so it needs a way to return the Provision with its piece. That shape belongs in `core/models.py`, since `law`, `ask` and `core` all use it (ADR 0008).

**Labels.** Candidates are labelled `C01` to `C25`. In the trial they were plain numbers, and in two of 35 cases the model returned section numbers instead. Numbers above 25 were easy to spot, but a section number below 25 would have looked valid.

**Bad picks.** Unknown and repeated labels are dropped. If fewer than 10 remain, the rest are filled in embedding order, so no usable picks means today's top 10. A failed Grader call behaves as it does today.

**The report.** `SearchReport.provisions` is set to the embedding top 10 result before grading, so a failed Grader call still carries it, then replaced by the final set. `Decisions` and the request log do not change.

**Interface.** `grade()` returns the score and the picks instead of a float. This changes `GeminiLLM`, the `LLM` and evaluation `Grader` protocols, and the test fakes.

## Evaluation changes

- `--retrieval` alone still measures the embedding top 10, needs no Gemini, and says so. It also reports how many expected Provisions are among what the Grader reads: the named ones, their Superseding ones and the 25 candidates. The final list can hold more, because a repealed pick brings in its Superseding provision.
- `--grader` also reports Recall and MRR for the final set, and how often picks were dropped or filled in.
- The Follow-up evaluation compares the raw Query with its rewrite. Both sides use the embedding top 10, so that it keeps measuring the rewrite and not the picks.

## Acceptance

The trial (2026-12-30, 30 retrieval cases, 5 uncovered ones) found 100% of expected Provisions among all the Provisions sent (named, picked and Superseding), against 97% today. It is encouraging, not proof:

- It was one run, and Flash-Lite ignores the temperature setting.
- The prompt asked for text saying where to claim, which is what the weak cases lacked.
- The Grader was shown, and ranked, only the 25 semantic matches. That is why "What is IPC 302?" scored 0.5: IPC 302 was not among them. Named and Superseding provisions were added afterwards, in the old order, when the shares were counted. The Voyage figures were made the same way.
- Several scores that are 1.00 today came out at 0.80 to 0.85, nearer the 0.7 threshold.

Before merging:

1. **Write about 10 new remedies cases first,** before touching the prompt again.
2. **Run the Grader evaluation three times** through the real flow. Every run must do no worse than today on false Fallbacks (2 of 30) and false passes (0 of 5) for the original cases. Report how close scores come to 0.7.
3. **Compare answers across three arms:** today, `TOP_K = 15` and Grader picks. Use the same Corpus and models, and compare case by case, because overall accuracy swings between runs.
4. **Compare Grader time** before and after, from `stages_ms.grading` in the request log.
5. **Run it once on the backup model,** which serves some live Queries.

**Decision rule:** if Grader picks do not give better answers than `TOP_K = 15`, ship `TOP_K = 15` and drop this change.

The pending Corpus rebuild must not land between arms. The full comparison may take several days of free Gemini quota.

## Tests

- **At the `Answerer`:** picks reach generation in order; named and Superseding provisions survive; bad, repeated and missing picks fill from embedding order; a failed Grader call still reports what was found; plain RAG still sends 10.
- **At `run_retrieval_evaluation` and `run_followup_evaluation`:** the new figures, and the Follow-up comparison staying like for like.

## Docs

Amend ADR 0004 (the Grader also picks) and ADR 0002 (the Grader reads pieces). Update the retrieval and grading sections of `docs/guides/pipeline.md`, and `docs/guides/evaluation.md`.

## Left to the builder

The exact prompt wording, the names of new types, and how the evaluation switches between arms.

## Related, not part of this

`gemini-3.1-flash-lite`, the current `GEMINI_FALLBACK_MODEL`, shuts down on 7 May 2027 and needs replacing.

## Comments

- 2026-12-30: step 4 changed during the build, because on the real Corpus the current law fell from rank 2 or 3 to 12 in five of the six repealed-code cases. Only the order changes, not which Provisions are sent.
- 2026-12-31: closed. `TOP_K = 15` already sends every expected Provision in all 40 retrieval cases, so by the agreed early stop the picks do not ship. The code was never merged, and its branch `grader-picks` (last commit 9ec0a83) was deleted on 2027-01-01. Whether the picks' order would improve answers was not measured.
