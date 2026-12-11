"use client";

import { useAuth } from "@clerk/nextjs";
import { useState } from "react";
import { flushSync } from "react-dom";
import Conversation from "../chat/conversation";
import ConversationList from "../chat/conversation-list";
import Sidebar, { MenuButton, useSidebar } from "../chat/sidebar";
import SiteHeader from "../site-header";
import { DISCLAIMER } from "@/lib/answer-text";
import { errorMessage } from "@/lib/ask-stream";
import { askHref } from "@/lib/corpus";
import { retryAfterSeconds } from "@/lib/daily-cap";
import { conversationHref, NEW_HREF, useOpenConversation } from "./address";
import { useLawConversations } from "./law-conversations";

// The longest Query the backend accepts.
const MAX_QUERY = 2000;

const refusedMessage = (res: Response) => errorMessage(res.status, retryAfterSeconds(res));
// A saved conversation under the API's address: read and deleted there.
const apiPath = (id: string) => `/ask/conversations/${encodeURIComponent(id)}`;
const signInReturnTo = (id: string | undefined, q: string | undefined) =>
  id ? conversationHref(id) : q ? askHref(q) : NEW_HREF;

// Ask, filling the window: the user's Law conversations at the side, and one of them in front,
// with the question box at its foot.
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

  const conversations = useLawConversations(owner);
  const menu = useSidebar();

  // The drawer closes first: what it covers cannot take the focus until then.
  function startNew() {
    flushSync(menu.dismiss);
    open.startNew();
  }

  function show(conversationId: string) {
    flushSync(menu.dismiss);
    open.show(conversationId);
    document.getElementById("conversation")?.focus({ preventScroll: true });
  }

  function deleted(conversationId: string) {
    conversations.remove(conversationId);
    open.drop(conversationId);
  }

  return (
    <>
      <SiteHeader current="ask" compact onCurrent={startNew} />
      <div className="flex min-h-0 flex-1">
        <Sidebar menu={menu} label="Your conversations" omit="ask">
          <ConversationList
            // Nothing of the last user's, such as a half-confirmed delete, stays.
            key={session}
            startLabel="New question"
            newHref={NEW_HREF}
            hrefOf={conversationHref}
            apiPathOf={apiPath}
            conversations={conversations.list ?? []}
            emptyNote={conversations.list ? "Your conversations are saved here." : undefined}
            onRetry={conversations.failed ? conversations.reload : undefined}
            openId={open.id}
            onStartNew={startNew}
            onOpen={show}
            onDeleted={deleted}
          />
        </Sidebar>
        <main inert={menu.open} className="flex min-w-0 flex-1 flex-col">
          <div className="flex shrink-0 items-center gap-2 border-b border-rule px-4">
            <MenuButton menu={menu} count={conversations.list?.length ?? 0} />
            <h1 className="condensed min-w-0 truncate py-2 text-xl">Ask a question</h1>
          </div>
          <h2 id="conversation" tabIndex={-1} className="sr-only">
            Your conversation
          </h2>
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
            turnsPath={apiPath}
            questionLabel="Ask a question about Indian law"
            refusedMessage={refusedMessage}
            onSaved={(ref) => {
              conversations.saved(ref);
              open.changeId(ref.id);
            }}
            onMissing={conversations.remove}
            onGone={(id) => {
              conversations.remove(id);
              open.changeId(null);
            }}
            onStartNew={startNew}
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
      </div>
    </>
  );
}
