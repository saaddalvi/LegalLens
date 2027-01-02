// Kept out of corpus.ts, which the landing and sign-in pages load in the browser: what is said
// around an answer, in both languages, would come with it.
import { WORDS } from "./answer-words";
import type { Language } from "./ask-types";
import { REPLACED_BY } from "./corpus";

// The day an Act was repealed, for the three old criminal codes only (mirrors the backend's
// repeal_date). Other repealed Provisions have other dates, so none is given for them.
export const repealDate = (act: string, language: Language = "en"): string | null =>
  act in REPLACED_BY ? WORDS[language].repealDay : null;
