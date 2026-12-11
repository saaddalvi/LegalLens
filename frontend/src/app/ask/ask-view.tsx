"use client";

import { useAuth } from "@clerk/nextjs";
import Link from "next/link";
import { useState } from "react";
import Conversation from "../chat/conversation";
import { isModifiedClick } from "../clause-links";
import SiteHeader from "../site-header";
import { DISCLAIMER } from "@/lib/answer-text";
import { errorMessage } from "@/lib/ask-stream";
import { askHref } from "@/lib/corpus";
import { retryAfterSeconds } from "@/lib/daily-cap";
import { conversationHref, NEW_HREF, useOpenConversation } from "./address";

// The longest Query the backend accepts.
const MAX_QUERY = 2000;

const refusedMessage = (res: Response) => errorMessage(res.status, retryAfterSeconds(res));
const turnsPath = (id: string) => `/ask/conversations/${encodeURIComponent(id)}`;
const signInReturnTo = (id: string | undefined, q: string | undefined) =>
  id ? conversationHref(id) : q ? askHref(q) : NEW_HREF;

// Ask, filling the window: one Law conversation, with the question box at its foot.
export default function AskView() {
  const { userId } = useAuth();
  const open = useOpenConversation();
  // Whose conversation is on show. It stays when a session ends, so what is shown stays too.
  const [owner, setOwner] = useState(userId ?? "");
  // Someone else has signed in, and Next may have kept this page: nothing of the last one stays.
  const [session, setSession] = useState(0);
  if (userId && userId !== owner) {
    setOwner(userId);
    if (owner) setSession((n) => n + 1);
  }

  return (
    <>
      <SiteHeader current="ask" compact phoneLinks onCurrent={open.startNew} />
      <main className="flex min-h-0 flex-1 flex-col">
        <div className="shrink-0 border-b border-rule px-4 py-1.5">
          <div className="mx-auto flex w-full max-w-2xl items-center justify-between gap-3">
            <h1 className="condensed min-w-0 truncate text-xl">Ask a question</h1>
            {/* A link, so it can be opened in a new tab; a plain click stays on this page. */}
            <Link
              href={NEW_HREF}
              onClick={(e) => {
                if (isModifiedClick(e)) return;
                e.preventDefault();
                open.startNew();
              }}
              className="flex min-h-11 shrink-0 items-center gap-2 rounded-full border border-ink px-4 text-sm font-semibold hover:bg-ink hover:text-ink-contrast"
            >
              <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.75">
                <path d="M8 3v10M3 8h10" strokeLinecap="round" />
              </svg>
              New question
            </Link>
          </div>
        </div>
        <h2 className="sr-only">Your conversation</h2>
        <Conversation
          key={`${session}-${open.key}`}
          conversationId={open.id ?? undefined}
          initialQuery={open.q}
          focusBoxOnArrival={open.asked}
          asksSuggestion
          maxLength={MAX_QUERY}
          noSourceNotice="LegalLens found no supporting source for that question."
          signInReturnTo={signInReturnTo}
          askPath="/ask/stream"
          turnsPath={turnsPath}
          questionLabel="Ask a question about Indian law"
          refusedMessage={refusedMessage}
          onSaved={({ id }) => open.changeId(id)}
          // There is no list to take it off.
          onMissing={() => {}}
          onGone={() => open.changeId(null)}
          onStartNew={open.startNew}
          empty={() => (
            <div className="my-auto flex flex-col gap-3">
              <p className="condensed text-balance text-3xl">Ask a question about Indian law</p>
              <p lang="hi" className="-mt-1 text-muted">
                आप हिंदी में भी पूछ सकते हैं।
              </p>
              <p role="note" className="measure text-sm text-muted">
                {DISCLAIMER}
              </p>
            </div>
          )}
        />
      </main>
    </>
  );
}
