"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { askHref, MAX_QUERY } from "@/lib/corpus";

// Shared with the other forms and buttons, so they look and read the same.
export const FIELD_CLASS =
  "w-full resize-y rounded-t border-0 border-b-2 border-ink bg-ledger px-3 py-2.5 font-serif text-lg leading-relaxed text-ink placeholder:text-muted focus-visible:outline-offset-0";
const BUTTON_LOOK =
  "rounded bg-ink font-semibold text-ink-contrast hover:bg-ink/85 disabled:opacity-50 disabled:hover:bg-ink";
export const BUTTON_CLASS = `${BUTTON_LOOK} px-6 py-2.5 text-base`;
// 36px tall to look at; the ::after keeps the 44px tap area.
const COMPACT_BUTTON_CLASS = `${BUTTON_LOOK} relative cursor-pointer px-4 py-2 text-sm after:absolute after:inset-x-0 after:-inset-y-1`;

// A button that cannot act yet stays focusable (aria-disabled, not disabled), and looks it.
export const DIMMED_BUTTON_CLASS =
  "aria-disabled:bg-ledger aria-disabled:text-muted aria-disabled:hover:bg-ledger";
export const BUSY_BUTTON_CLASS = `aria-disabled:cursor-progress ${DIMMED_BUTTON_CLASS}`;

// How close to the longest Query the count of what is left shows.
const COUNT_FROM = 200;

// "150 characters left", or nothing while there is plenty of room.
export function charactersLeft(value: string, maxLength: number): string {
  const left = maxLength - value.length;
  return left <= COUNT_FROM ? `${left} ${left === 1 ? "character" : "characters"} left` : "";
}

export default function AskBox() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [missing, setMissing] = useState(false);
  const hintId = useId();
  const countId = useId();
  const count = charactersLeft(query, MAX_QUERY);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const q = query.trim();
    if (!q) {
      setMissing(true);
      return;
    }
    router.push(askHref(q));
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <label htmlFor="landing-query" className="font-medium">
        Ask a question about Indian law
      </label>
      <textarea
        id="landing-query"
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          setMissing(false);
        }}
        rows={3}
        maxLength={MAX_QUERY}
        aria-required="true"
        aria-invalid={missing || undefined}
        aria-describedby={count ? `${hintId} ${countId}` : hintId}
        placeholder="In English or Hindi"
        className={FIELD_CLASS}
      />
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <button type="submit" className={COMPACT_BUTTON_CLASS}>
          Ask
        </button>
        {/* Always in the page so a screen reader announces the text when it appears. */}
        <p id={hintId} role="status" aria-live="polite" className="font-medium">
          {missing ? "Type your question first, in English or Hindi." : ""}
        </p>
        {count && (
          <p id={countId} className="ml-auto text-sm text-muted tabular-nums">
            {count}
          </p>
        )}
      </div>
    </form>
  );
}
