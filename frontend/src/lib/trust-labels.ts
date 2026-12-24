export type TrustLabel =
  | "corpus"
  | "fallback"
  | "corpus_and_fallback"
  | "none";

// One source of the Trust label wording: shown on answers and explained on the landing page.
export const TRUST_TEXT: Record<TrustLabel, string> = {
  corpus: "From statute text",
  fallback: "From web sources (less reliable)",
  corpus_and_fallback: "From statute text and web sources",
  none: "No supporting source found",
};

export const TRUST_EXPLANATION: Record<TrustLabel, string> = {
  corpus: "The answer cites Provisions in the Corpus, and each Citation was checked against it.",
  fallback:
    "No Provision is cited for this answer: it draws on web search. Read the sources and treat it with care.",
  corpus_and_fallback:
    "The statutes cover part of your question and web sources fill the rest.",
  none: "No Provision or web source backs this reply. Do not rely on it for what the law says.",
};

// Labels whose support is weaker than statute text alone: the answer page says
// what they mean in a line, so a reader learns it before reading the answer.
export const TRUST_NEEDS_EXPLANATION: ReadonlySet<TrustLabel> = new Set<TrustLabel>([
  "fallback",
  "corpus_and_fallback",
  "none",
]);
