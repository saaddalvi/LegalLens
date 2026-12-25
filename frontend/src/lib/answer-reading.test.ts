import { describe, expect, it } from "vitest";
import { readAnswer, readMentions, type AnswerReading } from "./answer-reading";
import type { AskResponse, Citation, FallbackSource } from "./ask-types";
import type { ProvisionKey } from "./provision-names";

const bns318: Citation = {
  act: "Bharatiya Nyaya Sanhita",
  chapter: "Chapter XVII",
  number: "318",
  status: "in_force",
  text: "Whoever cheats shall be punished.",
  superseded_by: null,
  supersedes: null,
};
const art14: Citation = { ...bns318, act: "Constitution of India", chapter: "Part III", number: "14" };
const used: FallbackSource = { title: "Used", url: "https://used.test", snippet: "" };
const unused: FallbackSource = { title: "Unused", url: "https://unused.test", snippet: "" };
const alsoUnused: FallbackSource = { title: "Also unused", url: "https://also-unused.test", snippet: "" };

const answer = (over: Partial<AskResponse>): AskResponse => ({
  response_type: "answer",
  refusal_reason: null,
  suggested_reformulation: null,
  answer: "",
  answer_language: "en",
  trust_label: "corpus",
  citations: [],
  fallback_sources: [],
  ...over,
});
const point = (text: string, citations: ProvisionKey[] = [], web: string[] = []) => ({ text, citations, web });
const numbersOf = (r: AnswerReading) => r.paragraphs.map((p) => p.sources.map((s) => s.n));

describe("readAnswer", () => {
  it("numbers sources from 1 by first appearance, and lists the numbered ones first", () => {
    const result = answer({
      points: [point("One.", [bns318]), point("Two.", [bns318, art14], [used.url]), point("Three.")],
      citations: [art14, bns318],
      fallback_sources: [unused, alsoUnused, used],
    });
    const r = readAnswer(result);
    expect(numbersOf(r)).toEqual([[1], [1, 2, 3], []]);
    expect(r.citations).toEqual([{ item: bns318, n: 1 }, { item: art14, n: 2 }]);
    expect(r.web).toEqual([
      { item: used, n: 3 },
      { item: unused, n: undefined },
      { item: alsoUnused, n: undefined },
    ]);
    // The answer itself is left as it was.
    expect(result.citations).toEqual([art14, bns318]);
    expect(result.fallback_sources).toEqual([unused, alsoUnused, used]);
  });

  it("takes each Point as one paragraph, though its text holds a blank line", () => {
    const r = readAnswer(answer({
      answer: "One.\n\nStill one.\n\nTwo.",
      citations: [bns318],
      points: [point("One.\n\nStill one."), point("Two.", [bns318])],
    }));
    expect(r.paragraphs.map((p) => p.text)).toEqual(["One.\n\nStill one.", "Two."]);
    expect(numbersOf(r)).toEqual([[], [1]]);
  });

  it.each([["no points", undefined], ["an empty list of them", []]])("shows the whole answer with %s", (_, points) => {
    const r = readAnswer(answer({ answer: "One.\n\nTwo.", points, citations: [art14] }));
    expect(r.paragraphs).toEqual([{ text: "One.", sources: [] }, { text: "Two.", sources: [] }]);
    expect(r.citations).toEqual([{ item: art14, n: undefined }]);
  });

  it("gives no number to a source that is not on the lists", () => {
    const r = readAnswer(answer({
      points: [point("One.", [{ act: "Indian Contract Act", number: "74" }], ["https://gone.test"]), point("Two.", [bns318])],
      citations: [bns318],
    }));
    expect(numbersOf(r)).toEqual([[], [1]]);
  });

  it("finds a Provision whatever the case of its number's letters", () => {
    const upper = { ...bns318, number: "318A" };
    const r = readAnswer(answer({ points: [point("One.", [{ ...upper, number: "318a" }])], citations: [upper] }));
    expect(r.paragraphs[0].sources).toEqual([{ kind: "provision", n: 1, item: upper }]);
  });
});

describe("readMentions", () => {
  it("marks where a repealed Provision is first named, across paragraphs", () => {
    const bns103 = { ...bns318, number: "103", supersedes: "Indian Penal Code 302" };
    const found = readMentions(["IPC 302 is gone.", "See BNS 103, not IPC 302."], [bns103])
      .flat()
      .filter((s) => "act" in s);
    expect(found.map((s) => [s.number, s.first, !!s.repealed])).toEqual([
      ["302", true, true],
      ["103", true, false],
      ["302", false, true],
    ]);
  });
});
