import type { Language } from "./ask-types";

// The language the backend will detect for a Query, so Stage labels can be marked up with it.
export function detectedLang(q: string): Language {
  const letters = [...q].filter((c) => /\p{L}/u.test(c));
  const deva = letters.filter((c) => /[\u0900-\u097F]/.test(c)).length;
  return deva * 2 > letters.length ? "hi" : "en";
}
