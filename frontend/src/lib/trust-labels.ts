export type TrustLabel =
  | "corpus"
  | "fallback"
  | "corpus_and_fallback"
  | "none";

// The English wording of the Trust labels, for answers and the landing page. The Hindi is in
// answer-words.tsx.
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
