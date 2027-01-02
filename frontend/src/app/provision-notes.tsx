import Link from "next/link";
import { Fragment } from "react";
import { WORDS } from "@/lib/answer-words";
import type { Language, Provision } from "@/lib/ask-types";
import { lawHref } from "@/lib/corpus";
import { parseRefs, provisionName, type ProvisionKey } from "@/lib/provision-names";
import { repealDate } from "@/lib/repeal-date";

// A Provision's name in running text, which may wrap within the Act but keeps "Section 103" on one
// line.
export function ProvisionName({ p }: { p: ProvisionKey }) {
  const name = provisionName(p);
  const at = name.lastIndexOf(", ") + 2;
  return (
    <>
      {name.slice(0, at)}
      <span className="whitespace-nowrap">{name.slice(at)}</span>
    </>
  );
}

// "Bharatiya Nyaya Sanhita, Section 103 and Bharatiya Nyaya Sanhita, Section 104", each one a link to
// that Provision. A value that is not a reference is shown as it is. The names are English, as in
// the Corpus.
export function RefLinks({ value, language = "en" }: { value: string; language?: Language }) {
  const refs = parseRefs(value);
  if (refs.length === 0) return value;
  return refs.map((r, i) => (
    <Fragment key={`${r.act}-${r.number}`}>
      {i > 0 && WORDS[language].and}
      <Link lang="en" href={lawHref(r.act, r.number)} className="underline underline-offset-4">
        <ProvisionName p={r} />
      </Link>
    </Fragment>
  ));
}

// The warnings a Provision carries wherever it is shown: a repealed one points to
// the law that replaced it, a model Act's is not law in force by itself, and a note
// says which part of one is not in force or has no effect yet, that a later Act, rule or order
// changes its effect, or that a court has struck part of it down.
export function ProvisionNotes({
  provision,
  language = "en",
}: {
  provision: Pick<Provision, "act" | "status" | "superseded_by" | "note">;
  language?: Language;
}) {
  const words = WORDS[language];
  return (
    <>
      {provision.status === "repealed" && (
        <p role="note" className="measure text-redtape">
          {words.wasRepealed(repealDate(provision.act, language))}
          {provision.superseded_by && (
            <> {words.currentLaw(<RefLinks value={provision.superseded_by} language={language} />)}</>
          )}
        </p>
      )}
      {provision.status === "model" && (
        <p role="note" className="border-l-4 border-warn-border bg-warn-bg px-3 py-2 text-warn">
          <span className="measure block">{words.modelAct}</span>
        </p>
      )}
      {provision.note && (
        <p role="note" className="border-l-4 border-warn-border bg-warn-bg px-3 py-2 text-warn">
          <span className="measure block">
            {words.note}: <span lang="en">{provision.note}</span>
          </span>
        </p>
      )}
    </>
  );
}

// Says which older Provision an in-force one replaced, and when that one was repealed, if the
// date is known.
export function ReplacesNote({ supersedes, language = "en" }: { supersedes: string; language?: Language }) {
  const dates = new Set(parseRefs(supersedes).map((r) => repealDate(r.act, language)));
  const [date] = dates.size === 1 ? dates : [null];
  return (
    <p className="text-muted">
      {WORDS[language].replaces(<RefLinks value={supersedes} language={language} />, date)}
    </p>
  );
}
