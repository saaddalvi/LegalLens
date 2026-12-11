// The signed-in user's Law conversations, the latest asked in first, as the backend lists them.
import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { API_URL } from "@/lib/api-url";
import type { ConversationRef, ConversationSummary } from "@/lib/conversation-types";

type State = {
  owner: string;
  // undefined until it has loaded.
  list?: ConversationRef[];
  failed: boolean;
};

export function useLawConversations(owner: string) {
  const { getToken } = useAuth();
  const [state, setState] = useState<State>({ owner, failed: false });
  const [loads, setLoads] = useState(0);
  // Someone else's list is never shown, not even while theirs is on its way.
  if (state.owner !== owner) setState({ owner, failed: false });

  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      try {
        const token = await getToken();
        const res = await fetch(`${API_URL}/ask/conversations`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          signal: controller.signal,
        });
        if (!res.ok) throw new Error();
        const list = (await res.json()) as ConversationSummary[];
        if (!controller.signal.aborted) setState({ owner, list, failed: false });
      } catch {
        // A list already on show stays.
        if (!controller.signal.aborted) setState((s) => ({ ...s, failed: true }));
      }
    })();
    return () => controller.abort();
  }, [owner, loads, getToken]);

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
