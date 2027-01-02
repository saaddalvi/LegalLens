import Link from "next/link";
import { SourceNumber } from "./marker";
import { ProvisionName, ProvisionNotes, ReplacesNote } from "./provision-notes";
import { WORDS } from "@/lib/answer-words";
import type { Citation, Language } from "@/lib/ask-types";
import { lawHref } from "@/lib/corpus";
import { provisionName } from "@/lib/provision-names";
import { provisionText } from "@/lib/provision-text";

// Only one answer's sources are on the page at a time, so a Provision has one card.
export const cardId = (c: { act: string; number: string }) =>
  `citation-${c.act}-${c.number}`.replace(/\W+/g, "-");

// The violet rule says this Provision was checked against the Corpus; a repealed one is
// ruled in red instead, as struck out.
export const citationRule = (c: Citation) => (c.status === "repealed" ? "border-redtape" : "border-stamp");

export function CitationName({ c, language }: { c: Citation; language: Language }) {
  return (
    <>
      <span lang="en" className={`font-semibold ${c.status === "repealed" ? "line-through decoration-redtape decoration-2" : ""}`}>
        <ProvisionName p={c} />
      </span>{" "}
      <span className="text-muted">
        (
        {c.chapter && (
          <>
            <span lang="en">{c.chapter}</span>,{" "}
          </>
        )}
        {WORDS[language].status[c.status]})
      </span>
    </>
  );
}

// One Citation: its Provision's name and warnings, and its text once asked for. `n` is its number
// in an answer whose Points name it, and `active` says it is the source being read.
export default function CitationCard({
  c,
  open,
  onToggle,
  n,
  active,
  language,
}: {
  c: Citation;
  open: boolean;
  onToggle: () => void;
  n?: number;
  active: boolean;
  // The answer's. The Provision itself is in English.
  language: Language;
}) {
  const words = WORDS[language];
  const panelId = `${cardId(c)}-text`;
  return (
    <article id={cardId(c)} className={`flex scroll-mt-4 flex-col gap-1 border-l-2 ${citationRule(c)} pl-4`}>
      <h4>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={onToggle}
          className="group flex min-h-11 w-full items-baseline justify-between gap-4 py-2.5 text-left"
        >
          <span className="flex min-w-0 items-baseline">
            {n !== undefined && <SourceNumber n={n} checked active={active} />}
            <span className="min-w-0 break-words">
              <CitationName c={c} language={language} />
            </span>
          </span>
          <span aria-hidden="true" className="shrink-0 text-sm text-muted underline underline-offset-4 group-hover:text-ink">
            {open ? words.hideText : words.showText}
          </span>
        </button>
      </h4>
      <ProvisionNotes provision={c} language={language} />
      {open && (
        <div id={panelId} className="flex flex-col gap-2 pb-1">
          {c.supersedes && <ReplacesNote supersedes={c.supersedes} language={language} />}
          <blockquote lang="en" className="flex flex-col gap-2 break-words bg-ledger px-4 py-3 font-serif text-lg leading-relaxed">
            {/* A gap as well as a break, so a new part stands out from a line that wrapped. */}
            {provisionText(c.text)
              .split("\n")
              .map((part, i) => (
                <p key={i} className="measure">
                  {part}
                </p>
              ))}
          </blockquote>
        </div>
      )}
      {/* After the text, so that nothing but the law's own warnings stands before it. */}
      <Link
        href={lawHref(c.act, c.number)}
        aria-label={`${words.openProvision}: ${provisionName(c)}`}
        className="inline-flex min-h-11 items-center self-start text-sm text-muted underline underline-offset-4 hover:text-ink"
      >
        {words.openProvision}
      </Link>
    </article>
  );
}
