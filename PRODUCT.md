    # Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Laypeople in India, writing in English or Hindi, facing a concrete situation and with a question about their rights under Indian law. They are not lawyers and need plain explanations they can verify.

## Product Purpose

LegalLens answers questions about Indian law, grounded in statute text, with verifiable Citations. Users can ask Follow-ups in a saved Law conversation. Success: a user understands their situation and can check every claim against the actual Provision.

## Positioning

Every answer is checked against the statute Corpus before it reaches the browser. A Hallucinated citation is regenerated once, then the answer is blocked. Each answer carries a Trust label saying whether support came from the Corpus, the web Fallback, both, or nothing. It explains what the law provides and never says whether to sue or sign.

## Operating Context

Corrective RAG pipeline: scope check, retrieval (Chroma + Voyage embeddings), Grader Verdict, Tavily Fallback, generation, Citation check. Stages are shown to the user while they wait. Answers stream over SSE. Frontend is Next.js on Vercel with Clerk auth; backend is FastAPI on Railway. Users have a per-minute and a daily limit on Queries. Domain vocabulary lives in `GLOSSARY.md` and decisions in `docs/adr/`.

## Capabilities and Constraints

- Corpus covers Acts such as the Bharatiya Nyaya Sanhita and the Constitution; each Provision has a Status (in force, repealed, model).
- It does not read users' own documents, such as contracts (ADR 0009).
- Use glossary terms in UI copy: Provision (not clause/rule), Citation (to a Provision), Query, Trust label.
- LegalLens is for information only and is not legal advice. It refuses personal-advice Queries (whether to sue or sign) as Out-of-scope queries. A Query asking what one can do is answered with the law and the remedies, never which to choose.
- Devanagari must render and read well in Queries and answers.

## Evidence on Hand

Real Corpus text, ADRs and the evaluation results in `backend/evaluation/report.md`. No testimonials, usage numbers, or customer proof exist; the demo is live at <https://legal-lens-lake.vercel.app> (since 25 December 2026). Future work must not fabricate any of these.

## Product Principles

1. Verifiability over fluency: every claim points to a source the user can open, and a Citation carries the Provision's verbatim text.
2. Say what the law provides, never what to choose: explain it and the remedies; never advise a decision.
3. Show the work: Stages, Trust labels and refusals are visible, not hidden.
4. Plain language for laypeople, in their language, without dropping legal precision.

## Accessibility & Inclusion

Hindi (Devanagari) support is required alongside English. Every answer carries the not-legal-advice disclaimer.
