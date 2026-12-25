import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Answer, Refusal } from "./answer-view";
import { visit } from "./chat/fake-address";
import AskView from "./ask/ask-view";
import { fakeBackend } from "./ask/fake-backend";
import type { AskResponse } from "@/lib/ask-types";
import { splitMentions } from "@/lib/mentions";

vi.mock("next/navigation", async () => {
  const { usePathname, useSearchParams } = await import("./chat/fake-address");
  return { usePathname, useSearchParams, useRouter: () => ({ push: vi.fn() }) };
});
// The real one, counted: every drawing of a settled answer looks for its mentions.
vi.mock("@/lib/mentions", async (original) => {
  const real = await original<typeof import("@/lib/mentions")>();
  return { ...real, splitMentions: vi.fn(real.splitMentions) };
});

const result: AskResponse = {
  response_type: "answer",
  refusal_reason: null,
  suggested_reformulation: null,
  answer: "Bail is release before trial.",
  answer_language: "en",
  trust_label: "corpus",
  citations: [],
  fallback_sources: [],
};

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("an answer already read", () => {
  it("is not drawn again as the next Query is typed", async () => {
    const turns = [["What is bail?", "Release before trial."], ["And surety?", "Someone who vouches."]];
    fakeBackend([{ id: "bail", turns }]);
    visit("/ask/bail");
    render(<AskView />);
    await screen.findByText("Someone who vouches.");
    expect(splitMentions).toHaveBeenCalled(); // or the count below would prove nothing
    vi.mocked(splitMentions).mockClear();
    const box = screen.getByRole("textbox", { name: "Ask a question about Indian law" });
    fireEvent.change(box, { target: { value: "What is" } });
    expect(box).toHaveValue("What is");
    expect(splitMentions).not.toHaveBeenCalled();
  });

  it("waits for no reveal, as it has none", () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false })); // motion is allowed
    vi.useFakeTimers();
    render(<Answer result={result} query="What is bail?" instant turn="bail" onSources={() => {}} />);
    render(<Refusal result={{ ...result, response_type: "refusal" }} onSuggestion={() => {}} instant />);
    expect(vi.getTimerCount()).toBe(0);
  });
});
