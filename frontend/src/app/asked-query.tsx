"use client";

import { useSearchParams } from "next/navigation";
import { useId } from "react";
import { detectedLang } from "@/lib/ask-stream";
import { queryAwaitingSignIn } from "@/lib/corpus";

// Shows a visitor who asked before signing in that their Query is kept. Nothing for anyone else.
export default function AskedQuery() {
  const headingId = useId();
  const query = queryAwaitingSignIn(useSearchParams());
  if (!query) return null;
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-1 border-l-2 border-ink pl-4">
      <h2 id={headingId} className="text-sm text-muted">
        You asked
      </h2>
      <p lang={detectedLang(query)} className="line-clamp-3 text-lg break-words">
        {query}
      </p>
      <p className="text-sm text-muted">It will be asked as soon as you are signed in.</p>
    </section>
  );
}
