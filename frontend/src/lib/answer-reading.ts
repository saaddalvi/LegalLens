// One reading of an answer: its paragraphs, the sources each rests on, and the numbers that tie
// the two together. The screen (answer-view.tsx) and the copied text (answer-text.ts) both
// present this, so they cannot disagree.

import type { AskResponse, Citation, FallbackSource } from "./ask-types";
import { repealedProvisions, splitMentions, type Repealed } from "./mentions";
import { provisionKey, type ProvisionKey } from "./provision-names";

export type PointSource =
  | { kind: "provision"; n: number; item: Citation }
  | { kind: "web"; n: number; item: FallbackSource };

export type Paragraph = { text: string; sources: PointSource[] };

// A source on one of the answer's lists. It has no number when no Point names it.
export type Listed<T> = { item: T; n: number | undefined };

export type AnswerReading = {
  paragraphs: Paragraph[];
  // Each list has its numbered sources first, in order, then the rest as they were.
  citations: Listed<Citation>[];
  web: Listed<FallbackSource>[];
};

export function paragraphsOf(text: string): string[] {
  return text.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
}

const citationKey = (c: ProvisionKey) => `provision|${provisionKey(c)}`;
const webKey = (url: string) => `web|${url}`;

function numberedFirst<T>(items: T[], numberOf: (item: T) => number | undefined): Listed<T>[] {
  const listed = items.map((item) => ({ item, n: numberOf(item) }));
  return [
    ...listed.filter((l) => l.n !== undefined).sort((a, b) => a.n! - b.n!),
    ...listed.filter((l) => l.n === undefined),
  ];
}

/**
 * Reads an answer. Its paragraphs are its Points. An answer without any (a refusal, or one saved
 * before Points were recorded) is split at its blank lines instead, and has no numbers.
 *
 * Numbers run from 1 in one series, by first appearance, a Point's Provisions before its web
 * sources. A source that a Point names but that is not on the answer's lists gets none.
 */
export function readAnswer(result: AskResponse): AnswerReading {
  const numbers = new Map<string, number>();
  const numberFor = (key: string) => {
    if (!numbers.has(key)) numbers.set(key, numbers.size + 1);
    return numbers.get(key)!;
  };
  const citations = new Map(result.citations.map((c) => [citationKey(c), c]));
  const web = new Map(result.fallback_sources.map((s) => [webKey(s.url), s]));

  const paragraphs = result.points?.length
    ? result.points.map((p): Paragraph => ({
        text: p.text.trim(),
        sources: [
          ...p.citations.flatMap((c): PointSource[] => {
            const item = citations.get(citationKey(c));
            return item ? [{ kind: "provision", n: numberFor(citationKey(c)), item }] : [];
          }),
          ...p.web.flatMap((url): PointSource[] => {
            const item = web.get(webKey(url));
            return item ? [{ kind: "web", n: numberFor(webKey(url)), item }] : [];
          }),
        ],
      }))
    : paragraphsOf(result.answer).map((text) => ({ text, sources: [] }));

  return {
    paragraphs,
    citations: numberedFirst(result.citations, (c) => numbers.get(citationKey(c))),
    web: numberedFirst(result.fallback_sources, (s) => numbers.get(webKey(s.url))),
  };
}

export type TextSegment =
  | { text: string }
  // `first`: no earlier segment of the answer names this Provision.
  | { text: string; act: string; number: string; first: boolean; repealed?: Repealed };

/**
 * Splits each paragraph into plain text and mentions of Provisions: the cited ones, and the
 * repealed ones the Citations know of.
 */
export function readMentions(paragraphs: string[], citations: Citation[]): TextSegment[][] {
  const repealed = repealedProvisions(citations);
  const named = [...citations, ...repealed.values()];
  const seen = new Set<string>();
  return paragraphs.map((text) =>
    splitMentions(text, named).map((segment) => {
      if (!("act" in segment)) return segment;
      const key = provisionKey(segment);
      const first = !seen.has(key);
      seen.add(key);
      return { ...segment, first, repealed: repealed.get(key) };
    }),
  );
}
