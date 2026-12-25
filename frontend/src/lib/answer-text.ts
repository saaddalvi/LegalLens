import { readAnswer } from "./answer-reading";
import type { AskResponse, Citation } from "./ask-types";
import { lawHref, repealDate } from "./corpus";
import { parseRefs, provisionName } from "./provision-names";
import { provisionText } from "./provision-text";
import { TRUST_EXPLANATION, TRUST_NEEDS_EXPLANATION, TRUST_TEXT } from "./trust-labels";

// Shown with every answer and carried along when one is copied, so the caveat travels
// with the text.
export const DISCLAIMER =
  "For information only, not legal advice. Consult a qualified lawyer about your situation.";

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
// label, the answer, the Citations it rests on in their own words, web sources, and the
// disclaimer. Each Point ends with the numbers of its sources, which the lists repeat.
// `origin` is this site's address, for the links to the Provisions.
export function answerAsText(
  result: AskResponse,
  { query, origin }: { query: string; origin: string },
): string {
  const label = TRUST_TEXT[result.trust_label];
  const { paragraphs, citations, web } = readAnswer(result);
  const parts = [
    `Question: ${query}`,
    TRUST_NEEDS_EXPLANATION.has(result.trust_label)
      ? `${label}\n${TRUST_EXPLANATION[result.trust_label]}`
      : label,
    ...paragraphs.map((p) => [p.text, ...p.sources.map((s) => bullet(s.n))].join(" ")),
  ];
  if (citations.length > 0)
    parts.push(
      ["Citations:", ...citations.map(({ item, n }) => citationBlock(item, bullet(n), origin))].join("\n"),
    );
  if (web.length > 0)
    parts.push(
      ["Web sources:", ...web.map(({ item, n }) => `${bullet(n)} ${item.title} (${item.url})`)].join("\n"),
    );
  parts.push(DISCLAIMER);
  return parts.join("\n\n");
}
