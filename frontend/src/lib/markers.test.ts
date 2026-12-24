import { describe, expect, it } from "vitest";
import type { Point } from "./ask-types";
import { citationKey, markerNumbers, numberedFirst, webKey } from "./markers";

const bns = { act: "Bharatiya Nyaya Sanhita", number: "318" };
const art14 = { act: "Constitution of India", number: "14" };
const points: Point[] = [
  { text: "One.", citations: [bns], web: [] },
  { text: "Two.", citations: [bns, art14], web: [] },
  { text: "Three.", citations: [], web: ["https://u.test"] },
];

describe("markerNumbers", () => {
  it("counts from 1 by first appearance, in one series, and keeps a source's number", () => {
    expect([...markerNumbers(points)]).toEqual([
      ["provision|Bharatiya Nyaya Sanhita|318", 1],
      ["provision|Constitution of India|14", 2],
      ["web|https://u.test", 3],
    ]);
  });

  it("numbers nothing without points", () => {
    expect(markerNumbers(undefined).size).toBe(0);
  });
});

describe("numberedFirst", () => {
  it("orders sources by number and puts those with none last, in their given order", () => {
    const urls = ["https://b.test", "https://u.test", "https://a.test", "https://first.test"];
    const numbers = new Map([
      [webKey("https://u.test"), 3],
      [webKey("https://first.test"), 1],
    ]);
    expect(numberedFirst(urls, webKey, numbers)).toEqual([
      "https://first.test",
      "https://u.test",
      "https://b.test",
      "https://a.test",
    ]);
    expect(urls[0]).toBe("https://b.test");
  });

  it("finds a Provision whatever the case of its number's letters", () => {
    const numbers = markerNumbers([
      { text: "One.", citations: [{ ...bns, number: "498a" }], web: [] },
    ]);
    expect(numbers.get(citationKey({ ...bns, number: "498A" }))).toBe(1);
  });
});
