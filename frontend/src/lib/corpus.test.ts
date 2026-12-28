import { describe, expect, it } from "vitest";
import { askHref, MAX_QUERY, queryAwaitingSignIn, queryOf } from "./corpus";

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

describe("queryAwaitingSignIn", () => {
  const signIn = (returnTo: string) => queryAwaitingSignIn(new URLSearchParams({ redirect_url: returnTo }));

  it("finds the Query a visitor asked before being sent to sign in, plain or packed", () => {
    const hindi = "हत्या की सज़ा क्या है?";
    const long = "क".repeat(MAX_QUERY);
    expect(signIn(`https://legallens.example${askHref(hindi)}`)).toBe(hindi);
    expect(signIn(askHref("What is bail?"))).toBe("What is bail?");
    expect(askHref(long)).toContain("packed=");
    expect(signIn(`http://localhost:3000${askHref(long)}`)).toBe(long);
  });

  it("finds none when they were not on their way to an answer", () => {
    expect(queryAwaitingSignIn(new URLSearchParams())).toBeUndefined();
    for (const href of ["", "http://", "/ask", "/ask/42?q=no", "/law?q=no", "/?q=no", "javascript:alert(1)"])
      expect(signIn(href)).toBeUndefined();
  });
});
