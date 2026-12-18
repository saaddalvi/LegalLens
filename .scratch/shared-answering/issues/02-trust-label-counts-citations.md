# 02: Count the Corpus in a Trust label only when it is cited

**What to build:** an answer is labelled as resting on statute text only when it has at least one Citation, in Law and Contract conversations alike. Clauses already follow this rule. Web sources still count whenever they were given to the model. See `../spec.md`.

**Blocked by:** 01

**Status:** done

What changes for an answer with no Citation:

| Given to the model | Label today | New label |
|---|---|---|
| Provisions | `corpus` | `none` |
| Provisions and web sources | `corpus_and_fallback` | `fallback` |
| Provisions, with a Clause quoted | `contract_and_corpus` | `contract` |
| Provisions and web sources, with a Clause quoted | `contract_corpus_and_fallback` | `contract_and_fallback` |

The answer cache never keeps an answer labelled `none`, so a Law answer that cites nothing and has no web sources is no longer cached. That is accepted: such an answer is worth trying again.

- [x] Each row of the table has a test, at the answerer's existing test seam.
- [x] An answer with a Citation keeps the label it has today.
- [x] Plain-RAG mode follows the same rule.
- [x] The explanation for `none` on screen is true both for a "cannot answer" message and for an answer that cites nothing. Suggested: "No Provision, Clause or web source backs this reply. Do not rely on it for what the law says."
- [x] The comment on the Trust label type in core agrees with the glossary.
- [x] `pipeline.md` (section 4.2 says the label shows what the model was given), `CONTRACTS.md` (section 5.9) and `API_ROUTES.md` state the new rule.
- [x] The backend and frontend suites pass.
