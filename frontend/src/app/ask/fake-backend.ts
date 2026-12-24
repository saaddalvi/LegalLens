// For tests: an /ask backend holding Law conversations in memory, newest first, as the real one
// lists them.
import { vi } from "vitest";
import type { ConversationRef } from "@/lib/conversation-types";

// `turns` are pairs of a Query and its answer's text.
export type LawConversation = { id: string; turns: string[][] };

const response = (answer: string) => ({
  response_type: "answer",
  refusal_reason: null,
  suggested_reformulation: null,
  answer,
  answer_language: "en",
  trust_label: "corpus",
  citations: [],
  fallback_sources: [],
});

const enc = new TextEncoder();
const frame = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;

// An SSE response whose frames the test pushes by hand.
function controlled() {
  let ctrl!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (ctrl = c) });
  return {
    res: new Response(body),
    push: (name: string, data: unknown) => ctrl.enqueue(enc.encode(frame(name, data))),
    close: () => ctrl.close(),
  };
}

const json = (body: unknown) => new Response(JSON.stringify(body));
const notFound = () => new Response(null, { status: 404 });

// A Query is answered at once with "Answer to: <query>", unless `hold` has queued a stream for
// the test to finish. `alsoListed` are on the list but already deleted.
export function fakeBackend(newestFirst: LawConversation[] = [], { alsoListed = [] as ConversationRef[] } = {}) {
  let conversations = newestFirst.map((c) => ({ ...c, turns: [...c.turns] }));
  let ghosts = alsoListed;
  let listFails = false;
  let started = 0;
  const held: ReturnType<typeof controlled>[] = [];
  const asks: RequestInit[] = [];
  const deleted: string[] = [];

  // Saves a Query and its answer, and returns the frames that say so.
  function save(query: string, conversationId?: string) {
    const target = conversations.find((c) => c.id === conversationId) ?? { id: `new-${++started}`, turns: [] };
    const answer = `Answer to: ${query}`;
    target.turns.push([query, answer]);
    conversations = [target, ...conversations.filter((c) => c !== target)];
    return {
      conversation: { id: target.id, title: target.turns[0][0] },
      answer: response(answer),
    };
  }

  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const path = new URL(url).pathname;
      if (path.endsWith("/ask/stream")) {
        asks.push(init);
        const queued = held.shift();
        if (queued) return queued.res;
        const { query, conversation_id } = JSON.parse(init.body as string);
        const saved = save(query, conversation_id);
        return new Response(frame("conversation", saved.conversation) + frame("answer", saved.answer));
      }
      if (path.endsWith("/ask/conversations")) {
        if (listFails) return new Response(null, { status: 503 });
        return json([...ghosts, ...conversations.map((c) => ({ id: c.id, title: c.turns[0][0] }))]);
      }
      const id = path.split("/").pop();
      const found = conversations.find((c) => c.id === id);
      if (init.method === "DELETE") {
        deleted.push(path);
        conversations = conversations.filter((c) => c.id !== id);
        return new Response(null, { status: found ? 204 : 404 });
      }
      if (!found) {
        ghosts = ghosts.filter((c) => c.id !== id);
        return notFound();
      }
      return json(found.turns.map(([query, answer]) => ({ query, response: response(answer) })));
    }),
  );

  return {
    // The Queries sent, as the requests made.
    asks: () => asks,
    // The paths sent DELETE.
    deleted: () => deleted,
    failList: (fails: boolean) => void (listFails = fails),
    // The next Query waits until `finish` is called with it, which starts a new conversation.
    hold() {
      const stream = controlled();
      held.push(stream);
      return {
        finish(query: string) {
          const saved = save(query);
          stream.push("conversation", saved.conversation);
          stream.push("answer", saved.answer);
          stream.close();
        },
      };
    },
  };
}
