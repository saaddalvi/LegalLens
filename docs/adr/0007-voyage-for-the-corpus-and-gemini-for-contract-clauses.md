# Voyage embeds the Corpus and Gemini embeds Contract Clauses, both over HTTP

> **Partly superseded by [ADR 0009](0009-contracts-removed-ask-only.md).** Voyage still embeds the Corpus, for the reasons below. Contracts were removed, and Gemini embeddings and `reembed_contracts` with them.

The Corpus is embedded with Voyage (`voyage-4-large`) and Contract Clauses with Gemini (`gemini-embedding-2`), each asked for 1024 dimensions. No embedding model runs inside the backend any more. This replaces the local Qwen3-Embedding-0.6B of ADR 0003 and the "one model for both" sentence of ADR 0005.

**Why.** The local model made the backend too big for the hosts it should run on. Its 1.1 GB of weights plus torch were killed at startup under Render's 512 MB limit (deploy ticket 07). With both embedders calling an API, the backend with a Corpus open and no model measured about 220 MB resident on a development laptop (macOS). The new image (1.14 GB on disk) started under `docker run --memory 512m` with swap off, reported `/ready` with all 3,693 Provisions, answered a real Corpus search, and peaked at 422 MiB with a second Python process doing that search beside the server. A Contract upload (reading a 30-page PDF) was not run in it.

**Evidence.** The app's own retrieval evaluation, 30 cases, 3,693 Provisions, same 800-character pieces, 2026-12-01 to 2026-12-02:

| | Recall@5 | Recall@10 | Hit@10 | MRR | Hindi Recall@10 |
|---|---|---|---|---|---|
| Qwen3-Embedding-0.6B (before) | 79% | 84% | 93% | 0.75 | 67% |
| `voyage-4-large` (adopted) | 90% | 95% | 100% | 0.83 | 100% |
| `voyage-4` | 90% | 93% | 100% | 0.78 | 100% |

The sets are small (5 Hindi cases, 4 "What can I do?" cases) and each model was run once. Retrieval with Gemini was never measured, for the Corpus or for Clauses; only that its vectors have the right size, are unit length and put a Query nearest the right sample Clause, in English and Hindi.

**Why two providers.** Clause vectors are only ever compared with Clause vectors, and Corpus vectors with Corpus vectors, so the two stores can use different models. Gemini already receives a Contract's text for the brief and answers, so embedding Clauses with it adds no new party. Gemini for the Corpus was rejected: its free tier takes about 100 texts a minute and possibly a daily cap, and the Corpus is 6,602 pieces.

**Consequences.**

- **Contract text still reaches Voyage.** The brief searches the Corpus with up to 40 Clause excerpts of 600 characters, and a Contract Query searches it with the standalone Query. Those are embedded by the Corpus's model, so Voyage receives them. Voyage's terms let it use content for training unless the organisation opts out, and opting out needs a payment method and an administrator. It has not been done; the account has none. A public deployment should tell users not to upload real contracts.
- **Free-tier limits are tight.** Voyage without a payment method allows 3 requests and 10,000 tokens a minute, for the whole app. Gemini's free tier allows 100 texts a minute and its terms allow product-improvement use and human review. Both embedders wait out a 429 as long as they are told to, so a long Contract upload takes minutes. The brief's 40 searches are embedded in one call, which the free-tier batch size splits into two Voyage requests; in the container test that search took 68 seconds waiting out the limit.
- **Every Query needs the network** to reach Voyage. `WARM_START` now makes one request at startup, which shows a bad key at once.
- **A model change means re-embedding what it embedded:** `build_corpus` for the Corpus (about 80 minutes on the free tier), `reembed_contracts` for stored Contracts. Both models give 1024-dimension vectors, so a stale store raises no error; it just ranks wrongly.
- Local embeddings, the 1.1 GB download, torch and `sentence-transformers` are gone from the image and the dependencies. `backend/data/chroma.qwen-backup` holds the Corpus as the Qwen3 build left it, and `scripts/compare_embeddings.py` still needs `sentence-transformers` installed by hand.

**Not measured.** `voyage-4-lite`, `voyage-4-nano` (open weights, about 700 MB, needs `trust_remote_code`), whole-Provision input to Voyage, Contract-Clause retrieval with Gemini, and a real Contract upload under the 512 MB limit.
