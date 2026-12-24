# Remove the Contract features

**Status:** approved 2026-12-24

## Problem Statement

LegalLens does two things: it answers Queries about Indian law, and it explains uploaded Contracts. The user wants it to do only the first. Contracts are over a quarter of the code (about 10,000 of 35,000 lines, tests included), found 1 of 4 expected Flagged clauses in the latest evaluation (1 or 2 of 4 in every run), and are the only feature that sends a user's private document to Gemini and Voyage.

## Solution

Delete the Contract features completely: upload, Contract brief, Flagged clauses, Contract conversations, their evaluation and their data.

## Goals

- A visitor sees an app that only answers questions about Indian law. `/contracts` addresses are "not found".
- Ask behaves as before: Law conversations (also those already saved), Hindi, Citations, Points and Markers, the Fallback, and browsing Acts.
- The Indian Contract Act stays in the Corpus, and "Should I sign this?" is still refused as personal advice.
- No code, setting, table or document is left that only served Contracts, apart from history (below).

**Must not happen:** losing a user or a Law conversation; deleting stored Contracts from the real database without the user's go-ahead.

## Approaches considered

1. **Delete everything (chosen).** Least to maintain. Recoverable from the git tag `with-contracts`, except the stored data.
2. **Hide it** (remove links and routes, keep the code). Quick to bring back, but every later change still has to keep the hidden code working.
3. **Move it to a separate app.** Keeps the feature, but it needs its own hosting and duplicates the answering code.

## Decisions

- Four Trust labels remain (`corpus`, `fallback`, `corpus_and_fallback`, `none`), so the landing page shows them all, without a disclosure.
- The daily caps and the `usage` table go: only Contract routes counted against them. Ask keeps its own limits (`RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY`).
- Migrations 0002 to 0005 stay, since databases were built with them; migration 0007 drops the tables. So the `pgvector` dependency stays, as 0002 imports it.
- Shared code loses only what Contracts alone used. Modules are not merged or restructured.
- ADRs and closed tickets stay as history. ADR 0009 records this decision, and ADR 0005 is marked superseded.
- The evaluation figures for Ask are not rerun: no prompt, retrieval or checking behaviour of Ask changes.
