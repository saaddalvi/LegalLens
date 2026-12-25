import { useAuth } from "@clerk/nextjs";
import { useEffect, useMemo, useState } from "react";
import type { ConversationRef } from "@/lib/conversation-types";
import { lawConversationRequests, type LawConversationRequests } from "@/lib/law-conversation-requests";

type State = {
  owner: string;
  // undefined until it has loaded.
  list?: ConversationRef[];
  failed: boolean;
};

// Requests made as the signed-in user. The same object for as long as Clerk's getToken is, so
// that an effect which depends on it does not run again.
export function useLawConversationRequests(): LawConversationRequests {
  const { getToken } = useAuth();
  return useMemo(() => lawConversationRequests(getToken), [getToken]);
}

// The signed-in user's Law conversations, the latest asked in first, as the backend lists them.
export function useLawConversations(owner: string) {
  const requests = useLawConversationRequests();
  const [state, setState] = useState<State>({ owner, failed: false });
  const [loads, setLoads] = useState(0);
  // Someone else's list is never shown, not even while theirs is on its way.
  if (state.owner !== owner) setState({ owner, failed: false });

  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      const loaded = await requests.list(controller.signal);
      if (loaded.ok) setState({ owner, list: loaded.value, failed: false });
      // A list already on show stays.
      else if (loaded.failure.kind !== "aborted") setState((s) => ({ ...s, failed: true }));
    })();
    return () => controller.abort();
  }, [owner, loads, requests]);

  function reload() {
    setState((s) => ({ ...s, failed: false }));
    setLoads((n) => n + 1);
  }

  // What is known to have happened is shown at once. Loading again then drops any answer still
  // on its way from before it happened.
  function change(edit: (list: ConversationRef[]) => ConversationRef[]) {
    setState((s) => ({ ...s, list: s.list && edit(s.list) }));
    reload();
  }

  return {
    list: state.list,
    failed: state.failed && !state.list,
    reload,
    // A Query was answered and saved: its conversation is now the latest.
    saved: (ref: ConversationRef) => change((list) => [ref, ...list.filter((c) => c.id !== ref.id)]),
    remove: (id: string) => change((list) => list.filter((c) => c.id !== id)),
  };
}
