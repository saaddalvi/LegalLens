import type { AskResponse, Citation } from "./ask-types";
import type { ClauseReference } from "./contract-types";
import { lawHref, provisionName, repealDate } from "./corpus";
import { citationKey, clauseKey, markerNumbers, numberedFirst, pointKeys, webKey } from "./markers";
import { provisionText } from "./provision-text";
import { parseRefs } from "./refs";
import { TRUST_EXPLANATION, TRUST_NEEDS_EXPLANATION, TRUST_TEXT } from "./trust-labels";

// Shown with every answer and carried along when one is copied, so the caveat travels
// with the text.
export const DISCLAIMER =
  "For information only, not legal advice. Consult a qualified lawyer about your situation.";

// Shown wherever Clauses are quoted back: a scanned or converted upload can be misread.
export const CHECK_YOUR_COPY =
  "Clauses are quoted from the text LegalLens read from your upload. Check them against your own copy.";

export const clauseName = (number: string) =>
  number === "0" ? "Recitals and parties" : `Clause ${number}`;

// A value that is not a reference is shown as it is, as on screen.
const refs = (value: string) => parseRefs(value).map(provisionName).join(" and ") || value;

const indent = (text: string) =>
  text
    .split("\n")
    .map((line) => `  ${line}`)
    .join("\n");

// What is said beside a repealed Provision's name: the date, if it is known, and what
// replaced it, if anything did.
function repealedNote(c: Citation): string {
  const date = repealDate(c.act);
  const now = c.superseded_by ? `; now ${refs(c.superseded_by)}` : "";
  return ` (repealed${date ? ` on ${date}` : ""}${now})`;
}

// A source's place in its list: its number, or a dash when no Point names it.
const bullet = (number: number | undefined) => (number === undefined ? "-" : `[${number}]`);

// A Citation in full: its name and warning, the Provision's words, and where to read it.
function citationBlock(c: Citation, mark: string, origin: string): string {
  const note =
    c.status === "repealed"
      ? repealedNote(c)
      : c.status === "model"
        ? " (model Act, not in force by itself)"
        : "";
  return [
    `${mark} ${provisionName(c)}${note}`,
    indent(provisionText(c.text)),
    `  ${origin}${lawHref(c.act, c.number)}`,
  ].join("\n");
}

// An answer as plain text for pasting into a message or an email: the question, the Trust
// label, the answer, the Clauses and Citations it rests on in their own words, web sources,
// and the disclaimer. Each Point ends with the numbers of its sources, which the lists repeat.
// `origin` is this site's address, for the links to the Provisions.
export function answerAsText(
  result: AskResponse & { clause_references?: ClauseReference[] },
  { query, origin }: { query: string; origin: string },
): string {
  const label = TRUST_TEXT[result.trust_label];
  const numbers = markerNumbers(result.points);
  const mark = (key: string) => bullet(numbers.get(key));
  // An answer without Points, saved before they were recorded or with none to record, is
  // copied whole.
  const body = result.points?.length
    ? result.points
        .map((p) => [p.text.trim(), ...pointKeys(p).map(mark)].join(" "))
        .join("\n\n")
    : result.answer.trim();
  const parts = [
    `Question: ${query}`,
    TRUST_NEEDS_EXPLANATION.has(result.trust_label)
      ? `${label}\n${TRUST_EXPLANATION[result.trust_label]}`
      : label,
    body,
  ];
  const clauses = numberedFirst(result.clause_references ?? [], (r) => clauseKey(r.number), numbers);
  if (clauses.length > 0)
    parts.push(
      [
        "From your Contract:",
        CHECK_YOUR_COPY,
        ...clauses.map((r) => `${mark(clauseKey(r.number))} ${clauseName(r.number)}\n${indent(r.text)}`),
      ].join("\n"),
    );
  const citations = numberedFirst(result.citations, citationKey, numbers);
  if (citations.length > 0)
    parts.push(
      ["Citations:", ...citations.map((c) => citationBlock(c, mark(citationKey(c)), origin))].join("\n"),
    );
  const sources = numberedFirst(result.fallback_sources, (s) => webKey(s.url), numbers);
  if (sources.length > 0)
    parts.push(
      ["Web sources:", ...sources.map((s) => `${mark(webKey(s.url))} ${s.title} (${s.url})`)].join("\n"),
    );
  parts.push(DISCLAIMER);
  return parts.join("\n\n");
}
