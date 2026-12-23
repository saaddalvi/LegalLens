import type { TrustLabel } from "./trust-labels";

// The shapes the backend returns from /ask and /ask/stream.
export type Citation = {
  act: string;
  chapter: string;
  number: string;
  status: "in_force" | "repealed" | "model";
  text: string;
  superseded_by: string | null;
  supersedes: string | null;
};

export type FallbackSource = { title: string; url: string; snippet: string };

// One paragraph of an answer, with the sources it rests on: Provisions, numbers of the user's
// Contract's Clauses, and urls of web sources.
export type Point = {
  text: string;
  citations: { act: string; number: string }[];
  clauses: string[];
  web: string[];
};

export type AskResponse = {
  response_type: "answer" | "refusal";
  refusal_reason: string | null;
  suggested_reformulation: string | null;
  answer: string;
  answer_language: string;
  trust_label: TrustLabel;
  citations: Citation[];
  fallback_sources: FallbackSource[];
  // Absent from an answer saved before Points were recorded, and empty for a refusal.
  points?: Point[];
};

// A Provision as the backend stores it. A Citation is one, quoted in an answer.
export type Provision = Citation;

// What /acts, /acts/{act} and /provision/{act}/{number} return.
export type ActSummary = { act: string; provisions: number };

export type ProvisionSummary = {
  number: string;
  chapter: string;
  status: Citation["status"];
  snippet: string;
};

export type ActIndex = { act: string; provisions: ProvisionSummary[] };
