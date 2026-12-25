import { useRef, useState } from "react";
import { flushSync } from "react-dom";
import ConfirmDelete from "./confirm-delete";
import { detectedLang } from "@/lib/ask-stream";
import type { ConversationRef } from "@/lib/conversation-types";
import type { Failure } from "@/lib/law-conversation-requests";
import { isModifiedClick } from "@/lib/modified-click";

// Conversations, the latest asked in first, under the way to start another.
export default function ConversationList({
  startLabel,
  newHref,
  hrefOf,
  conversations,
  emptyNote,
  onRetry,
  openId,
  onStartNew,
  onOpen,
  onDelete,
  onDeleted,
}: {
  // What the button that starts another says.
  startLabel: string;
  // The address of a conversation not yet started.
  newHref: string;
  // A saved conversation's address.
  hrefOf: (conversationId: string) => string;
  conversations: ConversationRef[];
  // Said in place of the list while there are none.
  emptyNote?: string;
  // Given when the list could not be loaded: loads it again.
  onRetry?: () => void;
  // null while a new conversation is on show, undefined while it is not yet known which is on show.
  openId: string | null | undefined;
  onStartNew: () => void;
  onOpen: (conversationId: string) => void;
  // Deletes one. Resolves to null once it is gone, or to why it is not.
  onDelete: (conversationId: string) => Promise<Failure | null>;
  onDeleted: (conversationId: string) => void;
}) {
  const [announcement, setAnnouncement] = useState("");
  const rows = useRef(new Map<string, HTMLLIElement>());
  const startButton = useRef<HTMLAnchorElement>(null);

  // Focus moves to a neighbour if the reader is still on the deleted row.
  function deleted({ id, title }: ConversationRef) {
    const row = rows.current.get(id);
    const active = document.activeElement;
    const held = row !== undefined && (active === document.body || row.contains(active));
    const neighbour = row?.nextElementSibling ?? row?.previousElementSibling;
    flushSync(() => onDeleted(id));
    if (held) (neighbour?.querySelector("a") ?? startButton.current)?.focus();
    setAnnouncement(`Deleted the conversation “${title}”.`);
  }

  // A link, so it can be opened in a new tab; a plain click stays on this page.
  const link = (href: string, current: boolean, open: () => void) => ({
    href,
    "aria-current": current ? ("page" as const) : undefined,
    onClick: (e: React.MouseEvent) => {
      if (isModifiedClick(e)) return;
      e.preventDefault();
      open();
    },
  });
  return (
    <nav aria-label="Conversations" className="flex min-h-0 flex-1 flex-col gap-3">
      <a
        ref={startButton}
        {...link(newHref, openId === null, onStartNew)}
        className="mx-3 flex min-h-11 shrink-0 items-center gap-2 rounded-md border border-ink bg-paper px-4 font-semibold hover:bg-ink hover:text-ink-contrast"
      >
        <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.75">
          <path d="M8 3v10M3 8h10" strokeLinecap="round" />
        </svg>
        {startLabel}
      </a>
      {conversations.length > 0 && (
        // The padding keeps focus rings from being clipped by the scrolling box.
        <ul className="scroll-area flex min-h-0 flex-1 flex-col gap-0.5 px-3 py-1.5 text-sm">
          {conversations.map((c) => (
            <li
              key={c.id}
              ref={(row) => {
                if (!row) return;
                rows.current.set(c.id, row);
                return () => void rows.current.delete(c.id);
              }}
              className="group flex shrink-0 flex-wrap items-center rounded-md hover:bg-paper/60 has-[a[aria-current]]:bg-paper"
            >
              <a
                {...link(hrefOf(c.id), c.id === openId, () => onOpen(c.id))}
                lang={detectedLang(c.title)}
                title={c.title}
                className="flex min-h-11 min-w-0 flex-1 items-center rounded-md px-3 py-2 aria-[current]:font-semibold"
              >
                <span className="line-clamp-2 wrap-anywhere">{c.title}</span>
              </a>
              <ConfirmDelete
                remove={() => onDelete(c.id)}
                label={`Delete conversation: ${c.title}`}
                question="Delete this conversation? Its questions and answers are deleted. This cannot be undone."
                returnTo={hrefOf(c.id)}
                onDeleted={() => deleted(c)}
                // On a pointer it waits for the row to be pointed at or focused.
                icon={
                  <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.4">
                    <path d="M2.5 4h11M6 4V2.5h4V4M4 4l.7 9.5h6.6L12 4M6.6 6.5v4.5M9.4 6.5v4.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                }
                triggerClassName="inline-flex size-11 shrink-0 items-center justify-center rounded-md text-muted hover:text-ink mouse:opacity-0 mouse:group-focus-within:opacity-100 mouse:group-hover:opacity-100"
              />
            </li>
          ))}
        </ul>
      )}
      {conversations.length === 0 && emptyNote && <p className="px-6 text-sm text-muted">{emptyNote}</p>}
      {onRetry && (
        <div role="alert" className="flex flex-col items-start px-6 text-sm">
          <p className="text-redtape">We could not load your conversations.</p>
          <button
            type="button"
            onClick={() => {
              // The button goes as it is pressed, so focus moves to one that stays.
              startButton.current?.focus();
              onRetry();
            }}
            className="min-h-11 underline underline-offset-4"
          >
            Try again
          </button>
        </div>
      )}
      <p role="status" className="sr-only">
        {announcement}
      </p>
    </nav>
  );
}
