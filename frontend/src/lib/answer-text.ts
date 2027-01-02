import { readAnswer } from "./answer-reading";
import { languageOf, WORDS } from "./answer-words";
import type { AskResponse, Citation, Language } from "./ask-types";
import { lawHref } from "./corpus";
import { parseRefs, provisionName } from "./provision-names";
import { provisionText } from "./provision-text";
import { repealDate } from "./repeal-date";

// A value that is not a reference is shown as it is, as on screen.
const refs = (value: string, language: Language) =>
  parseRefs(value).map(provisionName).join(WORDS[language].and) || value;

const indent = (text: string) =>
  text
    .split("\n")
    .map((line) => `  ${line}`)
    .join("\n");

// The warning of a Provision's Status: that it is repealed, with the date, if it is known, and
// what replaced it, if anything did; or that it is a model Act's.
function statusWarning(c: Citation, language: Language): string {
  const words = WORDS[language];
  if (c.status === "model") return ` (${words.modelCopied})`;
  if (c.status !== "repealed") return "";
  const now = c.superseded_by && refs(c.superseded_by, language);
  return ` (${words.repealedCopied(repealDate(c.act, language), now)})`;
}

// What is said beside a Provision's name: the warning of its Status, then its note.
function warning(c: Citation, language: Language): string {
  const note = c.note ? ` (${WORDS[language].note}: ${c.note})` : "";
  return statusWarning(c, language) + note;
}

// A source's place in its list: its number, or a dash when no Point names it.
const bullet = (number: number | undefined) => (number === undefined ? "-" : `[${number}]`);

// A Citation in full: its name and warning, the Provision's words, and where to read it.
function citationBlock(c: Citation, mark: string, origin: string, language: Language): string {
  return [
    `${mark} ${provisionName(c)}${warning(c, language)}`,
    indent(provisionText(c.text)),
    `  ${origin}${lawHref(c.act, c.number)}`,
  ].join("\n");
}

// An answer as plain text for pasting into a message or an email: the question, the Trust
// label, the answer, the Citations it rests on in their own words, web sources, and the
// disclaimer, so that the caveat travels with it. LegalLens's own words are in the answer's
// language. Each Point ends with the numbers of its sources, which the lists repeat.
// `origin` is this site's address, for the links to the Provisions.
export function answerAsText(
  result: AskResponse,
  { query, origin }: { query: string; origin: string },
): string {
  const language = languageOf(result.answer_language);
  const words = WORDS[language];
  const label = words.trust[result.trust_label];
  const note = words.trustNote[result.trust_label];
  const { paragraphs, citations, web } = readAnswer(result);
  const parts = [
    `${words.question}: ${query}`,
    note ? `${label}\n${note}` : label,
    ...paragraphs.map((p) => [p.text, ...p.sources.map((s) => bullet(s.n))].join(" ")),
  ];
  if (citations.length > 0)
    parts.push(
      [`${words.citations}:`, ...citations.map(({ item, n }) => citationBlock(item, bullet(n), origin, language))].join("\n"),
    );
  if (web.length > 0)
    parts.push(
      [`${words.webSources}:`, ...web.map(({ item, n }) => `${bullet(n)} ${item.title} (${item.url})`)].join("\n"),
    );
  parts.push(words.disclaimer);
  return parts.join("\n\n");
}
