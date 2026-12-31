# LegalLens

An assistant that answers laypeople's questions about Indian law in English or Hindi, grounded in statute text and backed by verifiable citations.

## Language

### Law

**Act**:
A statute or code in the Corpus, such as the Bharatiya Nyaya Sanhita or the Constitution.
_Avoid_: Law, code (as a generic noun), statute

**Provision**:
A single numbered unit of an Act: a Section, or an Article in the Constitution.
_Avoid_: Clause, rule, entry

**Status**:
Whether a Provision is in force, repealed, or from a model Act (`model`): a template such as the Model Tenancy Act that States may adopt, not law in force by itself.
_Avoid_: State, validity

**Note**:
LegalLens's own words on a Provision, saying that part of it is not in force or has no effect yet, that a later Act, rule or order changes its effect, or that a court has struck part of it down or settled how it is read. Never part of its text.

**Superseding provision**:
The in-force Provision that replaced a repealed one, for example BNS 103 for IPC 302.
_Avoid_: Equivalent, new version

### Retrieval

**Corpus**:
The full set of Provisions LegalLens can answer from.
_Avoid_: Knowledge base, dataset, index

**Chunk**:
One Provision as stored for retrieval, with its Act, chapter, number and Status.
_Avoid_: Passage, document, snippet

**Query**:
The question a user asks, in English or Hindi.
_Avoid_: Prompt, request

### Corrective loop

**Verdict**:
The Grader's judgement of retrieved Chunks against a Query: correct, ambiguous or incorrect.
_Avoid_: Score, grade

**Fallback**:
The web search used when a Verdict says the Corpus did not answer the Query.
_Avoid_: Backup, external search

**Stage**:
One step of answering a Query, shown to the user while they wait, such as the scope check, retrieval, grading, the Fallback, generation or the Citation check.
_Avoid_: Step, phase, status (Status is a Provision's in-force state)

**Decisions**:
What the corrective loop decided while answering one Query: the Grader's score and Verdict, how many Fallback sources came back, whether a Hallucinated citation or a source that was not shown to the model forced a regeneration, and whether the answer was blocked.
_Avoid_: Trace, debug info

**Trust label**:
The label on an answer saying whether its support came from the Corpus, the Fallback or both, or `none` when no source supports it, as for a "cannot answer" message or a refusal of an Out-of-scope query. The Corpus counts only when the answer has a Citation; the Fallback counts whenever its sources were given to the model.
_Avoid_: Confidence, source tag

### Answer

**Point**:
One paragraph of an answer, with the sources it rests on: Provisions and web sources. It may have several sources or none.
_Avoid_: Paragraph (as the term), claim, bullet

**Marker**:
The number at the end of a Point that leads to one of its sources. It means the model says the Point rests on that source, not that the source proves the Point.
_Avoid_: Footnote, reference number

**Citation**:
A reference in an answer to a specific Provision, with its verbatim English text.
_Avoid_: Reference, source, footnote

**Hallucinated citation**:
A Citation that names a Provision not present in the Corpus.
_Avoid_: Bad cite, fake source

**Out-of-scope query**:
A Query that is not about Indian law or that asks for personal advice, such as whether to sue or sign. Asking what one can do is not personal advice: it is answered with the law and the remedies, without choosing among them.
_Avoid_: Invalid query, off-topic

### Conversations

**Law conversation**:
One saved thread of Queries and answers about Indian law, begun by its first Query and titled with it. Each Query is answered with only the conversation's own earlier turns as context.
_Avoid_: Chat, thread, session, Ask conversation

**Follow-up**:
A Query that relies on earlier turns of its Law conversation for its meaning, such as "what about the punishment for that?"
_Avoid_: Reply, continuation
