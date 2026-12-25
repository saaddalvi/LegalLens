import type { AskResponse } from "./ask-types";

// A saved conversation, titled by its first Query. The `conversation` event of an ask stream is
// a ConversationRef.
export type ConversationRef = { id: string; title: string };

// One saved Query and its answer.
export type ConversationTurn = { query: string; response: AskResponse };
