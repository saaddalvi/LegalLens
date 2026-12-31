import { describe, expect, it } from "vitest";
import { answerAsText } from "./answer-text";
import { WORDS } from "./answer-words";
import type { AskResponse, Citation } from "./ask-types";
import { TRUST_EXPLANATION } from "./trust-labels";

const citation: Citation = {
  act: "Constitution of India",
  chapter: "Part III",
  number: "14",
  status: "in_force",
  text: "The State shall not deny to any person equality before the law.",
  superseded_by: null,
  supersedes: null,
};

const answer: AskResponse = {
  response_type: "answer",
  refusal_reason: null,
  suggested_reformulation: null,
  answer: "Equality before the law is guaranteed.",
  answer_language: "en",
  trust_label: "corpus",
  citations: [citation],
  fallback_sources: [],
};

const DISCLAIMER = WORDS.en.disclaimer;
const context = { query: "What is Article 14?", origin: "https://legallens.test" };
const asText = (result: Parameters<typeof answerAsText>[0]) => answerAsText(result, context);

describe("answerAsText", () => {
  it("gives the question, Trust label, answer, each Citation in full and the disclaimer", () => {
    expect(asText(answer)).toBe(
      [
        "Question: What is Article 14?",
        "From statute text",
        "Equality before the law is guaranteed.",
        "Citations:\n- Constitution of India, Article 14\n" +
          "  The State shall not deny to any person equality before the law.\n" +
          "  https://legallens.test/law/Constitution%20of%20India/14",
        DISCLAIMER,
      ].join("\n\n"),
    );
  });

  it("puts what LegalLens says around a Hindi answer in Hindi, and leaves the law as it is", () => {
    const text = asText({
      ...answer,
      answer: "समानता की गारंटी है।",
      answer_language: "hi",
      trust_label: "corpus_and_fallback",
      citations: [
        { ...citation, act: "Indian Penal Code", number: "302", status: "repealed", superseded_by: "Bharatiya Nyaya Sanhita 103" },
        { ...citation, act: "Model Tenancy Act", number: "11", status: "model" },
      ],
      fallback_sources: [{ title: "Rent", url: "https://example.com", snippet: "" }],
    });
    expect(text).toMatch(/^प्रश्न: /);
    expect(text).toContain(`कानून के पाठ और वेब स्रोतों से\n${WORDS.hi.trustNote.corpus_and_fallback}`);
    expect(text).toContain("उद्धरण:\n- Indian Penal Code, Section 302 (1 जुलाई 2024 को निरस्त; अब Bharatiya Nyaya Sanhita, Section 103)");
    expect(text).toContain("  The State shall not deny");
    expect(text).toContain("- Model Tenancy Act, Section 11 (मॉडल अधिनियम, अपने आप में लागू नहीं)");
    expect(text).toContain("वेब स्रोत:\n- Rent (https://example.com)");
    expect(text.endsWith(WORDS.hi.disclaimer)).toBe(true);
  });

  it("explains a Trust label that needs it, as the screen does", () => {
    const text = asText({ ...answer, trust_label: "fallback" });
    expect(text).toContain(`From web sources (less reliable)\n${TRUST_EXPLANATION.fallback}`);
  });

  it("flags a repealed Provision with what replaced it", () => {
    const text = asText({
      ...answer,
      citations: [
        {
          ...citation,
          act: "Indian Penal Code",
          number: "302",
          status: "repealed",
          superseded_by: "Bharatiya Nyaya Sanhita 103; Bharatiya Nyaya Sanhita 104",
        },
      ],
    });
    expect(text).toContain(
      "- Indian Penal Code, Section 302 (repealed on 1 July 2024; now Bharatiya Nyaya Sanhita, Section 103 and Bharatiya Nyaya Sanhita, Section 104)",
    );
  });

  it("flags a repealed Provision with nothing to replace it", () => {
    const text = asText({ ...answer, citations: [{ ...citation, status: "repealed" }] });
    expect(text).toContain("- Constitution of India, Article 14 (repealed)");
  });

  it("flags a model Act Provision as not law in force by itself", () => {
    const text = asText({
      ...answer,
      citations: [{ ...citation, act: "Model Tenancy Act", number: "11", status: "model" }],
    });
    expect(text).toContain("- Model Tenancy Act, Section 11 (model Act, not in force by itself)");
  });

  it("copies the note with the Citation", () => {
    const note = "Sub-section (2) is not in force.";
    const text = asText({ ...answer, citations: [{ ...citation, note }] });
    expect(text).toContain(`- Constitution of India, Article 14 (Note: ${note})\n`);
  });

  it("copies the note after another warning, under the Hindi label in a Hindi answer", () => {
    const note = "Sub-section (2) is not in force.";
    const text = asText({
      ...answer,
      answer_language: "hi",
      citations: [{ ...citation, act: "Model Tenancy Act", number: "11", status: "model", note }],
    });
    expect(text).toContain(
      `- Model Tenancy Act, Section 11 (मॉडल अधिनियम, अपने आप में लागू नहीं) (टिप्पणी: ${note})\n`,
    );
  });

  it("lists web sources with their addresses", () => {
    const text = asText({
      ...answer,
      trust_label: "corpus_and_fallback",
      fallback_sources: [{ title: "RTI fees", url: "https://rti.gov.in/fees", snippet: "..." }],
    });
    expect(text).toContain("Web sources:\n- RTI fees (https://rti.gov.in/fees)");
  });

  it("leaves out sections that are empty", () => {
    const text = asText({ ...answer, citations: [] });
    expect(text).toBe(
      `Question: What is Article 14?\n\nFrom statute text\n\nEquality before the law is guaranteed.\n\n${DISCLAIMER}`,
    );
  });

  it("dates the repeal of an old code that has nothing to replace it", () => {
    const text = asText({
      ...answer,
      citations: [{ ...citation, act: "Indian Evidence Act", number: "2", status: "repealed" }],
    });
    expect(text).toContain("- Indian Evidence Act, Section 2 (repealed on 1 July 2024)\n");
  });

  it("ends each Point with the numbers of its sources, and puts them on the lists", () => {
    const bns: Citation = { ...citation, act: "Bharatiya Nyaya Sanhita", number: "318" };
    const text = asText({
      ...answer,
      trust_label: "corpus_and_fallback",
      answer: "It is a crime.\n\nA guide says so too.\n\nAsk the landlord.",
      points: [
        { text: "It is a crime.", citations: [bns], web: [] },
        { text: "A guide says so too.", citations: [bns], web: ["https://u.test"] },
        { text: "Ask the landlord.", citations: [], web: [] },
      ],
      // Each list starts with a source no Point names, which goes last.
      citations: [citation, bns],
      fallback_sources: [
        { title: "Unused", url: "https://unused.test", snippet: "..." },
        { title: "Used", url: "https://u.test", snippet: "..." },
      ],
    });
    // Sources are numbered as they first appear, a Point's Provisions before its web sources.
    expect(text).toContain("\n\nIt is a crime. [1]\n\nA guide says so too. [1] [2]\n\nAsk the landlord.\n\n");
    expect(text).toContain("Citations:\n[1] Bharatiya Nyaya Sanhita, Section 318\n");
    expect(text.indexOf("[1] Bharatiya")).toBeLessThan(text.indexOf("- Constitution of India"));
    expect(text).toContain("Web sources:\n[2] Used (https://u.test)\n- Unused (https://unused.test)");
  });

  it("gives no number to a source that is not on the lists", () => {
    const text = asText({
      ...answer,
      points: [{ text: "Damages are owed.", citations: [{ act: "Indian Contract Act", number: "74" }], web: [] }],
    });
    expect(text).toContain("\n\nDamages are owed.\n\n");
  });

  it("gives the answer as it is when it has an empty list of Points", () => {
    expect(asText({ ...answer, points: [] })).toBe(asText(answer));
  });
});
