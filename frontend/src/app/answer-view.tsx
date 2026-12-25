"use client";

import { Fragment, memo, useEffect, useId, useState } from "react";
import { BUTTON_CLASS } from "./ask-box";
import { cardId } from "./citation-card";
import { Markers, webSourceId, type MarkerSource } from "./marker";
import { SOURCES_ID, type OnSources } from "./sources-panel";
import Stamp from "./stamp";
import { answerAsText } from "@/lib/answer-text";
import { languageOf, WORDS } from "@/lib/answer-words";
import { detectedLang } from "@/lib/ask-stream";
import type { AskResponse, Citation, Language } from "@/lib/ask-types";
import { paragraphsOf, readAnswer, readMentions, type PointSource } from "@/lib/answer-reading";
import type { Repealed } from "@/lib/mentions";
import { prefersReducedMotion } from "@/lib/reduced-motion";
import { provisionKey, provisionName, shortProvisionName, type ProvisionKey } from "@/lib/provision-names";

// Reveal timing: words are written out at a steady pace, one every WORD_DELAY_MS, much as a
// chat model's reply arrives. A long text goes faster, so that the whole reveal finishes within
// MAX_REVEAL_MS. FADE_MS is how long `.reveal-word` takes in globals.css.
const WORD_DELAY_MS = 30;
const MAX_REVEAL_MS = 6000;
const FADE_MS = 200;

// Splits on whitespace only, so a word is never broken mid-grapheme (Hindi
// included). Trailing whitespace stays with its word.
function wordsOf(paragraph: string): string[] {
  return paragraph.match(/\S+\s*/g) ?? [];
}

// Drives one reveal: `settled` once the text is fully shown (so the rest can
// appear), `instant` when nothing should animate (reduced motion, or the
// reader clicked to skip).
function useReveal(paragraphs: string[], shownAtOnce = false) {
  const [reduced] = useState(prefersReducedMotion);
  const [finished, setFinished] = useState(false);
  const [skipped, setSkipped] = useState(false);
  const count = paragraphs.reduce((n, p) => n + wordsOf(p).length, 0);
  const delay = Math.min(WORD_DELAY_MS, (MAX_REVEAL_MS - FADE_MS) / Math.max(count - 1, 1));
  const total = Math.max(count - 1, 0) * delay + FADE_MS;
  const instant = reduced || skipped || shownAtOnce;
  useEffect(() => {
    if (instant) return;
    const t = setTimeout(() => setFinished(true), total);
    return () => clearTimeout(t);
  }, [instant, total]);
  // Escape ends the reveal for keyboard readers, as a click does for pointers.
  useEffect(() => {
    if (instant || finished) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSkipped(true);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [instant, finished]);
  return { delay, instant, settled: instant || finished, skip: () => {
      // A click that ends a text selection is the reader copying, not skipping.
      if (!window.getSelection()?.toString()) setSkipped(true);
    },
  };
}

// Follows a mention to its Citation card.
// `from` is the mention, which is where the reader comes back to.
type OnMention = (c: ProvisionKey, from: HTMLElement) => void;

// A mention that can be pressed. Not a <button>, which cannot break across lines inside a
// sentence.
function Mention({
  to,
  onMention,
  className,
  children,
}: {
  to: ProvisionKey;
  onMention: OnMention;
  className: string;
  children: React.ReactNode;
}) {
  return (
    <span
      role="button"
      tabIndex={0}
      onClick={(e) => onMention(to, e.currentTarget)}
      onKeyDown={(e) => {
        if (e.key !== "Enter" && e.key !== " ") return;
        e.preventDefault();
        onMention(to, e.currentTarget);
      }}
      className={`cursor-pointer ${className}`}
    >
      {children}
    </span>
  );
}

const IN_FORCE =
  "text-stamp underline decoration-stamp/50 decoration-2 underline-offset-4 hover:decoration-stamp";
const STRUCK = "line-through decoration-redtape decoration-2";
// A short name, such as "BNS 318", stays on one line; a long one has to be able to wrap.
const unbroken = (text: string) => (text.length <= 12 ? "whitespace-nowrap" : "");

// A repealed Provision named in the answer, struck out. The first time it is named, the law
// that replaced it follows, in the interface's voice so it is not read as the answer's own.
function RepealedMention({
  text,
  provision,
  note,
  language,
  cited,
  onMention,
}: {
  text: string;
  provision: Repealed;
  note: boolean;
  language: Language;
  // Keys of the Provisions that have a Citation card to go to.
  cited: Set<string>;
  onMention: OnMention;
}) {
  const words = WORDS[language];
  const struck = <s className={`${STRUCK} ${unbroken(text)}`}>{text}</s>;
  return (
    <>
      {cited.has(provisionKey(provision)) ? (
        <Mention to={provision} onMention={onMention} className="hover:bg-ledger">
          {struck}
        </Mention>
      ) : (
        struck
      )}
      {note ? (
        <span className="font-sans text-base">
          {" ("}
          <span className="font-medium text-redtape">{words.repealed}</span>
          {provision.replacements.length > 0 && `, ${words.now} `}
          {provision.replacements.map((r, i) => (
            <Fragment key={provisionKey(r)}>
              {i > 0 && words.and}
              {cited.has(provisionKey(r)) ? (
                <Mention to={r} onMention={onMention} className={`whitespace-nowrap ${IN_FORCE}`}>
                  {shortProvisionName(r)}
                </Mention>
              ) : (
                shortProvisionName(r)
              )}
            </Fragment>
          ))}
          {")"}
        </span>
      ) : (
        <span className="sr-only"> ({words.repealed})</span>
      )}
    </>
  );
}

// How many words have been written out so far, one every `delay` ms. Counted from the clock, so
// that a tab left in the background is not behind when it is returned to.
function useWordsWritten(animate: boolean, delay: number): number {
  const [written, setWritten] = useState(1);
  useEffect(() => {
    if (!animate) return;
    const start = performance.now();
    const t = setInterval(() => setWritten(1 + Math.floor((performance.now() - start) / delay)), delay);
    return () => clearInterval(t);
  }, [animate, delay]);
  return written;
}

// Plain-text paragraphs; while revealing, each word fades in after the last. A word takes up
// no room until its turn, so the text grows down the page as it is written.
// All the text is in the page from the start, so screen readers get it whole.
function RevealedParagraphs({
  paragraphs,
  animate,
  delay,
  citations = [],
  language = "en",
  onMention,
  markers = [],
}: {
  paragraphs: string[];
  animate: boolean;
  delay: number;
  // When the text has settled, mentions of these Provisions become chips, and mentions of
  // repealed ones are struck out.
  citations?: Citation[];
  language?: Language;
  onMention?: OnMention;
  // The Markers that end each paragraph, by its position, once the text has settled.
  markers?: MarkerSource[][];
}) {
  const written = useWordsWritten(animate, delay);
  const cited = new Set(citations.map(provisionKey));
  const mentions = onMention && !animate ? readMentions(paragraphs, citations) : [];
  const counts = paragraphs.map((para) => wordsOf(para).length);
  return paragraphs.map((para, i) => {
    const words = wordsOf(para);
    const start = counts.slice(0, i).reduce((n, c) => n + c, 0); // words in the paragraphs before
    return (
      <p
        key={i}
        className={animate && start >= written ? "sr-only" : "whitespace-pre-line"}
      >
        {animate
          ? words.map((w, j) => (
              <span
                key={j}
                className={start + j < written ? "reveal-word" : "sr-only"}
              >
                {w}
              </span>
            ))
          : onMention
            ? mentions[i].map((seg, j) => {
                if (!("act" in seg)) return seg.text;
                return seg.repealed ? (
                  <RepealedMention
                    key={j}
                    text={seg.text}
                    provision={seg.repealed}
                    note={seg.first}
                    language={language}
                    cited={cited}
                    onMention={onMention}
                  />
                ) : (
                  <Mention
                    key={j}
                    to={seg}
                    onMention={onMention}
                    className={`${IN_FORCE} ${unbroken(seg.text)}`}
                  >
                    {seg.text}
                  </Mention>
                );
              })
            : para}
        {!animate && <Markers sources={markers[i] ?? []} />}
      </p>
    );
  });
}

// Copies the question, the answer, what it rests on and the disclaimer as plain text. The outcome
// is announced in a polite live region, which is always on the page so that
// screen readers pick up the message when it appears.
function CopyAnswer({ result, query }: { result: AskResponse; query: string }) {
  const words = WORDS[languageOf(result.answer_language)];
  const [outcome, setOutcome] = useState<"copied" | "failed" | null>(null);
  useEffect(() => {
    if (!outcome) return;
    const t = setTimeout(() => setOutcome(null), 3000);
    return () => clearTimeout(t);
  }, [outcome]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(
        answerAsText(result, { query, origin: window.location.origin }),
      );
      setOutcome("copied");
    } catch {
      // No clipboard (an insecure page) or permission denied.
      setOutcome("failed");
    }
  }
  return (
    <>
      <button
        type="button"
        onClick={copy}
        className="inline-flex min-h-11 items-center text-sm text-muted underline underline-offset-4 hover:text-ink"
      >
        {words.copy}
      </button>
      <span role="status" className="text-sm text-muted">
        {outcome === "copied" ? words.copied : outcome === "failed" ? words.notCopied : ""}
      </span>
    </>
  );
}

// `instant` shows an answer already read (a saved one, or one returned to) with no reveal.
// What the answer rests on is kept in the sources panel, one press away: on a Marker, on a
// Provision's name, or on the "Sources" button.
// Remembered, so that typing the next Query does not draw every answer of a conversation again.
export const Answer = memo(function Answer({
  result,
  query,
  instant: shownAtOnce = false,
  turn,
  reading,
  onSources,
}: {
  result: AskResponse;
  // The Query this answers, which is copied with it.
  query: string;
  instant?: boolean;
  // Names this answer to `onSources`.
  turn: string;
  // The element id of the source being read, or null when the panel shows this answer's sources
  // but none in particular. Left out while the panel is closed or shows another answer's.
  reading?: string | null;
  onSources: OnSources;
}) {
  const { paragraphs } = readAnswer(result);
  const language = languageOf(result.answer_language);
  const words = WORDS[language];
  const text = paragraphs.map((p) => p.text);
  const { delay, settled, skip } = useReveal(text, shownAtOnce);
  const showing = reading !== undefined;
  const cited = result.citations.length;
  const web = result.fallback_sources.length;
  // A repealed Provision is said so even while the panel is closed.
  const repealed = result.citations.filter((c) => c.status === "repealed").length;
  const goToCitation: OnMention = (m, from) => onSources(turn, cardId(m), from);

  const markerOf = (s: PointSource): MarkerSource => {
    const checked = s.kind === "provision";
    const id = checked ? cardId(s.item) : webSourceId(s.n);
    return {
      n: s.n,
      label: words.source(s.n, checked ? provisionName(s.item) : s.item.title),
      checked,
      active: reading === id,
      onPress: (from) => onSources(turn, id, from),
    };
  };
  return (
    <section lang={language} className="flex flex-col gap-5" aria-label={words.answer}>
      <h3 className="sr-only">{words.answer}</h3>
      {/* The Trust label leads: it is known when the answer arrives, and a
          reader should learn how far to trust the text before reading it. */}
      <div className="flex flex-col items-start gap-2">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Stamp trust={result.trust_label} press={!shownAtOnce} language={language} />
          {cited > 0 && <p className="text-sm text-muted">{words.found(cited)}</p>}
        </div>
        {words.trustNote[result.trust_label] && (
          <p className="measure text-sm text-muted">{words.trustNote[result.trust_label]}</p>
        )}
      </div>

      {/* Clicking (or Escape) is a shortcut to skip the reveal; reduced motion
          and the finished state need no action, and the text is readable throughout. */}
      <div
        onClick={skip}
        className="flex measure flex-col gap-5 break-words font-serif text-lg leading-[1.7]"
      >
        <RevealedParagraphs
          paragraphs={text}
          animate={!settled}
          delay={delay}
          citations={result.citations}
          language={language}
          onMention={goToCitation}
          markers={paragraphs.map((p) => p.sources.map(markerOf))}
        />
      </div>

      {/* Held close to the answer it qualifies. */}
      <div className="-mt-2 flex flex-col items-start gap-2">
        <p role="note" className="measure text-sm text-muted">
          {words.disclaimer}
        </p>
        {settled && (
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            {cited + web > 0 && (
              <button
                type="button"
                aria-expanded={showing}
                aria-controls={showing ? SOURCES_ID : undefined}
                onClick={(e) => onSources(turn, null, e.currentTarget)}
                className={`inline-flex min-h-11 items-center gap-2 rounded-md border px-4 py-2 text-left text-sm font-medium hover:border-ink ${
                  showing ? "border-ink bg-ledger" : "border-rule"
                }`}
              >
                <svg
                  aria-hidden="true"
                  viewBox="0 0 16 16"
                  className="size-3.5 shrink-0"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.75"
                >
                  <path d="M6 3.5 10.5 8 6 12.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                <span>
                  {words.sourcesOf(cited, web)}
                  {repealed > 0 && <span className="text-redtape"> ({words.countRepealed(repealed)})</span>}
                </span>
              </button>
            )}
            <CopyAnswer result={result} query={query} />
          </div>
        )}
      </div>
    </section>
  );
});

// `instant` shows a refusal already read, with no reveal. `onSuggestion` asks the suggested
// question straight away.
export function Refusal({
  result,
  onSuggestion,
  instant: shownAtOnce = false,
}: {
  result: AskResponse;
  onSuggestion: (q: string) => void;
  instant?: boolean;
}) {
  const language = languageOf(result.answer_language);
  const words = WORDS[language];
  const reason = paragraphsOf(result.refusal_reason ?? result.answer);
  const { delay, instant, settled, skip } = useReveal(reason, shownAtOnce);
  const suggestion = result.suggested_reformulation;
  const suggestionId = useId();
  const fadeIn = instant ? "" : "reveal-in";
  return (
    <section
      role="status"
      lang={language}
      aria-label={words.refusal}
      className="flex flex-col gap-3 border border-rule bg-ledger px-4 py-4"
    >
      <h3 className="condensed text-xl">{words.refusalTitle}</h3>
      <div
        onClick={skip}
        className="flex measure flex-col gap-3 font-serif text-lg leading-[1.7]"
      >
        <RevealedParagraphs paragraphs={reason} animate={!settled} delay={delay} />
      </div>
      {settled &&
        suggestion && (
          <div className={`flex flex-col items-start gap-2 border-t border-rule pt-3 ${fadeIn}`}>
            <p className="font-medium">{words.suggested}</p>
            <p
              id={suggestionId}
              lang={detectedLang(suggestion)}
              className="measure break-words font-serif text-lg leading-[1.7]"
            >
              {suggestion}
            </p>
            <button
              type="button"
              aria-describedby={suggestionId}
              onClick={() => onSuggestion(suggestion)}
              className={BUTTON_CLASS}
            >
              {words.askSuggested}
            </button>
          </div>
        )}
    </section>
  );
}
