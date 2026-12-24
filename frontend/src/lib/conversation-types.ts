import type { AskResponse } from "./ask-types";

// A saved conversation, titled by its first Query. The `conversation` event of an ask stream is
// a ConversationRef.
export type ConversationRef = { id: string; title: string };
export type ConversationSummary = ConversationRef & { created_at: string; updated_at: string };

// One saved Query and its answer.
export type ConversationTurn = { query: string; response: AskResponse };
