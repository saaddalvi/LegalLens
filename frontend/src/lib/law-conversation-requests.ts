// Every request about the user's Law conversations: where it goes, the token it carries, and what
// came of it. The screens decide only what to show for each outcome.
import { API_URL } from "./api-url";
import type { AskResponse, Stage } from "./ask-types";
import type { ConversationRef, ConversationTurn } from "./conversation-types";
import { retryAfterSeconds, waitText } from "./retry-after";
import { readEvents } from "./sse";

// Clerk's getToken.
export type GetToken = (options?: { skipCache?: boolean }) => Promise<string | null>;

export type Failure =
  | { kind: "session" } // the token was refused, and there is no other to try
  | { kind: "gone" } // the conversation named is not there
  | { kind: "busy"; retryAfter: number | null } // too many Queries; the seconds to wait, if told
  | { kind: "invalid" } // the Query cannot be processed
  | { kind: "unavailable" } // the service failed
  | { kind: "unreachable" } // no reply, or one cut short
  | { kind: "other" }
  | { kind: "aborted" }; // the caller gave it up, so there is nothing to show

export type Result<T> = { ok: true; value: T } | { ok: false; failure: Failure };

export type AskHandlers = {
  // The conversation the Query continues. Without one it starts another.
  conversationId?: string;
  signal: AbortSignal;
  onStage: (stage: Stage) => void;
  // The Query and its answer were saved to this conversation. Comes before the answer.
  onSaved: (conversation: ConversationRef) => void;
  onAnswer: (response: AskResponse) => void;
};

export type LawConversationRequests = {
  list(signal: AbortSignal): Promise<Result<ConversationRef[]>>;
  load(id: string, signal: AbortSignal): Promise<Result<ConversationTurn[]>>;
  // Resolves to null once answered.
  ask(query: string, handlers: AskHandlers): Promise<Failure | null>;
  // Resolves to null once the conversation is gone, whoever deleted it.
  remove(id: string): Promise<Failure | null>;
};

type Sent = {
  method?: string;
  headers?: Record<string, string>;
  body?: string;
  signal?: AbortSignal;
  // Whether the request names a conversation, which a 404 then says is not there.
  named: boolean;
};

const pathOf = (id: string) => `/ask/conversations/${encodeURIComponent(id)}`;

function failureOf(res: Response, named: boolean): Failure {
  if (res.status === 401) return { kind: "session" };
  if (res.status === 404 && named) return { kind: "gone" };
  if (res.status === 429) return { kind: "busy", retryAfter: retryAfterSeconds(res) };
  if (res.status === 422) return { kind: "invalid" };
  if (res.status >= 500) return { kind: "unavailable" };
  return { kind: "other" };
}

export function lawConversationRequests(getToken: GetToken): LawConversationRequests {
  // Sends a request, and hands a reply that went well to `read`. A refused token is replaced and
  // the request sent once more, which is safe for a Query too: the service checks the token before
  // it counts the request or does any work.
  async function send<T>(
    path: string,
    { named, ...init }: Sent,
    read: (res: Response) => Promise<Result<T>>,
  ): Promise<Result<T>> {
    const { signal } = init;
    const attempt = (token: string | null) => {
      signal?.throwIfAborted();
      const headers = { ...init.headers };
      if (token) headers.Authorization = `Bearer ${token}`;
      return fetch(`${API_URL}${path}`, { ...init, headers });
    };
    let result: Result<T>;
    try {
      const token = await getToken();
      let res = await attempt(token);
      if (res.status === 401) {
        // Clerk may have no other token to give, or fail to get one.
        const fresh = await getToken({ skipCache: true }).catch(() => null);
        if (fresh && fresh !== token) res = await attempt(fresh);
      }
      result = res.ok ? await read(res) : { ok: false, failure: failureOf(res, named) };
    } catch {
      result = { ok: false, failure: { kind: "unreachable" } };
    }
    return signal?.aborted ? { ok: false, failure: { kind: "aborted" } } : result;
  }

  async function json<T>(res: Response): Promise<Result<T>> {
    return { ok: true, value: (await res.json()) as T };
  }

  return {
    list: (signal) => send("/ask/conversations", { signal, named: false }, json<ConversationRef[]>),

    load: (id, signal) => send(pathOf(id), { signal, named: true }, json<ConversationTurn[]>),

    async ask(query, { conversationId, signal, onStage, onSaved, onAnswer }) {
      const result = await send(
        "/ask/stream",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query, conversation_id: conversationId }),
          signal,
          named: conversationId !== undefined,
        },
        async (res) => {
          // How it stands if the stream ends here, whether it is closed or cut off.
          let end: Result<null> = { ok: false, failure: { kind: "unreachable" } };
          if (!res.body) return end;
          try {
            await readEvents(res.body, (name, data) => {
              signal.throwIfAborted();
              if (name === "stage") onStage(data as Stage);
              else if (name === "conversation") onSaved(data as ConversationRef);
              else if (name === "answer") {
                onAnswer(data as AskResponse);
                end = { ok: true, value: null };
              } else if (name === "error") {
                end = { ok: false, failure: { kind: "unavailable" } };
                throw new Error("the service could not answer"); // nothing more to wait for
              }
            });
          } catch {
            // `end` says what the stream had come to.
          }
          return end;
        },
      );
      return result.ok ? null : result.failure;
    },

    async remove(id) {
      const deleted = async (): Promise<Result<null>> => ({ ok: true, value: null });
      const result = await send(pathOf(id), { method: "DELETE", named: true }, deleted);
      return result.ok || result.failure.kind === "gone" ? null : result.failure;
    },
  };
}

// What to tell the reader. The outcomes left out need words of their own.
export function failureMessage(
  failure: Exclude<Failure, { kind: "session" | "gone" | "aborted" }>,
): string {
  switch (failure.kind) {
    case "unreachable":
      return "We could not reach the LegalLens service. Check your connection and try again.";
    case "busy":
      return failure.retryAfter !== null && failure.retryAfter > 60
        ? `You have asked too many questions. Please try again in ${waitText(failure.retryAfter)}.`
        : "You have asked too many questions in a short time. Please wait a minute and try again.";
    case "invalid":
      return "That question could not be processed. Please check it and try again.";
    case "unavailable":
      return "The service is unavailable right now. Please try again shortly.";
    case "other":
      return "Something went wrong. Please try again.";
  }
}
