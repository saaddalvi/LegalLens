import { describe, expect, it } from "vitest";
import { needsSignIn } from "./protected-routes";

describe("needsSignIn", () => {
  it.each(["/ask", "/ask/", "/ask/42"])("protects %s", (path) => expect(needsSignIn(path)).toBe(true));

  it.each(["/", "/law", "/law/Indian%20Penal%20Code", "/law/Constitution%20of%20India/21", "/asking", "/contracts/42", "/sign-in", "/sign-in/factor-one", "/sign-up"])(
    "leaves %s public",
    (path) => expect(needsSignIn(path)).toBe(false),
  );
});
