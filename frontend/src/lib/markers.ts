// The numbers that tie each Point of an answer to its sources: one series, from 1, across
// Clauses, Provisions and web sources.

import type { Point } from "./ask-types";
import { provisionKey, type ProvisionKey } from "./mentions";

export const clauseKey = (number: string) => `clause|${number}`;
export const citationKey = (c: ProvisionKey) => `provision|${provisionKey(c)}`;
export const webKey = (url: string) => `web|${url}`;

// The sources a Point names, in the order their numbers are given out and shown.
export function pointKeys(p: Point): string[] {
  return [...p.clauses.map(clauseKey), ...p.citations.map(citationKey), ...p.web.map(webKey)];
}

// Each source's number, by key: given at its first appearance, and kept after that.
export function markerNumbers(points: Point[] = []): Map<string, number> {
  const numbers = new Map<string, number>();
  for (const key of points.flatMap(pointKeys)) {
    if (!numbers.has(key)) numbers.set(key, numbers.size + 1);
  }
  return numbers;
}

// A list of sources in the order of their numbers, then those with none, as they were.
export function numberedFirst<T>(items: T[], keyOf: (t: T) => string, numbers: Map<string, number>): T[] {
  const numberOf = (item: T) => numbers.get(keyOf(item));
  return [
    ...items.filter((i) => numberOf(i) !== undefined).sort((a, b) => numberOf(a)! - numberOf(b)!),
    ...items.filter((i) => numberOf(i) === undefined),
  ];
}
