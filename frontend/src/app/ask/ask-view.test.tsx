import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Activity } from "react";
import { visit } from "../chat/fake-address";
import AskView from "./ask-view";
import { askHref } from "@/lib/corpus";

vi.mock("next/navigation", async () => {
  const { usePathname, useSearchParams } = await import("../chat/fake-address");
  return { usePathname, useSearchParams, useRouter: () => ({ push: vi.fn() }) };
});

const getToken = vi.fn();
const session: { isLoaded?: boolean; isSignedIn?: boolean; userId?: string | null } = {};
vi.mock("@clerk/nextjs", () => ({
  useAuth: () => ({ getToken, isLoaded: true, userId: "user_1", ...session }),
  SignInButton: ({ children, forceRedirectUrl }: { children: React.ReactNode; forceRedirectUrl: string }) => (
    <div data-testid="sign-in" data-return={forceRedirectUrl}>
      {children}
    </div>
  ),
  UserButton: () => null,
}));

const base = {
  response_type: "answer",
  refusal_reason: null,
  suggested_reformulation: null,
  answer: "Equality before the law is guaranteed.",
  answer_language: "en",
  trust_label: "corpus",
  citations: [
    {
      act: "Constitution of India",
      chapter: "Part III",
      number: "14",
      status: "in_force",
      text: "The State shall not deny to any person equality before the law.",
      superseded_by: null,
      supersedes: null,
    },
  ],
  fallback_sources: [],
};

const enc = new TextEncoder();
const frame = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
const stageFrame = (id: string, label: string) => frame("stage", { id, label });
const Q = "What is Article 14?";
// The two frames that end a stream that went well.
const done = (response: object = base, id = "c1", title = Q) =>
  frame("conversation", { id, title }) + frame("answer", response);

// A Response whose body streams the given SSE text, one chunk at a time.
function sseResponse(chunks: string[]) {
  return {
    ok: true,
    status: 200,
    body: new ReadableStream<Uint8Array>({
      start(c) {
        chunks.forEach((t) => c.enqueue(enc.encode(t)));
        c.close();
      },
    }),
  };
}

// A response whose chunks the test pushes by hand.
function controlledResponse() {
  let ctrl!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => (ctrl = c) });
  return {
    res: { ok: true, status: 200, body },
    push: (t: string) => ctrl.enqueue(enc.encode(t)),
    close: () => ctrl.close(),
  };
}

// Fakes everything but the sidebar's list of conversations, which is empty, so that `fn` sees
// only the requests the conversation on show makes.
function stubFetch(fn: (url: string, init?: RequestInit) => unknown) {
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) =>
    url.endsWith("/ask/conversations") ? Promise.resolve(json([])) : fn(url, init),
  );
}

// Every Query is answered with `body`, and saved to the conversation "c1".
function mockFetch(res: { ok: boolean; status: number; body?: unknown }) {
  const fn = vi.fn().mockImplementation(async () =>
    res.ok
      ? sseResponse([stageFrame("scope_check", "Checking your question"), done(res.body as object)])
      : { ok: false, status: res.status },
  );
  stubFetch(fn);
  return fn;
}

const box = () => screen.getByRole("textbox", { name: "Ask a question about Indian law" });
const sent = (fn: ReturnType<typeof vi.fn>, call = 0) => JSON.parse(fn.mock.calls[call][1].body as string);
const progress = () => screen.getByRole("status", { name: /progress/i });
// An answer's sources are in a panel, opened by a button that counts them.
const sourcesButton = () => screen.queryByRole("button", { name: /^Sources:/ });
const panel = () => screen.queryByRole("complementary", { name: "Sources" });
const unfold = async () => userEvent.click(await screen.findByRole("button", { name: /^Sources:/ }));

// Opens the page at an address.
function open(path = "/ask") {
  visit(path);
  return render(<AskView />);
}
const openAsking = (q = Q) => open(`/ask?${new URLSearchParams({ q })}`);

async function send(user: ReturnType<typeof userEvent.setup>, q: string) {
  await user.type(box(), `${q}{Enter}`);
}

async function ask() {
  const user = userEvent.setup();
  open();
  await send(user, Q);
  return user;
}

// An answer that has arrived, with its sources open.
async function answeredWithSources() {
  const user = await ask();
  await unfold();
  return user;
}

beforeEach(() => {
  getToken.mockResolvedValue("session-token");
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  vi.unstubAllGlobals();
  getToken.mockReset();
  delete session.isLoaded;
  delete session.isSignedIn;
  delete session.userId;
});

const newQuestion = () => screen.getByRole("link", { name: "New question" });
const saved = (query: string, answer: string) => ({ query, response: { ...base, answer } });
const json = (body: unknown) => ({ ok: true, status: 200, json: async () => body });

describe("a Law conversation", () => {
  it("opens on an empty box with the heading, the Hindi offer and the disclaimer", () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    open();
    expect(screen.getByText("Ask a question about Indian law", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText("आप हिंदी में भी पूछ सकते हैं।")).toHaveAttribute("lang", "hi");
    expect(screen.getByText(/not legal advice/i)).toBeInTheDocument();
    expect(box()).toHaveValue("");
    expect(fn).not.toHaveBeenCalled();
  });

  it("moves to the conversation's own address on the first answer, without asking again", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    visit("/ask");
    const entries = window.history.length;
    render(<AskView />);
    await send(userEvent.setup(), Q);
    expect(await screen.findByText(base.answer)).toBeInTheDocument();
    expect(window.location.pathname).toBe("/ask/c1");
    expect(window.history.length).toBe(entries); // replaced, not another entry
    expect(sent(fn)).toEqual({ query: Q });
    expect(fn).toHaveBeenCalledTimes(1); // nothing sent again, and nothing loaded
  });

  it("sends a later Query to the same conversation and appends it below", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(sseResponse([done({ ...base, answer: "First answer." })]))
      .mockResolvedValueOnce(sseResponse([done({ ...base, answer: "Second answer." })]));
    stubFetch(fn);
    const user = await ask();
    await screen.findByText("First answer.");
    await send(user, "And Article 15?");
    expect(await screen.findByText("Second answer.")).toBeInTheDocument();
    expect(sent(fn, 1)).toEqual({ query: "And Article 15?", conversation_id: "c1" });
    expect(screen.getByText("First answer.").compareDocumentPosition(screen.getByText("Second answer."))).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });

  it("shows a saved conversation's turns at its address, and continues it", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(json([saved("What is bail?", "Release."), saved("Who grants it?", "A court.")]))
      .mockResolvedValueOnce(sseResponse([done({ ...base, answer: "Third answer." }, "abc")]));
    stubFetch(fn);
    open("/ask/abc");
    expect(await screen.findByText("A court.")).toBeInTheDocument();
    expect(screen.getByText("Release.")).toBeInTheDocument();
    expect(fn.mock.calls[0][0]).toMatch(/\/ask\/conversations\/abc$/);
    // It lands on the latest one.
    expect(screen.queryByText("Starting…")).not.toBeInTheDocument();
    await send(userEvent.setup(), "And for a minor?");
    expect(await screen.findByText("Third answer.")).toBeInTheDocument();
    expect(sent(fn, 1)).toEqual({ query: "And for a minor?", conversation_id: "abc" });
  });

  it("says when the conversation is not there, and offers a new one", async () => {
    stubFetch(vi.fn().mockResolvedValue({ ok: false, status: 404 }));
    open("/ask/gone");
    expect(await screen.findByRole("alert")).toHaveTextContent("We could not find that conversation.");
    await userEvent.click(screen.getByRole("button", { name: "Start a new conversation" }));
    expect(window.location.pathname).toBe("/ask");
    expect(box()).toBeInTheDocument();
  });

  it("starts afresh as a new conversation when the open one turns out to be deleted", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(json([saved("What is bail?", "Release.")]))
      .mockResolvedValueOnce({ ok: false, status: 404 })
      .mockResolvedValueOnce(sseResponse([done({ ...base, answer: "Fresh answer." }, "c2")]));
    stubFetch(fn);
    open("/ask/abc");
    await screen.findByText("Release.");
    const user = userEvent.setup();
    await send(user, "And for a minor?");
    expect(await screen.findByRole("alert")).toHaveTextContent("start a new one");
    expect(window.location.pathname).toBe("/ask");
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Fresh answer.")).toBeInTheDocument();
    expect(sent(fn, 2)).toEqual({ query: "And for a minor?" });
    expect(window.location.pathname).toBe("/ask/c2");
  });

  it.each([
    ["New question", () => newQuestion()],
    ["the Ask a question link", () => screen.getByRole("link", { name: "Ask a question" })],
  ])("shows an empty box for %s, and the next Query starts a new conversation", async (_, control) => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    const user = await ask();
    await screen.findByText(base.answer);
    await user.click(control());
    expect(window.location.pathname).toBe("/ask");
    expect(screen.queryByText(base.answer)).not.toBeInTheDocument();
    expect(screen.getByText("आप हिंदी में भी पूछ सकते हैं।")).toBeInTheDocument();
    expect(box()).toHaveFocus();
    await send(user, "What is bail?");
    await screen.findByText(base.answer);
    expect(sent(fn, 1)).toEqual({ query: "What is bail?" });
  });

  it("empties a new question that failed, though the address does not change", async () => {
    mockFetch({ ok: false, status: 503 });
    const user = await ask();
    await screen.findByRole("alert");
    await user.click(newQuestion());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText(Q)).not.toBeInTheDocument();
  });

  it("cancels an answer still being written when New question is pressed", async () => {
    const live = controlledResponse();
    const fn = vi.fn().mockResolvedValue(live.res);
    stubFetch(fn);
    const user = await ask();
    await waitFor(() => expect(fn).toHaveBeenCalled());
    await user.click(newQuestion());
    expect(fn.mock.calls[0][1].signal.aborted).toBe(true);
    expect(screen.queryByText(Q)).not.toBeInTheDocument();
    expect(window.location.pathname).toBe("/ask");
  });

  it("cancels the Query in flight when another is sent", async () => {
    const first = controlledResponse();
    const fn = vi
      .fn()
      .mockResolvedValueOnce(first.res)
      .mockResolvedValueOnce(sseResponse([done({ ...base, answer: "Second answer." })]));
    stubFetch(fn);
    const user = await ask();
    first.push(stageFrame("scope_check", "First stage"));
    await screen.findByText("First stage");
    await send(user, "second");
    expect(await screen.findByText("Second answer.")).toBeInTheDocument();
    expect(fn.mock.calls[0][1].signal.aborted).toBe(true);
    expect(screen.queryByText("First stage")).not.toBeInTheDocument();
    expect(screen.queryByText(Q)).not.toBeInTheDocument();
  });

  it("does not show one user's conversation to another", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    visit("/ask");
    const { rerender } = render(<AskView />);
    await send(userEvent.setup(), Q);
    await screen.findByText(base.answer);
    stubFetch(vi.fn().mockResolvedValue({ ok: false, status: 404 }));
    session.userId = "user_2";
    await act(async () => rerender(<AskView />));
    expect(screen.queryByText(base.answer)).not.toBeInTheDocument();
  });

  it("does not call a session ended when a conversation fails to load while signed in", async () => {
    session.isSignedIn = true;
    stubFetch(vi.fn().mockResolvedValue({ ok: false, status: 401 }));
    open("/ask/abc");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("We could not confirm your sign-in. Please try again.");
    expect(within(alert).getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("asks to sign in again, coming back to the conversation", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(json([saved("What is bail?", "Release.")]))
      .mockImplementationOnce(async () => {
        session.isSignedIn = false;
        return { ok: false, status: 401 };
      });
    stubFetch(fn);
    open("/ask/abc");
    await screen.findByText("Release.");
    await send(userEvent.setup(), "And for a minor?");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByTestId("sign-in")).toHaveAttribute("data-return", "/ask/abc");
  });
});

describe("the question box and the page around it", () => {
  const notice = () => screen.getByRole("status", { name: "Answer notice" });
  const question = () => screen.getByText("You asked:").parentElement;

  it("sends on Enter and adds a new line on Shift+Enter", async () => {
    const user = userEvent.setup();
    const fn = mockFetch({ ok: true, status: 200, body: base });
    open();
    await user.type(box(), "What is bail?{Shift>}{Enter}{/Shift}And parole?");
    expect(box()).toHaveValue("What is bail?\nAnd parole?");
    expect(fn).not.toHaveBeenCalled();
    await user.keyboard("{Enter}");
    await screen.findByText(base.answer);
    expect(sent(fn).query).toBe("What is bail?\nAnd parole?");
    expect(box()).toHaveValue("");
  });

  it("leaves Enter to an input method that is composing text", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    open();
    await userEvent.type(box(), "जमानत");
    // fireEvent returns false when the key's own action was cancelled.
    expect(fireEvent.keyDown(box(), { key: "Enter", isComposing: true })).toBe(true);
    // Safari reports the Enter that ends a composition only by this key code.
    expect(fireEvent.keyDown(box(), { key: "Enter", keyCode: 229 })).toBe(true);
    expect(fn).not.toHaveBeenCalled();
    expect(box()).toHaveValue("जमानत");
  });

  it("sends nothing, and adds no line, for Enter in an empty box", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    open();
    await userEvent.type(box(), "   {Enter}");
    expect(box()).toHaveValue("   ");
    expect(fn).not.toHaveBeenCalled();
  });

  it("scrolls each new question to the top of view", async () => {
    const user = userEvent.setup();
    // What was scrolled to, and what it held at that moment.
    const scrolled: { text: string; block?: ScrollLogicalPosition }[] = [];
    Element.prototype.scrollIntoView = function (this: Element, options?: boolean | ScrollIntoViewOptions) {
      scrolled.push({ text: this.textContent!, block: (options as ScrollIntoViewOptions).block });
    };
    stubFetch(
      vi
        .fn()
        .mockResolvedValueOnce(json([saved(Q, "Equality.")]))
        .mockResolvedValueOnce(sseResponse([frame("error", { stage: "generation", message: "x" })]))
        .mockResolvedValueOnce(sseResponse([done({ ...base, answer: "Only citizens." })])),
    );
    open("/ask/c1");
    await screen.findByText("Equality.");
    expect(scrolled).toEqual([]); // a conversation that is only loaded stays where it is
    await send(user, "And Article 15?");
    expect(scrolled).toEqual([{ text: "You asked: And Article 15?", block: "start" }]);
    // Asked again, it is scrolled to again.
    await user.click(await screen.findByRole("button", { name: "Try again" }));
    expect(scrolled).toHaveLength(2);
    expect(await screen.findByText("Only citizens.")).toBeInTheDocument();
    expect(scrolled).toHaveLength(2); // the answer arriving does not move the reader
  });

  it("moves focus to the question just asked, and on to the box when it is answered", async () => {
    const user = userEvent.setup();
    const stream = controlledResponse();
    stubFetch(
      vi
        .fn()
        .mockResolvedValueOnce(sseResponse([frame("error", { stage: "generation", message: "x" })]))
        .mockResolvedValueOnce(stream.res),
    );
    open();
    await send(user, Q);
    // The button pressed goes away with the error, so focus is put on the question asked again.
    await user.click(await screen.findByRole("button", { name: "Try again" }));
    expect(question()).toHaveFocus();
    expect(notice()).toBeEmptyDOMElement();
    stream.push(done());
    expect(await screen.findByText(base.answer)).toBeInTheDocument();
    expect(box()).toHaveFocus();
    expect(notice()).toHaveTextContent("Your answer is ready.");
  });

  it("leaves focus where the reader has moved it while the answer was written", async () => {
    const user = userEvent.setup();
    const stream = controlledResponse();
    stubFetch(vi.fn().mockResolvedValueOnce(json([saved(Q, "Equality.")])).mockResolvedValueOnce(stream.res));
    open("/ask/c1");
    await screen.findByText("Equality.");
    await send(user, "And Article 15?");
    const elsewhere = screen.getByRole("button", { name: /^Sources:/ });
    elsewhere.focus();
    stream.push(done({ ...base, answer: "Only citizens.", citations: [] }));
    expect(await screen.findByText("Only citizens.")).toBeInTheDocument();
    expect(elsewhere).toHaveFocus();
  });

  it("loads a conversation again on Try again", async () => {
    stubFetch(
      vi.fn().mockResolvedValueOnce({ ok: false, status: 503 }).mockResolvedValueOnce(json([saved(Q, "Equality.")])),
    );
    open("/ask/c1");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/unavailable/i);
    await userEvent.click(within(alert).getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Equality.")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows an answer saved when Points could still name Clauses", async () => {
    const points = [{ text: "Equality.", citations: [{ act: "Constitution of India", number: "14" }], clauses: [], web: [] }];
    stubFetch(vi.fn().mockResolvedValueOnce(json([{ query: Q, response: { ...base, answer: "Equality.", points } }])));
    open("/ask/c1");
    expect(await screen.findByRole("button", { name: "Source 1: Constitution of India, Article 14" })).toBeInTheDocument();
  });

  it("puts an answer's headings under the conversation's", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await answeredWithSources();
    const level = (name: string | RegExp) => screen.getByRole("heading", { name }).tagName;
    expect(level("Your conversation")).toBe("H2");
    expect(level("Answer")).toBe("H3");
    expect(level("Citations")).toBe("H3");
    expect(level(/Constitution of India, Article 14/)).toBe("H4");
  });

  it("says a Citation is repealed before its sources are opened", async () => {
    mockFetch({ ok: true, status: 200, body: { ...base, citations: [{ ...base.citations[0], status: "repealed" }] } });
    await ask();
    expect(await screen.findByRole("button", { name: /^Sources: 1 Citation\s*\(1 repealed\)$/ })).toBeVisible();
  });
});

describe("a link carrying a Query", () => {
  it("asks it as a new conversation at once, then drops it from the address", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    openAsking();
    expect(screen.getByText(Q)).toBeInTheDocument();
    expect(await screen.findByText(base.answer)).toBeInTheDocument();
    expect(fn).toHaveBeenCalledTimes(1);
    expect(sent(fn)).toEqual({ query: Q });
    expect(window.location.pathname + window.location.search).toBe("/ask/c1");
  });

  it("waits for Clerk, as after signing in, and asks once", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    session.isLoaded = false;
    const { rerender } = openAsking();
    await act(async () => new Promise((r) => setTimeout(r, 10)));
    expect(fn).not.toHaveBeenCalled();
    session.isLoaded = true;
    rerender(<AskView />);
    expect(await screen.findByText(base.answer)).toBeInTheDocument();
    expect(fn).toHaveBeenCalledTimes(1);
  });

  it("asks again when followed again", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    openAsking();
    await screen.findByText(base.answer);
    act(() => window.history.pushState(null, "", `/ask?${new URLSearchParams({ q: Q })}`));
    await waitFor(() => expect(fn).toHaveBeenCalledTimes(2));
    expect(sent(fn, 1)).toEqual({ query: Q });
  });

  it("restarts a request that leaving the page interrupted", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(controlledResponse().res)
      .mockResolvedValueOnce(sseResponse([done()]));
    stubFetch(fn);
    // The screen as Next keeps it: hidden on leaving for another page, shown again on return.
    const view = (mode: "visible" | "hidden") => (
      <Activity mode={mode}>
        <AskView />
      </Activity>
    );
    visit(`/ask?${new URLSearchParams({ q: Q })}`);
    const { rerender } = render(view("visible"));
    await waitFor(() => expect(fn).toHaveBeenCalledTimes(1));
    await act(async () => rerender(view("hidden")));
    expect(fn.mock.calls[0][1].signal.aborted).toBe(true);
    await act(async () => rerender(view("visible")));
    expect(await screen.findByText(base.answer)).toBeInTheDocument();
    expect(fn).toHaveBeenCalledTimes(2);
  });
});

describe("an answer on Ask", () => {
  it("shows the disclaimer, Trust label and Citations", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await ask();
    expect(await screen.findByText("From statute text")).toBeInTheDocument();
    expect(screen.getByText(/not legal advice/i)).toBeInTheDocument();
    await unfold();
    expect(within(panel()!).getByRole("button", { name: /^Constitution of India, Article 14/ })).toBeInTheDocument();
  });

  it("keeps one disclaimer, beside the answer once there is one", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await ask();
    await screen.findByRole("button", { name: "Copy answer" });
    expect(screen.getByRole("region", { name: "Answer" })).toHaveTextContent(/not legal advice/i);
    expect(screen.getAllByText(/not legal advice/i)).toHaveLength(1);
  });

  it("opens an only Citation with its sources, and folds and unfolds its text", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    const user = await answeredWithSources();
    const toggle = await screen.findByRole("button", { name: /Constitution of India, Article 14/ });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(/shall not deny to any person/)).toBeVisible();
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(/shall not deny to any person/)).not.toBeInTheDocument();
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
  });

  it("shows a model Act Citation as not in force by itself", async () => {
    mockFetch({
      ok: true,
      status: 200,
      body: {
        ...base,
        citations: [
          {
            ...base.citations[0],
            act: "Model Tenancy Act",
            chapter: "Security deposit",
            number: "11",
            status: "model",
            text: "The security deposit shall not exceed two months' rent.",
          },
        ],
      },
    });
    await answeredWithSources();
    const toggle = await screen.findByRole("button", { name: /Model Tenancy Act, Section 11/ });
    expect(toggle).toHaveTextContent(/model Act, not in force by itself/);
    expect(toggle).not.toHaveTextContent(/\bin force\)/);
    const note = screen
      .getAllByRole("note")
      .find((n) => /model Act, a template/.test(n.textContent ?? ""));
    expect(note).toHaveTextContent(/State's own law may differ/);
  });

  it("labels Fallback answers as lower trust and lists sources", async () => {
    mockFetch({
      ok: true,
      status: 200,
      body: {
        ...base,
        trust_label: "fallback",
        citations: [],
        fallback_sources: [{ title: "Example Law Blog", url: "https://example.com/a", snippet: "s" }],
      },
    });
    await answeredWithSources();
    expect(screen.getByText(/less reliable/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Example Law Blog" })).toHaveAttribute(
      "href",
      "https://example.com/a",
    );
  });

  it("shows the Query and its Stages while waiting", async () => {
    stubFetch(vi.fn(() => new Promise(() => {})));
    await ask();
    expect(screen.getByText(Q)).toBeInTheDocument();
    expect(box()).toHaveValue("");
    expect(progress()).toBeInTheDocument();
  });

  it("explains rate limits", async () => {
    mockFetch({ ok: false, status: 429 });
    await ask();
    expect(await screen.findByRole("alert")).toHaveTextContent(/too many questions/i);
  });

  it("says how long to wait when the limit will not lift for hours", async () => {
    stubFetch(
      vi.fn().mockResolvedValue({
        ok: false,
        status: 429,
        headers: new Headers({ "Retry-After": "19800" }),
      }),
    );
    await ask();
    expect(await screen.findByRole("alert")).toHaveTextContent("try again in 5 hours 30 minutes");
  });

  it("offers sign-in instead of Try again once the session has ended", async () => {
    session.isSignedIn = false;
    mockFetch({ ok: false, status: 401 });
    openAsking();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Your session has expired. Sign in again to ask your question.");
    expect(within(alert).getByRole("button", { name: "Sign in again" })).toBeInTheDocument();
    expect(within(alert).queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
    expect(within(alert).getByTestId("sign-in")).toHaveAttribute("data-return", "/ask?q=What+is+Article+14%3F");
  });

  it("asks a long Query that came packed in the address, whole", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    const q = "क".repeat(2000);
    open(askHref(q));
    await waitFor(() => expect(fn).toHaveBeenCalledTimes(1));
    expect(sent(fn).query).toBe(q);
  });

  it("stops at the longest Query and counts down near it", () => {
    open();
    expect(box()).toHaveAttribute("maxlength", "2000");
    expect(screen.queryByText(/characters left/)).not.toBeInTheDocument();
    fireEvent.change(box(), { target: { value: "a".repeat(1900) } });
    expect(screen.getByText("100 characters left")).toBeInTheDocument();
  });

  it("does not call a reply that found no source a ready answer", async () => {
    mockFetch({ ok: true, status: 200, body: { ...base, trust_label: "none", citations: [] } });
    await ask();
    expect(
      await screen.findByText("LegalLens found no supporting source for that question."),
    ).toHaveAttribute("role", "status");
    expect(screen.queryByText("Your answer is ready.")).not.toBeInTheDocument();
  });

  it("announces that the answer is ready", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await ask();
    expect(await screen.findByText("Your answer is ready.")).toHaveAttribute("role", "status");
  });

  const refused = {
    ...base,
    response_type: "refusal",
    refusal_reason: "LegalLens cannot choose for you.",
    suggested_reformulation: "What does Article 14 say?",
    answer: "",
    citations: [],
  };

  it("asks a suggested question in one press, in the same conversation", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(sseResponse([done(refused)]))
      .mockResolvedValueOnce(sseResponse([done()]));
    stubFetch(fn);
    const user = await ask();
    const suggested = await screen.findByRole("button", { name: "Ask this instead" });
    expect(suggested).toHaveAccessibleDescription("What does Article 14 say?");
    await user.click(suggested);
    expect(await screen.findByText("From statute text")).toBeInTheDocument();
    expect(sent(fn, 1)).toEqual({ query: "What does Article 14 say?", conversation_id: "c1" });
    // The refused Query stays in the conversation.
    expect(screen.getByRole("status", { name: "Refusal" })).toBeInTheDocument();
    expect(box()).toHaveFocus();
  });

  it("marks the language of a suggested question", async () => {
    mockFetch({
      ok: true,
      status: 200,
      body: { ...refused, answer_language: "hi", suggested_reformulation: "अनुच्छेद 14 क्या कहता है?" },
    });
    await ask();
    expect(await screen.findByText("अनुच्छेद 14 क्या कहता है?")).toHaveAttribute("lang", "hi");
  });

  it("offers nothing to ask when a refusal suggests nothing", async () => {
    mockFetch({ ok: true, status: 200, body: { ...refused, suggested_reformulation: null } });
    await ask();
    await screen.findByRole("status", { name: "Refusal" });
    expect(screen.queryByRole("button", { name: "Ask this instead" })).not.toBeInTheDocument();
  });

  it("opens a mentioned Provision from the keyboard", async () => {
    mockFetch({ ok: true, status: 200, body: { ...base, answer: "See Article 14." } });
    const user = await ask();
    (await screen.findByRole("button", { name: "Article 14" })).focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("button", { name: /Constitution of India, Article 14/ })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("sends the Clerk session token as a bearer token", async () => {
    const fn = mockFetch({ ok: true, status: 200, body: base });
    await ask();
    await screen.findByText("From statute text");
    expect(fn.mock.calls[0][1].headers).toMatchObject({
      Authorization: "Bearer session-token",
    });
  });

  it("offers Try again, not sign-in, when a signed-in reader is answered 401", async () => {
    session.isSignedIn = true;
    mockFetch({ ok: false, status: 401 });
    await ask();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("We could not confirm your sign-in. Please try again.");
    expect(within(alert).getByRole("button", { name: "Try again" })).toBeInTheDocument();
    expect(within(alert).queryByRole("button", { name: "Sign in again" })).not.toBeInTheDocument();
  });

  it("asks again by itself with a fresh token when the first is refused", async () => {
    getToken.mockImplementation(async (o?: { skipCache?: boolean }) => (o?.skipCache ? "fresh" : "stale"));
    const fn = vi.fn(async (_url: string, init?: RequestInit) =>
      (init?.headers as Record<string, string>).Authorization === "Bearer fresh"
        ? sseResponse([done()])
        : { ok: false, status: 401 },
    );
    stubFetch(fn);
    await ask();
    expect(await screen.findByText(base.answer)).toBeInTheDocument();
    expect(fn).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("explains service errors", async () => {
    mockFetch({ ok: false, status: 503 });
    await ask();
    expect(await screen.findByRole("alert")).toHaveTextContent(/unavailable/i);
  });

  it("explains network failures", async () => {
    stubFetch(vi.fn().mockRejectedValue(new TypeError("fail")));
    await ask();
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent(/could not reach/i),
    );
  });

  it("posts to the stream endpoint and shows Stages in order with the active one marked", async () => {
    const live = controlledResponse();
    const fn = vi.fn().mockResolvedValue(live.res);
    stubFetch(fn);
    await ask();
    await waitFor(() => expect(fn).toHaveBeenCalled());
    expect(fn.mock.calls[0][0]).toMatch(/\/ask\/stream$/);
    live.push(stageFrame("scope_check", "Checking your question"));
    live.push(stageFrame("retrieval", "Searching the statutes"));
    await waitFor(() => expect(within(progress()).getAllByRole("listitem")).toHaveLength(2));
    const [first, second] = within(progress()).getAllByRole("listitem");
    expect(first).toHaveTextContent("Checking your question (done)");
    expect(second).toHaveTextContent("Searching the statutes (in progress)");
    live.push(done());
    live.close();
    expect(await screen.findByText("From statute text")).toBeInTheDocument();
    expect(screen.queryByRole("status", { name: /progress/i })).not.toBeInTheDocument();
  });

  it("handles frames split across chunks", async () => {
    const text = stageFrame("scope_check", "Checking your question") + done();
    const mid = Math.floor(text.length / 2);
    stubFetch(vi.fn().mockResolvedValue(sseResponse([text.slice(0, mid), text.slice(mid)])));
    await ask();
    expect(await screen.findByText("From statute text")).toBeInTheDocument();
  });

  it("skips a malformed frame, ignores keepalives and keeps a final frame with no blank line", async () => {
    const text =
      ": keepalive\n\n" +
      "event: stage\ndata: {oops\n\n" +
      stageFrame("scope_check", "Checking your question") +
      done().trimEnd();
    stubFetch(vi.fn().mockResolvedValue(sseResponse([text])));
    await ask();
    expect(await screen.findByText("From statute text")).toBeInTheDocument();
  });

  it("shows a starting message before the first Stage arrives", async () => {
    const live = controlledResponse();
    stubFetch(vi.fn().mockResolvedValue(live.res));
    await ask();
    expect(await screen.findByText("Starting…")).toBeInTheDocument();
    live.close();
  });

  it("explains a stream that reports an error or drops", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(sseResponse([frame("error", { stage: "grading", message: "x" })]))
      .mockResolvedValueOnce(sseResponse([stageFrame("scope_check", "Checking")]));
    stubFetch(fn);
    const user = await ask();
    expect(await screen.findByRole("alert")).toHaveTextContent(/unavailable/i);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/could not reach/i));
  });

  it("marks the running Stage failed after an error event and Try again resubmits the Query", async () => {
    const fn = vi
      .fn()
      .mockResolvedValueOnce(
        sseResponse([
          stageFrame("scope_check", "Checking your question"),
          stageFrame("generation", "Writing the answer"),
          frame("error", { stage: "generation", message: "x" }),
        ]),
      )
      .mockResolvedValueOnce(sseResponse([done()]));
    stubFetch(fn);
    const user = await ask();
    expect(await screen.findByRole("alert")).toHaveTextContent(/unavailable/i);
    const failed = screen.getByText("Writing the answer").closest("li")!;
    expect(failed).toHaveTextContent(/failed/i);
    expect(screen.getByText("Checking your question").closest("li")).toHaveTextContent(/done/i);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/Equality before the law/)).toBeInTheDocument();
    expect(fn).toHaveBeenCalledTimes(2);
    expect(JSON.parse(fn.mock.calls[1][1].body)).toEqual({ query: "What is Article 14?" });
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it("treats a stream that ends without an answer or error as a failure of the running Stage", async () => {
    stubFetch(
      vi.fn().mockResolvedValue(
        sseResponse([stageFrame("scope_check", "Checking"), stageFrame("retrieval", "Searching")]),
      ),
    );
    await ask();
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("Searching").closest("li")).toHaveTextContent(/failed/i);
    expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
  });
});

describe("answer reveal", () => {
  const longAnswer = Array.from({ length: 200 }, (_, i) => `word${i}`).join(" ");
  const hindiAnswer = "अनुच्छेद 14 के अनुसार कानून के समक्ष सभी व्यक्ति समान हैं।\n\nयह अधिकार सभी को मिलता है।";

  function allowMotion() {
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: false,
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    }));
  }

  async function startAnswering(body: object) {
    allowMotion();
    vi.useFakeTimers();
    stubFetch(vi.fn().mockResolvedValue(sseResponse([done(body)])));
    openAsking();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
  }

  const advance = (ms: number) =>
    act(async () => {
      await vi.advanceTimersByTimeAsync(ms);
    });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("writes out a shorter answer at a steady pace, so it takes less time", async () => {
    await startAnswering({ ...base, answer: longAnswer.split(" ").slice(0, 60).join(" ") });
    await advance(1500);
    expect(sourcesButton()).not.toBeInTheDocument();
    await advance(700);
    expect(sourcesButton()).toBeInTheDocument();
  });

  it("writes the words out one after another, with all of them there for screen readers", async () => {
    await startAnswering({ ...base, answer: longAnswer });
    const section = screen.getByRole("region", { name: "Answer" });
    const written = () => section.querySelectorAll(".reveal-word").length;
    const early = written();
    await advance(1500);
    const middle = written();
    await advance(1500);
    expect(early).toBeLessThan(5);
    expect(middle).toBeGreaterThan(early + 30);
    expect(written()).toBeGreaterThan(middle + 30);
    expect(written()).toBeLessThan(200);
    expect(section).toHaveTextContent(longAnswer);
  });

  it("shows the Trust label at once, then the Citations when the reveal ends", async () => {
    await startAnswering({ ...base, answer: longAnswer });
    const section = screen.getByRole("region", { name: "Answer" });
    expect(section).toHaveTextContent(longAnswer);
    expect(screen.getByText("From statute text")).toBeInTheDocument();
    expect(sourcesButton()).not.toBeInTheDocument();

    await advance(5000);
    expect(sourcesButton()).not.toBeInTheDocument();
    // However long the answer, the reader is not kept from its Citations for more than 6 seconds.
    await advance(1000);
    expect(sourcesButton()).toBeInTheDocument();
  });

  it("shows the Citations at once when the answer is clicked", async () => {
    await startAnswering({ ...base, answer: longAnswer });
    expect(sourcesButton()).not.toBeInTheDocument();
    fireEvent.click(screen.getByText(/word0/));
    expect(screen.getByText("From statute text")).toBeInTheDocument();
    expect(sourcesButton()).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Answer" })).toHaveTextContent(longAnswer);
  });

  it("shows the Citations at once when Escape is pressed", async () => {
    await startAnswering({ ...base, answer: longAnswer });
    expect(sourcesButton()).not.toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(sourcesButton()).toBeInTheDocument();
  });

  it("does not reveal an answer afresh when the screen is shown again", async () => {
    allowMotion();
    vi.useFakeTimers();
    stubFetch(
      vi.fn().mockResolvedValue(sseResponse([done({ ...base, answer: longAnswer })])),
    );
    const view = (mode: "visible" | "hidden") => (
      <Activity mode={mode}>
        <AskView />
      </Activity>
    );
    visit(`/ask?${new URLSearchParams({ q: Q })}`);
    const { rerender, container } = render(view("visible"));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(container.querySelector(".reveal-word")).not.toBeNull();
    await act(async () => rerender(view("hidden")));
    await act(async () => rerender(view("visible")));
    expect(container.querySelector(".reveal-word, .reveal-in")).toBeNull();
    expect(sourcesButton()).toBeInTheDocument();
  });

  it("says what a web-sourced Trust label means before the answer, and nothing extra for statute text", async () => {
    await startAnswering({ ...base, answer: "Short.", trust_label: "fallback" });
    expect(screen.getByText(/draws on web search/)).toBeInTheDocument();
    cleanup();
    await startAnswering({ ...base, answer: "Short." });
    expect(screen.queryByText(/The answer cites Provisions/)).not.toBeInTheDocument();
  });

  it("reveals a refusal the same way", async () => {
    await startAnswering({
      ...base,
      response_type: "refusal",
      refusal_reason: "This is outside Indian law.",
      suggested_reformulation: "What does Article 14 say?",
      answer: "",
      citations: [],
    });
    const refusal = screen.getByRole("status", { name: "Refusal" });
    expect(refusal).toHaveTextContent("This is outside Indian law.");
    expect(screen.queryByRole("button", { name: "Ask this instead" })).not.toBeInTheDocument();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(900);
    });
    expect(screen.getByRole("button", { name: "Ask this instead" })).toBeInTheDocument();
  });

  it("keeps Hindi words whole and the complete text readable during the reveal", async () => {
    await startAnswering({ ...base, answer: hindiAnswer, answer_language: "hi" });
    const section = screen.getByRole("region", { name: "उत्तर" });
    expect(section.textContent).toContain("अनुच्छेद 14 के अनुसार कानून के समक्ष सभी व्यक्ति समान हैं।");
    expect(section.textContent).toContain("यह अधिकार सभी को मिलता है।");
    expect(section.querySelector("[aria-hidden='true']")).toBeNull();
    expect(section.querySelector("[aria-live]")).toBeNull();
  });
});

describe("Provision mentions in answers", () => {
  const bns = {
    ...base.citations[0],
    act: "Bharatiya Nyaya Sanhita",
    chapter: "Offences affecting the human body",
    number: "103",
    text: "Whoever commits murder shall be punished with death or imprisonment for life.",
  };
  const withAnswer = (answer: string, extra: Partial<typeof base> = {}) =>
    mockFetch({
      ok: true,
      status: 200,
      body: { ...base, answer, citations: [base.citations[0], bns], ...extra },
    });

  it("turns a mention of a cited Provision into a chip that opens its Citation card", async () => {
    withAnswer("Murder is punished under BNS 103. Equality is in Article 14.");
    const user = await ask();
    const chip = await screen.findByRole("button", { name: "BNS 103" });
    // The card is in the sources panel, which following the mention opens.
    expect(screen.queryByRole("button", { name: /Bharatiya Nyaya Sanhita, Section 103/ })).not.toBeInTheDocument();
    await user.click(chip);
    const toggle = screen.getByRole("button", { name: /Bharatiya Nyaya Sanhita, Section 103/ });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(/commits murder/)).toBeVisible();
    // Clicking again keeps the card open rather than toggling it shut.
    await user.click(chip);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
  });

  it("matches 'Article 14' and 'section 103 of the Bharatiya Nyaya Sanhita'", async () => {
    withAnswer("See Article 14 and section 103 of the Bharatiya Nyaya Sanhita.");
    await ask();
    expect(await screen.findByRole("button", { name: "Article 14" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "section 103 of the Bharatiya Nyaya Sanhita" }),
    ).toBeInTheDocument();
  });

  it("matches mentions in Hindi answer text", async () => {
    withAnswer("हत्या की सज़ा BNS 103 में है। देखें अनुच्छेद 14 और धारा 103 BNS।", {
      answer_language: "hi",
    });
    await ask();
    expect(await screen.findAllByRole("button", { name: /BNS 103|धारा 103 BNS/ })).toHaveLength(2);
    expect(screen.getByRole("button", { name: "अनुच्छेद 14" })).toBeInTheDocument();
  });

  it("does not link a Provision that was not cited", async () => {
    withAnswer("Murder was IPC 302 and theft is BNS 303.");
    await ask();
    await screen.findByText("From statute text");
    expect(screen.queryByRole("button", { name: /IPC 302|BNS 303/ })).not.toBeInTheDocument();
    expect(screen.getByText(/Murder was IPC 302 and theft is BNS 303\./)).toBeInTheDocument();
  });

  it("keeps the answer text whole around chips", async () => {
    withAnswer("Murder is punished under BNS 103, which is serious.");
    await ask();
    await screen.findByRole("button", { name: "BNS 103" });
    expect(screen.getByLabelText("Answer").textContent).toContain(
      "Murder is punished under BNS 103, which is serious.",
    );
  });
});

describe("chip case handling", () => {
  it("opens and focuses the card when the answer's number differs in case", async () => {
    mockFetch({
      ok: true,
      status: 200,
      body: {
        ...base,
        answer: "See BNS 103a.",
        citations: [{ ...base.citations[0], act: "Bharatiya Nyaya Sanhita", number: "103A" }],
      },
    });
    const user = await ask();
    await user.click(await screen.findByRole("button", { name: "BNS 103a" }));
    const toggle = screen.getByRole("button", { name: /Bharatiya Nyaya Sanhita, Section 103A/ });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(toggle).toHaveFocus();
  });
});

describe("Copy answer", () => {
  function stubClipboard(writeText: (text: string) => Promise<void>) {
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  }

  it("copies the answer, its Citations and the disclaimer, and says so", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await ask();
    const writeText = vi.fn().mockResolvedValue(undefined);
    stubClipboard(writeText);
    fireEvent.click(await screen.findByRole("button", { name: "Copy answer" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    const copied = writeText.mock.calls[0][0] as string;
    expect(copied).toContain("Equality before the law is guaranteed.");
    expect(copied).toContain("- Constitution of India, Article 14");
    expect(copied.startsWith("Question: What is Article 14?\n\nFrom statute text")).toBe(true);
    expect(copied).toContain(`${window.location.origin}/law/Constitution%20of%20India/14`);
    expect(copied).toMatch(/not legal advice/i);
    expect(await screen.findByText("Copied")).toBeInTheDocument();
  });

  it("says when the answer could not be copied", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await ask();
    stubClipboard(vi.fn().mockRejectedValue(new Error("denied")));
    fireEvent.click(await screen.findByRole("button", { name: "Copy answer" }));
    expect(await screen.findByText("Could not copy")).toBeInTheDocument();
  });

  it("says so when the browser has no clipboard", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await ask();
    Object.defineProperty(navigator, "clipboard", { value: undefined, configurable: true });
    fireEvent.click(await screen.findByRole("button", { name: "Copy answer" }));
    expect(await screen.findByText("Could not copy")).toBeInTheDocument();
  });

  it("is not offered on a refusal", async () => {
    mockFetch({
      ok: true,
      status: 200,
      body: {
        ...base,
        response_type: "refusal",
        refusal_reason: "This is outside Indian law.",
        answer: "",
        citations: [],
      },
    });
    await ask();
    await screen.findByRole("status", { name: "Refusal" });
    expect(screen.queryByRole("button", { name: "Copy answer" })).not.toBeInTheDocument();
  });
});

describe("Citation links to the law", () => {
  it("links each Citation card to the full Provision", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await answeredWithSources();
    const link = await screen.findByRole("link", { name: /Open full Provision: Constitution of India, Article 14/ });
    expect(link).toHaveAttribute("href", "/law/Constitution%20of%20India/14");
  });

  it("links a repealed Citation to the law that replaced it, and a replacing one to its predecessor", async () => {
    mockFetch({
      ok: true,
      status: 200,
      body: {
        ...base,
        citations: [
          {
            ...base.citations[0],
            act: "Indian Penal Code",
            number: "302",
            status: "repealed",
            superseded_by: "Bharatiya Nyaya Sanhita 103",
          },
          {
            ...base.citations[0],
            act: "Bharatiya Nyaya Sanhita",
            number: "103",
            supersedes: "Indian Penal Code 302",
          },
        ],
      },
    });
    const user = await answeredWithSources();
    const note = (await screen.findAllByRole("note")).find((n) => /was repealed/.test(n.textContent ?? ""))!;
    expect(note).toHaveTextContent("This Provision was repealed on 1 July 2024. The current law is Bharatiya Nyaya Sanhita, Section 103.");
    expect(within(note).getByRole("link", { name: "Bharatiya Nyaya Sanhita, Section 103" })).toHaveAttribute(
      "href",
      "/law/Bharatiya%20Nyaya%20Sanhita/103",
    );
    await user.click(screen.getByRole("button", { name: /Bharatiya Nyaya Sanhita, Section 103/ }));
    expect(screen.getByText(/^Replaces/)).toHaveTextContent("Replaces Indian Penal Code, Section 302, repealed on 1 July 2024.");
    expect(screen.getByRole("link", { name: "Indian Penal Code, Section 302" })).toHaveAttribute(
      "href",
      "/law/Indian%20Penal%20Code/302",
    );
  });
});

describe("what was checked", () => {
  // Only that each Provision is there, so it must not read as a check of the answer itself.
  it("says how many Provisions were found, and leaves checking the answer to the reader", async () => {
    mockFetch({ ok: true, status: 200, body: base });
    await ask();
    expect(
      await screen.findByText("1 Provision found in the statute text. Read it to check this answer."),
    ).toBeInTheDocument();
  });

  it("says so of several", async () => {
    mockFetch({ ok: true, status: 200, body: { ...base, citations: [base.citations[0], { ...base.citations[0], number: "15" }] } });
    await ask();
    expect(
      await screen.findByText("2 Provisions found in the statute text. Read them to check this answer."),
    ).toBeInTheDocument();
  });

  it("claims nothing found for an answer with no Citations", async () => {
    mockFetch({ ok: true, status: 200, body: { ...base, trust_label: "fallback", citations: [] } });
    await ask();
    await screen.findByText(/less reliable/i);
    expect(screen.queryByText(/found in the statute text/)).not.toBeInTheDocument();
  });
});

describe("repealed mentions", () => {
  const current = {
    ...base.citations[0],
    act: "Bharatiya Nyaya Sanhita",
    number: "318",
    supersedes: "Indian Penal Code 420",
  };
  const old = {
    ...base.citations[0],
    act: "Indian Penal Code",
    number: "420",
    status: "repealed",
    superseded_by: "Bharatiya Nyaya Sanhita 318",
  };
  const answered = async (answer: string, citations: object[], extra: object = {}) => {
    mockFetch({ ok: true, status: 200, body: { ...base, answer, citations, ...extra } });
    const user = await ask();
    await screen.findByRole("button", { name: /^(Copy answer|उत्तर कॉपी करें)$/ });
    return { user, text: screen.getByRole("region", { name: /^(Answer|उत्तर)$/ }) };
  };

  it("strikes them out and names the replacement where each is first named", async () => {
    const { text } = await answered("IPC 420 covered cheating.\n\nIPC 420 is gone.", [old, current]);
    expect([...text.querySelectorAll("p s")].map((s) => s.textContent)).toEqual(["IPC 420", "IPC 420"]);
    expect(text).toHaveTextContent("IPC 420 (repealed, now BNS 318) covered cheating.");
    expect(text).toHaveTextContent("IPC 420 (repealed) is gone.");
    expect(text.textContent!.match(/now BNS 318/g)).toHaveLength(1);
  });

  it("goes to the replacement's card from its name", async () => {
    const { user, text } = await answered("IPC 420 covered cheating.", [old, current]);
    await user.click(within(text).getByRole("button", { name: "BNS 318" }));
    expect(screen.getByRole("button", { name: /Bharatiya Nyaya Sanhita, Section 318/ })).toHaveFocus();
  });

  it("knows a repealed Provision from the one that replaced it, though it is not cited", async () => {
    const { text } = await answered("IPC 420 covered cheating.", [current]);
    expect(text.querySelector("p s")).toHaveTextContent("IPC 420");
    expect(text).toHaveTextContent("IPC 420 (repealed, now BNS 318)");
    expect(within(text).queryByRole("button", { name: "IPC 420" })).not.toBeInTheDocument();
  });

  it("says it in Hindi in a Hindi answer", async () => {
    const { text } = await answered("IPC 420 धोखाधड़ी पर था।", [old, current], { answer_language: "hi" });
    expect(text).toHaveTextContent("IPC 420 (निरस्त, अब BNS 318)");
  });

  it("leaves an in-force mention as it was", async () => {
    const { text } = await answered("BNS 318 covers cheating.", [current]);
    expect(text.querySelector("p s")).toBeNull();
  });
});

describe("Markers", () => {
  const bns103 = {
    ...base.citations[0],
    act: "Bharatiya Nyaya Sanhita",
    chapter: "Chapter VI",
    number: "103",
    text: "Whoever commits murder shall be punished with death or imprisonment for life.",
  };
  const article14 = base.citations[0];
  const web = { title: "Bail in India", url: "https://example.org/bail", snippet: "" };
  const point = (text: string, over: object = {}) => ({ text, citations: [], web: [], ...over });
  const names = (c: { act: string; number: string }) => ({ citations: [{ act: c.act, number: c.number }] });
  // A response made of these Points, its answer their texts joined as the backend joins them.
  const pointed = (points: ReturnType<typeof point>[], over: object = {}) => ({
    ...base,
    answer: points.map((p) => p.text).join("\n\n"),
    citations: [article14, bns103],
    points,
    ...over,
  });
  const answered = async (body: object) => {
    mockFetch({ ok: true, status: 200, body });
    const user = await ask();
    await screen.findByRole("button", { name: /^(Copy answer|उत्तर कॉपी करें)$/ });
    return user;
  };
  const markers = () => screen.queryAllByRole("button", { name: /^Source \d/ });
  const labels = (els: HTMLElement[]) => els.map((e) => e.getAttribute("aria-label"));
  const paragraph = (text: string) => screen.getByText((_, el) => el?.tagName === "P" && !!el.textContent?.startsWith(text));
  const card = (name: RegExp) => screen.getByRole("button", { name });

  it("ends each Point with a Marker that opens its source", async () => {
    const user = await answered(
      pointed([point("Murder is punished with death.", names(bns103)), point("All are equal.", names(article14))]),
    );
    expect(labels(markers())).toEqual([
      "Source 1: Bharatiya Nyaya Sanhita, Section 103",
      "Source 2: Constitution of India, Article 14",
    ]);
    const marker = within(paragraph("Murder is")).getByRole("button", {
      name: "Source 1: Bharatiya Nyaya Sanhita, Section 103",
    });
    expect(marker).toHaveTextContent(/^1$/);
    expect(screen.queryByRole("button", { name: /^Bharatiya Nyaya/ })).not.toBeInTheDocument(); // closed
    await user.click(marker);
    const opened = card(/^Bharatiya Nyaya Sanhita, Section 103/);
    expect(opened).toHaveAttribute("aria-expanded", "true");
    expect(opened).toHaveFocus();
    expect(screen.getByText(/Whoever commits murder/)).toBeVisible();
    await user.click(marker);
    expect(opened).toHaveAttribute("aria-expanded", "true");
  });

  it("gives a source named by two Points one number, and a Point all of its sources", async () => {
    await answered(
      pointed([point("One.", names(bns103)), point("Two.", { citations: [names(article14), names(bns103)].flatMap((n) => n.citations) })]),
    );
    expect(within(paragraph("Two.")).getAllByRole("button").map((m) => m.textContent)).toEqual(["2", "1"]);
  });

  it("shows no Marker on a Point with no source", async () => {
    await answered(pointed([point("Murder is grave.", names(bns103)), point("Speak to a lawyer.")]));
    expect(markers()).toHaveLength(1);
    expect(within(paragraph("Speak to")).queryByRole("button")).not.toBeInTheDocument();
  });

  it("keeps each Point's Marker when a Point's text holds a blank line", async () => {
    await answered(pointed([point("One.\n\nStill one."), point("Two.", names(bns103))]));
    expect(markers()).toHaveLength(1);
    expect(within(paragraph("Two.")).getByRole("button")).toBe(markers()[0]);
  });

  it("shows no Marker until the text has settled", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} }));
    mockFetch({ ok: true, status: 200, body: pointed([point("Murder is punished with death.", names(bns103))]) });
    await ask();
    await screen.findByText("From statute text");
    expect(markers()).toHaveLength(0);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(markers()).toHaveLength(1);
  });

  it.each([
    ["without points", undefined],
    ["with an empty list of them", []],
  ])("shows an answer %s as before", async (_, points) => {
    await answered({ ...base, points });
    await unfold();
    expect(markers()).toHaveLength(0);
    // No number beside the source either.
    expect(card(/^Constitution of India/).textContent).toMatch(/^Constitution of India/);
  });

  it("shows no Marker for a source that is not on the page", async () => {
    await answered(
      pointed([
        point("One.", { citations: [{ act: "Indian Contract Act", number: "74" }], web: ["https://gone.example"] }),
        point("Two.", names(bns103)),
      ]),
    );
    // It takes no number, on the page or in the copied text.
    expect(labels(markers())).toEqual(["Source 1: Bharatiya Nyaya Sanhita, Section 103"]);
  });

  it("opens the card when the Point's number differs in case", async () => {
    const user = await answered(
      pointed([point("See it.", names({ ...bns103, number: "103a" }))], { citations: [{ ...bns103, number: "103A" }] }),
    );
    await user.click(markers()[0]);
    expect(card(/^Bharatiya Nyaya Sanhita, Section 103A/)).toHaveFocus();
  });

  it("keeps Provision names in the text as links beside the Markers", async () => {
    const user = await answered(pointed([point("Murder is punished under BNS 103.", names(bns103))]));
    expect(markers()).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "BNS 103" }));
    expect(card(/^Bharatiya Nyaya Sanhita, Section 103/)).toHaveFocus();
  });

  it("opens the second answer's own source when both answers have a [1]", async () => {
    const first = pointed([point("First.", names(bns103))]);
    const second = pointed([point("Second.", names(bns103))]);
    stubFetch(
      vi.fn().mockResolvedValue(json([{ query: "One?", response: first }, { query: "Two?", response: second }])),
    );
    open("/ask/abc");
    const answers = await screen.findAllByRole("region", { name: "Answer" });
    const button = (i: number) => within(answers[i]).getByRole("button", { name: /^Sources:/ });
    await userEvent.click(within(answers[1]).getByRole("button", { name: /^Source 1/ }));
    expect(card(/^Bharatiya Nyaya Sanhita, Section 103/)).toHaveFocus();
    expect(panel()).toHaveTextContent("Two?"); // whose [1] it is
    expect(button(0)).toHaveAttribute("aria-expanded", "false");
    expect(button(1)).toHaveAttribute("aria-expanded", "true");
    // The first answer's takes its place.
    await userEvent.click(within(answers[0]).getByRole("button", { name: /^Source 1/ }));
    expect(screen.getAllByRole("complementary", { name: "Sources" })).toHaveLength(1);
    expect(panel()).toHaveTextContent("One?");
    expect(button(1)).toHaveAttribute("aria-expanded", "false");
  });

  it("marks the source being read, in the answer and beside the source", async () => {
    const user = await answered(
      pointed([point("Murder.", names(bns103)), point("Equality.", names(article14)), point("Again.", names(bns103))]),
    );
    const current = () => markers().filter((m) => m.hasAttribute("aria-current")).map((m) => m.textContent);
    expect(current()).toEqual([]);
    await user.click(markers()[0]);
    expect(current()).toEqual(["1", "1"]);
    await user.click(markers()[1]);
    expect(current()).toEqual(["2"]);
    await user.keyboard("{Escape}");
    expect(current()).toEqual([]);
  });

  it.each([
    ["Close", (user: ReturnType<typeof userEvent.setup>) => user.click(screen.getByRole("button", { name: "Close sources" }))],
    ["Escape", (user: ReturnType<typeof userEvent.setup>) => user.keyboard("{Escape}")],
  ])("goes back to what was pressed on %s", async (_, close) => {
    const user = await answered(pointed([point("Murder is under BNS 103.", names(bns103)), point("Again.", names(bns103))]));
    for (const pressed of [markers()[1], screen.getByRole("button", { name: "BNS 103" }), sourcesButton()!]) {
      await user.click(pressed);
      expect(panel()).toContainElement(document.activeElement as HTMLElement);
      await close(user);
      expect(panel()).not.toBeInTheDocument();
      expect(pressed).toHaveFocus();
    }
  });

  it("brings what was pressed back into view, when the conversation was scrolled away from it", async () => {
    const user = await answered(pointed([point("Murder.", names(bns103))]));
    await user.click(markers()[0]);
    const view = paragraph("Murder.").closest<HTMLElement>(".scroll-area")!;
    const rect = (top: number, height: number) => () => new DOMRect(0, top, 300, height);
    view.getBoundingClientRect = rect(100, 600);
    paragraph("Murder.").getBoundingClientRect = rect(-400, 50);
    view.scrollTop = 900;
    await user.keyboard("{Escape}");
    expect(view.scrollTop).toBe(384); // its top 16px below the top of the view
    expect(markers()[0]).toHaveFocus();
  });

  it("names the Query the sources belong to while another is being answered", async () => {
    const user = await answered(pointed([point("Murder.", names(bns103))]));
    stubFetch(vi.fn(() => new Promise(() => {})));
    await send(user, "And theft?");
    await user.click(markers()[0]);
    expect(panel()).toHaveTextContent(Q);
  });

  it("closes the sources from the button that opened them", async () => {
    const user = await answered(pointed([point("Murder.", names(bns103))]));
    await user.click(sourcesButton()!);
    expect(sourcesButton()).toHaveAttribute("aria-expanded", "true");
    await user.click(sourcesButton()!);
    expect(panel()).not.toBeInTheDocument();
    expect(sourcesButton()).toHaveAttribute("aria-expanded", "false");
  });

  it("puts an answer's sources away when the next Query is asked", async () => {
    const user = await answered(pointed([point("Murder.", names(bns103))]));
    await user.click(markers()[0]);
    stubFetch(vi.fn(() => new Promise(() => {})));
    await send(user, "And theft?");
    expect(panel()).not.toBeInTheDocument();
  });

  it("leaves the reader where they were when the screen is shown again", async () => {
    const response = pointed([point("Murder.", names(bns103))]);
    stubFetch(vi.fn().mockResolvedValue(json([{ query: "One?", response }])));
    visit("/ask/abc");
    const view = (mode: "visible" | "hidden") => (
      <Activity mode={mode}>
        <AskView />
      </Activity>
    );
    const { rerender } = render(view("visible"));
    await userEvent.click(await screen.findByRole("button", { name: /^Source 1/ }));
    box().focus();
    vi.mocked(Element.prototype.scrollIntoView).mockClear();
    await act(async () => rerender(view("hidden")));
    await act(async () => rerender(view("visible")));
    expect(panel()).toBeInTheDocument();
    expect(card(/^Bharatiya Nyaya Sanhita, Section 103/)).not.toHaveFocus();
    expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled();
  });

  it("shows Markers in a Hindi answer", async () => {
    await answered(pointed([point("हत्या की सज़ा BNS 103 में है।", names(bns103))], { answer_language: "hi" }));
    const marker = screen.getByRole("button", { name: "स्रोत 1: Bharatiya Nyaya Sanhita, Section 103" });
    expect(marker).toHaveTextContent(/^1$/);
    expect(marker.closest("[lang]")).toHaveAttribute("lang", "hi");
  });

  it("moves to a web source's entry in the list without leaving the page", async () => {
    const user = await answered(
      pointed([point("Bail is common.", { web: [web.url] })], { trust_label: "fallback", citations: [], fallback_sources: [web] }),
    );
    const before = window.location.href;
    await user.click(screen.getByRole("button", { name: "Source 1: Bail in India" }));
    expect(screen.getByRole("link", { name: "Bail in India" })).toHaveFocus();
    expect(window.location.href).toBe(before);
  });

  it("draws a Provision's number in violet, and a web source's not", async () => {
    await answered(pointed([point("Murder is grave.", { ...names(bns103), web: [web.url] })], { fallback_sources: [web] }));
    await unfold();
    const [provision, site] = markers();
    expect(within(provision).getByText("1")).toHaveClass("text-stamp");
    expect(within(site).getByText("2")).not.toHaveClass("text-stamp");
    // The numbers beside the sources match.
    expect(within(card(/^Bharatiya Nyaya/)).getByText("1")).toHaveClass("text-stamp");
    const entry = screen.getByRole("link", { name: web.title }).closest("li")!;
    expect(within(entry).getByText("2")).not.toHaveClass("text-stamp");
  });

  it("lists a source no Point names last, without a number", async () => {
    const unused = { title: "Not used", url: "https://example.org/other", snippet: "" };
    await answered(
      pointed([point("Murder is grave.", { ...names(bns103), web: [web.url] })], { fallback_sources: [unused, web] }),
    );
    await unfold();
    const cards = screen.getAllByRole("button", { name: /^(Constitution|Bharatiya)/ });
    expect(cards[0]).toHaveTextContent(/^1Bharatiya/);
    expect(cards[1]).toHaveTextContent(/^Constitution/);
    const entries = screen.getAllByRole("link", { name: /^(Bail in India|Not used)$/ }).map((l) => l.closest("li")!);
    expect(entries[0]).toHaveTextContent(/^2Bail in India/);
    expect(entries[1]).toHaveTextContent(/^Not used/);
  });

  it("dates the repeal of an old code but not of an Article of the Constitution", async () => {
    const repealed = { ...article14, status: "repealed" };
    await answered({
      ...base,
      citations: [
        { ...repealed, act: "Indian Penal Code", number: "302" },
        { ...repealed, number: "31" },
      ],
    });
    await unfold();
    const notes = screen.getAllByRole("note").map((n) => n.textContent);
    expect(notes).toContain("This Provision was repealed on 1 July 2024.");
    expect(notes).toContain("This Provision has been repealed.");
  });
});

describe("a Hindi Query", () => {
  const HI = "क्या मकान मालिक जमा राशि रोक सकता है?";
  const law = { ...base.citations[0], act: "Bharatiya Nyaya Sanhita", chapter: "Chapter VI" };
  const hindi = {
    ...base,
    answer: "IPC 302 की जगह BNS 103 है।",
    answer_language: "hi",
    trust_label: "corpus_and_fallback",
    citations: [
      { ...law, number: "103", supersedes: "Indian Penal Code 302" },
      { ...law, act: "Indian Penal Code", number: "302", status: "repealed", superseded_by: "Bharatiya Nyaya Sanhita 103" },
      { ...law, act: "Model Tenancy Act", number: "11", status: "model" },
    ],
    fallback_sources: [
      { title: "Rent law explained", url: "https://example.com/a", snippet: "" },
      { title: "किराया कानून", url: "https://example.org/b", snippet: "" },
    ],
  };
  // Every text and accessible name in `root` that is said to be Hindi but has Latin letters, less
  // the names that have no Hindi form and the site beside a web source.
  function english(root: HTMLElement): string[] {
    const found: string[] = [];
    const check = (el: Element, text: string | null) => {
      if (el.closest("[lang]")?.getAttribute("lang") !== "hi") return;
      if (/[a-z]/i.test((text ?? "").replace(/LegalLens|BNS|IPC|example\.(com|org)/g, ""))) found.push(text!);
    };
    const texts = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (texts.nextNode()) check(texts.currentNode.parentElement!, texts.currentNode.nodeValue);
    root.querySelectorAll("[title]").forEach((el) => check(el, el.getAttribute("title")));
    root.querySelectorAll("[aria-label]").forEach((el) =>
      // A source is named as it is in the Corpus or on the web.
      check(el, el.getAttribute("aria-label")!.replace(/: .*$/, "")),
    );
    return found;
  }

  it("has everything about its answer said in Hindi", async () => {
    mockFetch({ ok: true, status: 200, body: hindi });
    openAsking(HI);
    const section = await screen.findByRole("region", { name: "उत्तर" });
    expect(section).toHaveTextContent("कानून के पाठ और वेब स्रोतों से");
    expect(section).toHaveTextContent("कानून के पाठ में 3 प्रावधान मिले। इस उत्तर को जाँचने के लिए उन्हें पढ़ें।");
    expect(section).toHaveTextContent("केवल जानकारी के लिए, कानूनी सलाह नहीं।");
    await userEvent.click(within(section).getByRole("button", { name: /^स्रोत: 3 उद्धरण, 2 वेब स्रोत\s*\(1 निरस्त\)$/ }));
    const sources = screen.getByRole("complementary", { name: "स्रोत" });
    for (const card of within(sources).getAllByRole("button", { expanded: false })) await userEvent.click(card);
    expect(sources).toHaveTextContent("कानून का पाठ अंग्रेज़ी में है।");
    expect(sources).toHaveTextContent("यह प्रावधान 1 जुलाई 2024 को निरस्त किया गया था। मौजूदा कानून: Bharatiya Nyaya Sanhita, Section 103।");
    expect(sources).toHaveTextContent("इसने Indian Penal Code, Section 302 की जगह ली है, जो 1 जुलाई 2024 को निरस्त हुआ।");
    expect(sources).toHaveTextContent("यह एक मॉडल अधिनियम है");
    expect(screen.getByRole("status", { name: "उत्तर की सूचना" })).toHaveTextContent("आपका उत्तर तैयार है।");
    expect(english(section)).toEqual([]);
    expect(english(sources)).toEqual([]);
  });

  it("has its Stages announced in Hindi", async () => {
    stubFetch(vi.fn(() => new Promise(() => {})));
    openAsking(HI);
    const stages = await screen.findByRole("status", { name: "प्रगति" });
    expect(stages).toHaveTextContent("शुरू हो रहा है…");
    expect(english(stages)).toEqual([]);
  });

  it("is refused in Hindi", async () => {
    mockFetch({
      ok: true,
      status: 200,
      body: {
        ...base,
        response_type: "refusal",
        refusal_reason: "यह निजी फैसला है।",
        suggested_reformulation: "किरायेदार के क्या अधिकार हैं?",
        answer: "",
        answer_language: "hi",
        citations: [],
      },
    });
    openAsking(HI);
    const refusal = await screen.findByRole("status", { name: "उत्तर नहीं दिया गया" });
    expect(within(refusal).getByRole("heading")).toHaveTextContent("LegalLens इस प्रश्न में मदद नहीं कर सकता");
    expect(within(refusal).getByRole("button", { name: "इसकी जगह यह पूछें" })).toBeInTheDocument();
    expect(english(refusal)).toEqual([]);
  });

  it("is told in Hindi why it was not answered", async () => {
    stubFetch(
      vi.fn().mockResolvedValue({ ok: false, status: 429, headers: new Headers({ "Retry-After": "19800" }) }),
    );
    openAsking(HI);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("कृपया 5 घंटे 30 मिनट बाद फिर से कोशिश करें।");
    expect(within(alert).getByRole("button", { name: "फिर से कोशिश करें" })).toBeInTheDocument();
    expect(english(alert)).toEqual([]);
  });

  it("is told in Hindi that the session has ended", async () => {
    session.isSignedIn = false;
    mockFetch({ ok: false, status: 401 });
    openAsking(HI);
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByRole("button", { name: "फिर से साइन इन करें" })).toBeInTheDocument();
    expect(english(alert)).toEqual([]);
  });

  it("leaves an English answer beside it in English, and its sources too", async () => {
    stubFetch(vi.fn().mockResolvedValue(json([{ query: Q, response: base }, { query: HI, response: hindi }])));
    open("/ask/abc");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Sources: 1 Citation" }));
    expect(screen.getByRole("complementary", { name: "Sources" })).not.toHaveTextContent("कानून का पाठ");
    await user.click(screen.getByRole("button", { name: /^स्रोत:/ }));
    expect(screen.getByRole("complementary", { name: "स्रोत" })).toBeInTheDocument();
    expect(screen.queryByRole("complementary", { name: "Sources" })).not.toBeInTheDocument();
  });
});
