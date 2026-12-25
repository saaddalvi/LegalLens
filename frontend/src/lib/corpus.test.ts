import { describe, expect, it } from "vitest";
import { askHref, MAX_QUERY, queryOf } from "./corpus";

const read = (href: string) => queryOf(new URLSearchParams(href.split("?")[1]));

describe("askHref", () => {
  it("keeps an ordinary Query readable in the address, in English and Hindi", () => {
    expect(askHref("Can I record a call?")).toBe("/ask?q=Can+I+record+a+call%3F");
    expect(askHref("हत्या की सज़ा क्या है?")).toMatch(/^\/ask\?q=/);
  });

  // Vercel takes an address of up to 14 KB, and Node 16 KB for it and every header together. A
  // request from the Ask page repeats the address in its headers.
  it.each([
    ["Hindi", "क"],
    ["English", "a"],
    ["punctuation", "?"],
    ["emoji", "🙂"],
  ])("keeps the longest Query in %s short enough for a server to take", (_, c) => {
    const q = c.repeat(MAX_QUERY / c.length);
    expect(askHref(q).length).toBeLessThan(5500);
    expect(read(askHref(q))).toBe(q);
  });
});

describe("queryOf", () => {
  it("trims the Query, and finds none in an empty or a damaged address", () => {
    expect(read("/ask?q=+What+is+bail%3F+")).toBe("What is bail?");
    for (const href of ["/ask?", "/ask?q=", "/ask?q=+", "/ask?packed=", "/ask?packed=%25%25", "/ask?packed=A"])
      expect(read(href)).toBeUndefined();
  });
});
