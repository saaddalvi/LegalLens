import { useLayoutEffect, useRef, useState } from "react";
import CitationCard, { cardId } from "./citation-card";
import { SourceNumber, webSourceId } from "./marker";
import { readAnswer } from "@/lib/answer-reading";
import { languageOf, WORDS } from "@/lib/answer-words";
import { detectedLang } from "@/lib/ask-stream";
import type { AskResponse } from "@/lib/ask-types";
import { prefersReducedMotion } from "@/lib/reduced-motion";

export const SOURCES_ID = "sources";

// Asks for an answer's sources: which answer, the element id of one of its sources (null for none
// in particular), and what was pressed, which is where the reader comes back to.
export type OnSources = (turn: string, source: string | null, from: HTMLElement) => void;

// Focus moved by a press is outlined even when the press was a mouse's, to show where it went.
// `focusVisible` is newer than TypeScript's own types; a browser without it ignores it.
export const SHOW_FOCUS: FocusOptions & { focusVisible: boolean } = { preventScroll: true, focusVisible: true };

function siteOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

// Under the answer, the panel keeps to the column of the messages.
const COLUMN_CLASS = "mx-auto max-w-2xl xl:max-w-none";
const GROUP_CLASS = "flex flex-col border-rule not-first:border-t not-first:pt-5";
const GROUP_HEADING_CLASS = "text-sm font-medium text-muted";

// What one answer rests on, kept in view with the answer so that a claim can be read against its
// source: beside it from `xl`, and below that under it, sharing the height of the window.
export default function SourcesPanel({
  result,
  question,
  request,
  onClose,
}: {
  result: AskResponse;
  // The Query answered, given when there are several, as every answer numbers its sources from 1.
  question?: string;
  // A new object for each press, so that pressing the same Marker again goes to its source again.
  request: { source: string | null };
  onClose: () => void;
}) {
  const { citations, web } = readAnswer(result);
  const language = languageOf(result.answer_language);
  const words = WORDS[language];
  const heading = useRef<HTMLHeadingElement>(null);
  // The cards whose text is open, by element id. An only Citation has nothing to choose between.
  const [opened, setOpened] = useState<Set<string>>(
    () => new Set(citations.length === 1 ? [cardId(citations[0].item)] : []),
  );
  const [handled, setHandled] = useState<typeof request | null>(null);
  if (request !== handled) {
    setHandled(request);
    if (request.source !== null) setOpened(new Set(opened).add(request.source));
  }

  // The card is open by now, so the scroll is measured against its full height. Next may hide this
  // page and show it again, which is no new request and leaves the reader where they were.
  const movedFor = useRef<typeof request | null>(null);
  useLayoutEffect(() => {
    if (movedFor.current === request) return;
    const moving = movedFor.current !== null && !prefersReducedMotion();
    movedFor.current = request;
    const source = request.source === null ? null : document.getElementById(request.source);
    if (!source) return heading.current?.focus({ preventScroll: true });
    source.scrollIntoView?.({ behavior: moving ? "smooth" : "auto", block: "start" });
    (source.querySelector("button") ?? source).focus(SHOW_FOCUS);
  }, [request]);

  const toggle = (id: string) =>
    setOpened((o) => {
      const next = new Set(o);
      if (!next.delete(id)) next.add(id);
      return next;
    });

  return (
    <aside
      id={SOURCES_ID}
      lang={language}
      aria-label={words.sources}
      onKeyDown={(e) => {
        if (e.key === "Escape") onClose();
      }}
      className="flex max-h-[58%] shrink-0 flex-col border-t-2 border-ink max-xl:[@media(max-height:32rem)]:max-h-[80%] xl:max-h-none xl:w-[clamp(26rem,100%-44rem,36rem)] xl:border-t-0 xl:border-l xl:border-rule"
    >
      <div className="shrink-0 border-b border-rule px-4">
        <div className={`flex items-center gap-4 ${COLUMN_CLASS}`}>
          <div className="min-w-0 flex-1 py-2">
            <h2 ref={heading} tabIndex={-1} className="condensed text-xl">
              {words.sources}
            </h2>
            {question && (
              <p lang={detectedLang(question)} className="truncate text-sm text-muted">
                {question}
              </p>
            )}
          </div>
          <button
            type="button"
            aria-label={words.closeSources}
            onClick={onClose}
            className="inline-flex min-h-11 shrink-0 items-center text-sm text-muted underline underline-offset-4 hover:text-ink"
          >
            {words.close}
          </button>
        </div>
      </div>
      <div className="scroll-area min-h-0 px-4 pt-4 pb-6">
        <div className={`flex flex-col gap-5 ${COLUMN_CLASS}`}>
          {citations.length > 0 && (
            <section className={`${GROUP_CLASS} gap-4`}>
              <h3 className={GROUP_HEADING_CLASS}>{words.citations}</h3>
              {words.lawLanguage && <p className="-mt-3 text-sm text-muted">{words.lawLanguage}</p>}
              {citations.map(({ item: c, n }) => (
                <CitationCard
                  key={cardId(c)}
                  c={c}
                  open={opened.has(cardId(c))}
                  onToggle={() => toggle(cardId(c))}
                  n={n}
                  active={request.source === cardId(c)}
                  language={language}
                />
              ))}
            </section>
          )}
          {web.length > 0 && (
            <section className={`${GROUP_CLASS} gap-2`}>
              <h3 className={GROUP_HEADING_CLASS}>{words.webSources}</h3>
              <ul className="flex flex-col wrap-anywhere">
                {web.map(({ item: s, n }) => (
                  <li key={s.url} className="flex items-baseline border-b border-rule py-3 first:pt-1 last:border-b-0">
                    {n !== undefined && <SourceNumber n={n} active={request.source === webSourceId(n)} />}
                    <div className="flex min-w-0 flex-col items-start gap-1.5">
                      {/* As tall as its title, for the focus outline; the ::after keeps the 44px tap area. */}
                      <a
                        id={n === undefined ? undefined : webSourceId(n)}
                        lang={detectedLang(s.title)}
                        href={s.url}
                        className="relative measure scroll-mt-6 underline decoration-rule underline-offset-4 hover:decoration-ink after:absolute after:-inset-y-2.5 after:inset-x-0"
                      >
                        {s.title}
                      </a>
                      {/* The site, so a reader can judge it before opening it. */}
                      <span className="text-sm text-muted">{siteOf(s.url)}</span>
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </aside>
  );
}
