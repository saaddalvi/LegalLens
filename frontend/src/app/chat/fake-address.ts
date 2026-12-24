// For tests: the part of Next's router that the chat pages rely on. As in Next, writing to the
// browser's history, or going back through it, changes what usePathname and useSearchParams
// return.
import { useMemo, useSyncExternalStore } from "react";

const listeners = new Set<() => void>();
const changed = () => listeners.forEach((l) => l());

for (const method of ["pushState", "replaceState"] as const) {
  const write = window.history[method].bind(window.history);
  window.history[method] = (...args: Parameters<History["pushState"]>) => {
    write(...args);
    changed();
  };
}
window.addEventListener("popstate", changed);

function useAddress(part: () => string) {
  return useSyncExternalStore((listener) => {
    listeners.add(listener);
    return () => void listeners.delete(listener);
  }, part);
}

export const usePathname = () => useAddress(() => window.location.pathname);

export function useSearchParams() {
  const search = useAddress(() => window.location.search);
  return useMemo(() => new URLSearchParams(search), [search]);
}

// Opens a page, as typing its address would.
export function visit(path: string) {
  window.history.replaceState(null, "", path);
}
