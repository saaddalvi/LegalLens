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
The Grader's judgement of retrieved Chunks or Clauses against a Query: correct, ambiguous or incorrect.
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
The label on an answer saying whether its support came from the Corpus, the Fallback, the user's Contract or a combination, or `none` when no source supports it, as for a "cannot answer" message or a refusal of an Out-of-scope query. The Corpus counts only when the answer has a Citation, and the Contract only when it has a Clause reference; the Fallback counts whenever its sources were given to the model.
_Avoid_: Confidence, source tag

### Answer

**Point**:
One paragraph of an answer, with the sources it rests on: Provisions, Clauses of the user's Contract and web sources. It may have several sources or none.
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
A Query that is not about Indian law or that asks for personal advice, such as whether to sue or sign. Asking what one can do is not personal advice: it is answered with the law and the remedies, without choosing among them. In a Contract conversation, also a Query about neither the Contract nor the law that governs it.
_Avoid_: Invalid query, off-topic

### Contracts

**Contract**:
An agreement between two or more parties that a user uploads to have explained, such as a rent agreement, a job offer or an NDA. Only English Contracts are accepted.
_Avoid_: Document, file, agreement (as the term)

**Clause**:
A single numbered unit of a Contract. A Contract without numbered Clauses has its paragraphs numbered in order.
_Avoid_: Section, Provision, term

**Clause reference**:
A reference in an answer to a specific Clause of the user's Contract, with its verbatim text.
_Avoid_: Citation (a Citation is always to a Provision), quote

**Hallucinated clause reference**:
A Clause reference whose number or text is not in the Contract.
_Avoid_: Bad quote, wrong clause

**Contract brief**:
The structured explanation of a Contract given when it is uploaded: the parties, what the Contract is for, its key terms, what each party must do, and its Flagged clauses.
_Avoid_: Summary, overview, analysis

**Flagged clause**:
A Clause that differs from what Indian law provides, shown with its Clause reference and at least one Citation. LegalLens says how the Clause differs, never whether to sign.
_Avoid_: Red flag, risky clause, unfair clause

### Conversations

**Conversation**:
One saved thread of Queries and answers, begun by its first Query and titled with it. Each is answered with only its own earlier turns as context. It is either a Law conversation or a Contract conversation.
_Avoid_: Chat, thread, session

**Law conversation**:
A Conversation about Indian law in general, with no Contract.
_Avoid_: Ask conversation, general chat

**Contract conversation**:
A Conversation about one Contract. A Contract has zero or more. The Contract brief belongs to the Contract, not to any Contract conversation.

**Follow-up**:
A Query that relies on earlier turns of its Conversation for its meaning, such as "what about the notice period for that?"
_Avoid_: Reply, continuation
