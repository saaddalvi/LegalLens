"use client";

import Conversation from "../../chat/conversation";
import { errorMessage } from "@/lib/ask-stream";
import { dailyCapMessage, isDailyCap, retryAfterSeconds } from "@/lib/daily-cap";
import type { ConversationRef } from "@/lib/conversation-types";
import { conversationHref } from "./conversation-address";
import type { Starter } from "./starter-questions";

function refusedMessage(res: Response): string {
  if (res.status === 404) return "We could not find that Contract. It may have been deleted.";
  if (res.status === 429 && isDailyCap(res))
    return dailyCapMessage("questions about Contracts", "You can ask again", retryAfterSeconds(res));
  return errorMessage(res.status);
}

// The question, with a Clause's heading in the serif the Contract's own words are set in.
function StarterText({ starter: { query, heading } }: { starter: Starter }) {
  if (!heading) return query;
  const at = query.indexOf(`(${heading})`) + 1;
  return (
    <>
      {query.slice(0, at)}
      <span className="font-serif">{heading}</span>
      {query.slice(at + heading.length)}
    </>
  );
}

// One Contract conversation. While it is empty it offers questions to start with and the way to
// the Contract brief.
export default function ContractConversation({
  contractId,
  conversationId,
  starters = [],
  flaggedCount,
  onReadBrief,
  onSaved,
  onMissing,
  onGone,
  onStartNew,
}: {
  contractId: string;
  // Read once, on arrival: a conversation that gets its id here is not loaded again.
  conversationId?: string;
  // Offered while the conversation is empty.
  starters?: Starter[];
  // How many Clauses the Contract brief flags, and the way to read it, offered there too.
  flaggedCount?: number;
  onReadBrief?: () => void;
  // A Query was answered and saved to this conversation.
  onSaved: (conversation: ConversationRef) => void;
  // The conversation to be loaded is no longer there.
  onMissing: (conversationId: string) => void;
  // A Query found this conversation gone; it carries on as a new one.
  onGone: (conversationId: string) => void;
  onStartNew: () => void;
}) {
  return (
    <Conversation
      conversationId={conversationId}
      askPath={`/contracts/${encodeURIComponent(contractId)}/ask/stream`}
      turnsPath={(id) => conversationHref(contractId, id)}
      questionLabel="Ask a question about this Contract"
      refusedMessage={refusedMessage}
      onSaved={onSaved}
      onMissing={onMissing}
      onGone={onGone}
      onStartNew={onStartNew}
      empty={({ ask, focusBox }) => (
        <div className="my-auto flex flex-col gap-4">
          <p className="condensed text-balance text-3xl">What do you want to know about this Contract?</p>
          <p className="measure text-muted">
            Your first question starts a new conversation, answered without your other conversations.
          </p>
          {starters.length > 0 && (
            <ul aria-label="Questions to start with" className="flex flex-col items-start gap-2">
              {starters.map((s) => (
                <li key={s.query}>
                  <button
                    type="button"
                    lang="en"
                    onClick={() => ask(s.query)}
                    className="min-h-11 break-words rounded-3xl border border-rule px-4 py-2 text-left hover:border-ink hover:bg-ledger"
                  >
                    <StarterText starter={s} />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap items-center gap-x-5">
            {onReadBrief && (
              <button type="button" onClick={onReadBrief} className="min-h-11 text-left underline underline-offset-4">
                {flaggedCount
                  ? `Read the Contract brief (${flaggedCount} Flagged ${flaggedCount === 1 ? "clause" : "clauses"})`
                  : "Read the Contract brief"}
              </button>
            )}
            <button
              type="button"
              lang="hi"
              onClick={focusBox}
              className="min-h-11 text-left underline decoration-rule underline-offset-4 hover:decoration-ink"
            >
              इस Contract के बारे में हिंदी में भी पूछ सकते हैं
            </button>
          </div>
        </div>
      )}
    />
  );
}
