import { afterEach, describe, expect, it, vi } from "vitest";
import type { AskResponse } from "./ask-types";
import { failureMessage, lawConversationRequests, type AskHandlers } from "./law-conversation-requests";

const fetched = vi.fn<(url: string, init: RequestInit) => Promise<Response>>();
vi.stubGlobal("fetch", fetched);
afterEach(() => void fetched.mockReset());

const respond = (status: number, body?: unknown, headers?: HeadersInit) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers });

const enc = new TextEncoder();
const frame = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;

// A stream the test ends, or breaks, by hand.
function heldStream(...frames: string[]) {
  let ctrl!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (ctrl = c) });
  const push = (text: string) => ctrl.enqueue(enc.encode(text));
  frames.forEach(push);
  return { res: new Response(body), push, close: () => ctrl.close(), drop: () => ctrl.error(new TypeError("dropped")) };
}

function stream(...frames: string[]) {
  const held = heldStream(...frames);
  held.close();
  return held.res;
}

// The method, path and Authorization header of each request made.
const sent = () =>
  fetched.mock.calls.map(([url, init]) => [
    init.method ?? "GET",
    new URL(url).pathname,
    new Headers(init.headers).get("Authorization"),
  ]);

// Clerk, holding `first`, and handing out `fresh` when told not to use what it holds.
const tokens = (first: string | null, fresh: string | null = first) =>
  vi.fn(async (options?: { skipCache?: boolean }) => (options?.skipCache ? fresh : first));

const requests = (getToken = tokens("t")) => lawConversationRequests(getToken);
const live = () => new AbortController().signal;

const conversation = { id: "c1", title: "What is bail?" };
const answer = { response_type: "answer", answer: "Release." } as AskResponse;
const stage = { id: "retrieval", label: "Searching the statutes" };

// Handlers that write down what they are told, in order.
function listening(over: Partial<AskHandlers> = {}) {
  const heard: unknown[] = [];
  const handlers: AskHandlers = {
    signal: live(),
    onStage: (s) => void heard.push(["stage", s]),
    onSaved: (c) => void heard.push(["saved", c]),
    onAnswer: (r) => void heard.push(["answer", r]),
    ...over,
  };
  return { heard, handlers };
}

describe("a Law conversation request", () => {
  it("lists the conversations", async () => {
    fetched.mockResolvedValue(respond(200, [conversation]));
    expect(await requests().list(live())).toEqual({ ok: true, value: [conversation] });
    expect(sent()).toEqual([["GET", "/ask/conversations", "Bearer t"]]);
  });

  it("sends the token, and reads and deletes at the conversation's address", async () => {
    const turns = [{ query: "What is bail?", response: answer }];
    fetched.mockResolvedValueOnce(respond(200, turns)).mockResolvedValueOnce(respond(204));
    expect(await requests().load("a b", live())).toEqual({ ok: true, value: turns });
    expect(await requests().remove("a b")).toBeNull();
    expect(sent()).toEqual([
      ["GET", "/ask/conversations/a%20b", "Bearer t"],
      ["DELETE", "/ask/conversations/a%20b", "Bearer t"],
    ]);
  });

  it("sends no Authorization header without a token", async () => {
    fetched.mockResolvedValue(respond(200, []));
    await requests(tokens(null)).list(live());
    expect(sent()).toEqual([["GET", "/ask/conversations", null]]);
  });

  it("sends once more with a fresh token when the first is refused", async () => {
    fetched.mockResolvedValueOnce(respond(401)).mockResolvedValueOnce(respond(200, []));
    expect(await requests(tokens("old", "new")).list(live())).toEqual({ ok: true, value: [] });
    expect(sent().map(([, , authorization]) => authorization)).toEqual(["Bearer old", "Bearer new"]);
  });

  it.each([null, "old"])("does not send again without a different token (%s)", async (fresh) => {
    fetched.mockResolvedValue(respond(401));
    const result = await requests(tokens("old", fresh)).list(live());
    expect(result).toEqual({ ok: false, failure: { kind: "session" } });
    expect(fetched).toHaveBeenCalledTimes(1);
  });

  it("calls it the session when no fresh token can be had", async () => {
    fetched.mockResolvedValue(respond(401));
    const getToken = tokens("old");
    getToken.mockResolvedValueOnce("old").mockRejectedValueOnce(new Error("signed out"));
    expect(await requests(getToken).remove("a")).toEqual({ kind: "session" });
    expect(fetched).toHaveBeenCalledTimes(1);
  });

  it("gives up after a second refusal", async () => {
    fetched.mockImplementation(async () => respond(401));
    expect(await requests(tokens("old", "new")).remove("a")).toEqual({ kind: "session" });
    expect(fetched).toHaveBeenCalledTimes(2);
  });

  it.each([
    [404, undefined, { kind: "gone" }],
    [429, { "Retry-After": "90" }, { kind: "busy", retryAfter: 90 }],
    [429, undefined, { kind: "busy", retryAfter: null }],
    [422, undefined, { kind: "invalid" }],
    [500, undefined, { kind: "unavailable" }],
    [503, undefined, { kind: "unavailable" }],
    [418, undefined, { kind: "other" }],
  ])("names each failure (%i, %o)", async (status, headers, failure) => {
    fetched.mockResolvedValue(respond(status, undefined, headers));
    expect(await requests().load("a", live())).toEqual({ ok: false, failure });
  });

  it("calls a service that does not answer unreachable", async () => {
    fetched.mockRejectedValue(new TypeError("offline"));
    expect(await requests().load("a", live())).toEqual({ ok: false, failure: { kind: "unreachable" } });
  });

  it("calls a reply cut short unreachable", async () => {
    fetched.mockResolvedValue(new Response("[{"));
    expect(await requests().list(live())).toEqual({ ok: false, failure: { kind: "unreachable" } });
  });

  it("counts a conversation already gone as deleted", async () => {
    fetched.mockResolvedValue(respond(404));
    expect(await requests().remove("a")).toBeNull();
  });
});

describe("asking", () => {
  it("sends the Query, and the conversation it continues", async () => {
    fetched.mockImplementation(async () => stream(frame("answer", answer)));
    await requests().ask("What is bail?", listening().handlers);
    await requests().ask("And for a minor?", listening({ conversationId: "c1" }).handlers);
    expect(sent()[0]).toEqual(["POST", "/ask/stream", "Bearer t"]);
    expect(new Headers(fetched.mock.calls[0][1].headers).get("Content-Type")).toBe("application/json");
    expect(fetched.mock.calls.map(([, init]) => JSON.parse(init.body as string))).toEqual([
      { query: "What is bail?" },
      { query: "And for a minor?", conversation_id: "c1" },
    ]);
  });

  it("asks the same again with a fresh token when the first is refused", async () => {
    fetched.mockResolvedValueOnce(respond(401)).mockResolvedValueOnce(stream(frame("answer", answer)));
    const { heard, handlers } = listening();
    expect(await requests(tokens("old", "new")).ask("What is bail?", handlers)).toBeNull();
    expect(heard).toEqual([["answer", answer]]);
    expect(fetched.mock.calls[1][1].body).toBe(fetched.mock.calls[0][1].body);
  });

  it("reports Stages, then the conversation, then the answer", async () => {
    fetched.mockResolvedValue(
      stream(frame("stage", stage), frame("conversation", conversation), frame("answer", answer)),
    );
    const { heard, handlers } = listening();
    expect(await requests().ask("What is bail?", handlers)).toBeNull();
    expect(heard).toEqual([
      ["stage", stage],
      ["saved", conversation],
      ["answer", answer],
    ]);
  });

  it("reports the answer before the stream closes", async () => {
    const held = heldStream(frame("answer", answer));
    fetched.mockResolvedValue(held.res);
    const { heard, handlers } = listening();
    const asking = requests().ask("What is bail?", handlers);
    await vi.waitFor(() => expect(heard).toEqual([["answer", answer]]));
    held.close();
    expect(await asking).toBeNull();
  });

  it("keeps the answer when the connection drops after it", async () => {
    const held = heldStream(frame("answer", answer));
    fetched.mockResolvedValue(held.res);
    const { heard, handlers } = listening();
    const asking = requests().ask("What is bail?", handlers);
    await vi.waitFor(() => expect(heard).toHaveLength(1));
    held.drop();
    expect(await asking).toBeNull();
  });

  it("fails as soon as the stream reports an error", async () => {
    fetched.mockResolvedValue(heldStream(frame("stage", stage), frame("error", { stage: "retrieval" })).res);
    expect(await requests().ask("What is bail?", listening().handlers)).toEqual({ kind: "unavailable" });
  });

  it("fails when the stream ends without an answer", async () => {
    fetched.mockResolvedValueOnce(stream(frame("stage", stage)));
    expect(await requests().ask("What is bail?", listening().handlers)).toEqual({ kind: "unreachable" });
    const held = heldStream(frame("stage", stage));
    fetched.mockResolvedValueOnce(held.res);
    const { heard, handlers } = listening();
    const asking = requests().ask("What is bail?", handlers);
    await vi.waitFor(() => expect(heard).toHaveLength(1));
    held.drop();
    expect(await asking).toEqual({ kind: "unreachable" });
  });

  it("calls a reply with no body unreachable", async () => {
    fetched.mockResolvedValue(respond(200));
    expect(await requests().ask("What is bail?", listening().handlers)).toEqual({ kind: "unreachable" });
  });

  it('calls a 404 "gone" only for a named conversation', async () => {
    fetched.mockImplementation(async () => respond(404));
    expect(await requests().ask("What is bail?", listening().handlers)).toEqual({ kind: "other" });
    expect(await requests().ask("What is bail?", listening({ conversationId: "c1" }).handlers)).toEqual({
      kind: "gone",
    });
  });
});

describe("a request its caller has given up", () => {
  it("says nothing more once aborted mid-stream", async () => {
    const held = heldStream(frame("stage", stage));
    fetched.mockResolvedValue(held.res);
    const leaving = new AbortController();
    const { heard, handlers } = listening({ signal: leaving.signal });
    const asking = requests().ask("What is bail?", handlers);
    await vi.waitFor(() => expect(heard).toHaveLength(1));
    leaving.abort();
    held.push(frame("conversation", conversation) + frame("answer", answer));
    held.close();
    expect(await asking).toEqual({ kind: "aborted" });
    expect(heard).toHaveLength(1);
  });

  it("sends nothing more when aborted while the fresh token is awaited", async () => {
    fetched.mockResolvedValue(respond(401));
    const leaving = new AbortController();
    const getToken = vi.fn(async (options?: { skipCache?: boolean }) => {
      if (options?.skipCache) leaving.abort();
      return options?.skipCache ? "new" : "old";
    });
    const { handlers } = listening({ signal: leaving.signal });
    expect(await requests(getToken).ask("What is bail?", handlers)).toEqual({ kind: "aborted" });
    expect(fetched).toHaveBeenCalledTimes(1);
  });

  it("sends nothing when aborted while the first token is awaited", async () => {
    const leaving = new AbortController();
    const getToken = vi.fn(async () => {
      leaving.abort();
      return "t";
    });
    expect(await requests(getToken).list(leaving.signal)).toEqual({ ok: false, failure: { kind: "aborted" } });
    expect(fetched).not.toHaveBeenCalled();
  });

  it("does not hand over a reply that arrives after it", async () => {
    const leaving = new AbortController();
    fetched.mockImplementation(async () => {
      leaving.abort();
      return respond(200, []);
    });
    expect(await requests().load("a", leaving.signal)).toEqual({ ok: false, failure: { kind: "aborted" } });
  });
});

it.each([
  [{ kind: "unreachable" }, "We could not reach the LegalLens service. Check your connection and try again."],
  [{ kind: "busy", retryAfter: 90 }, "You have asked too many questions. Please try again in 2 minutes."],
  [
    { kind: "busy", retryAfter: 30 },
    "You have asked too many questions in a short time. Please wait a minute and try again.",
  ],
  [
    { kind: "busy", retryAfter: null },
    "You have asked too many questions in a short time. Please wait a minute and try again.",
  ],
  [{ kind: "invalid" }, "That question could not be processed. Please check it and try again."],
  [{ kind: "unavailable" }, "The service is unavailable right now. Please try again shortly."],
  [{ kind: "other" }, "Something went wrong. Please try again."],
] as const)("says what went wrong (%o)", (failure, message) => {
  expect(failureMessage(failure)).toBe(message);
});
