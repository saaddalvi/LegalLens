// How a Provision is named: on screen, as a key, and in the references the backend stores.
//
// act-names.json is this app's copy of ACT_ALIASES in backend/src/legallens/law/refs.py, since
// the two are deployed apart. A backend test (test_frontend_names.py) fails when they differ.

import actNames from "./act-names.json";

export type ActName = keyof typeof actNames;

// The names people use for each Act, in lower case.
export const ACT_ALIASES: Record<ActName, string[]> = actNames;

// The only Act whose Provisions are Articles.
export const CONSTITUTION = "Constitution of India";

export type ProvisionKey = { act: string; number: string };

export function provisionKey(c: ProvisionKey): string {
  return `${c.act}|${c.number.toUpperCase()}`;
}

// A Provision's name as a Citation gives it: "Indian Contract Act, Section 74".
export function provisionName(p: ProvisionKey): string {
  return `${p.act}, ${p.act === CONSTITUTION ? "Article" : "Section"} ${p.number}`;
}

const SHORT_NAMES: Record<string, string> = {
  "Bharatiya Nyaya Sanhita": "BNS",
  "Bharatiya Nagarik Suraksha Sanhita": "BNSS",
  "Bharatiya Sakshya Adhiniyam": "BSA",
};

// A Provision's name short enough to sit inside a sentence: "BNS 318".
export function shortProvisionName(p: ProvisionKey): string {
  return SHORT_NAMES[p.act] ? `${SHORT_NAMES[p.act]} ${p.number}` : provisionName(p);
}

// References to Provisions as the backend stores them in `superseded_by` and `supersedes`:
// "<Act> <number>", "; "-separated when there are several.
export function parseRefs(value: string | null): ProvisionKey[] {
  if (!value) return [];
  return value.split("; ").flatMap((ref) => {
    const at = ref.lastIndexOf(" ");
    return at > 0 ? [{ act: ref.slice(0, at), number: ref.slice(at + 1) }] : [];
  });
}
