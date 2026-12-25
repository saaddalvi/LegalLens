// Which Law conversation Ask shows is told by its address: /ask for a new question, with ?q= (or
// ?packed= for a long one) when a link asks one, and /ask/{id} for a saved one.
import { usePathname, useSearchParams } from "next/navigation";
import { useState } from "react";
import { flushSync } from "react-dom";
import { queryOf } from "@/lib/corpus";

export const NEW_HREF = "/ask";
export const conversationHref = (conversationId: string) => `/ask/${encodeURIComponent(conversationId)}`;

// What an address asks to be shown. `id` is null for a new question.
type Target = { id: string | null; q?: string };

// undefined for another page's address.
function targetOf(pathname: string, search: URLSearchParams): Target | undefined {
  const [ask, id, more] = pathname.split("/").slice(1);
  if (ask !== "ask" || more) return undefined;
  if (id) return { id: decodeURIComponent(id) };
  return { id: null, q: queryOf(search) };
}

type Open = Target & {
  // Changes when another conversation is opened, so that nothing of the last one carries over.
  key: number;
  // The id the open conversation is about to be known by, which it keeps its key through.
  becomes?: string | null;
  // The reader asked for it by pressing something, so it takes the focus.
  asked: boolean;
};

export function useOpenConversation() {
  const target = targetOf(usePathname(), useSearchParams());
  const [open, setOpen] = useState<Open>(() => ({ ...(target ?? { id: null }), key: 0, asked: false }));
  // Whether "New question" has been pressed and the address has yet to follow.
  const [starting, setStarting] = useState(false);
  // Next keeps this page while another is on screen. Coming back to a new question starts afresh.
  const [away, setAway] = useState(false);

  if (!target) {
    if (!away) setAway(true);
  } else if (target.id !== open.id || target.q !== open.q || (away && target.id === null)) {
    const renamed = !away && open.becomes !== undefined && target.id === open.becomes;
    setOpen({ ...target, key: renamed ? open.key : open.key + 1, asked: renamed ? open.asked : starting });
    setStarting(false);
    setAway(false);
  } else if (away) setAway(false);

  // "New question": an empty box, whatever is on show now.
  function startNew() {
    if (window.location.pathname === NEW_HREF && !window.location.search)
      // The address is already right, so nothing else would clear what is on show.
      return setOpen((o) => ({ id: null, key: o.key + 1, asked: true }));
    setStarting(true);
    window.history.pushState(null, "", NEW_HREF);
  }

  // Opens a saved conversation. Nothing happens if it is already on show. A link's Query still
  // in the address is one being given up, so its entry goes: going Back to it would ask it again.
  function show(conversationId: string) {
    const href = conversationHref(conversationId);
    if (window.location.pathname === href) return;
    window.history[window.location.search ? "replaceState" : "pushState"](null, "", href);
  }

  // A conversation was deleted. If it is the one on show, an empty new question takes its place,
  // in the same history entry, so that the entry no longer names what was deleted.
  function drop(conversationId: string) {
    if (window.location.pathname === conversationHref(conversationId))
      window.history.replaceState(null, "", NEW_HREF);
  }

  // The open conversation is now known by another id, and stays as it is: a new one was saved,
  // or a saved one was found to be gone and carries on as new. Only the history entry on show is
  // rewritten, which Next follows without loading anything.
  // Nothing happens if the reader has just opened another and this page has yet to follow.
  function changeId(to: string | null) {
    if (window.location.pathname !== (open.id === null ? NEW_HREF : conversationHref(open.id))) return;
    flushSync(() => setOpen((o) => ({ ...o, becomes: to })));
    window.history.replaceState(null, "", to === null ? NEW_HREF : conversationHref(to));
  }

  return { ...open, startNew, show, drop, changeId };
}
