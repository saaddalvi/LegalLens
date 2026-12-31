// What LegalLens says around an answer, in the language of its Query: how far to trust it, its
// sources, a refusal, and what went wrong. The page around the conversation is in English.
//
// Each entry is a whole sentence or label, as the two languages order their words differently.
// `Words` is what both must have, so a message added in one alone does not compile.
//
// The Hindi keeps the backend's terms (STAGE_LABELS in ask/answering.py): उद्धरण for a Citation,
// कानून for the law. A Provision is प्रावधान.

import type { ReactNode } from "react";
import type { Language, Provision } from "./ask-types";
import { TRUST_EXPLANATION, TRUST_TEXT, type TrustLabel } from "./trust-labels";

type Words = {
  trust: Record<TrustLabel, string>;
  // Said under a Trust label whose support is weaker than statute text alone, so that a reader
  // learns it before reading the answer.
  trustNote: Record<TrustLabel, string | null>;
  // The check is that each cited Provision is in the Corpus, and no more, so it does not say that
  // the answer was checked.
  found: (provisions: number) => string;
  disclaimer: string;
  answer: string;
  question: string;
  youAsked: string;
  // Beside a repealed Provision named in the answer: "(repealed, now BNS 103)".
  repealed: string;
  now: string;
  and: string;

  // Names a Marker to a screen reader: "Source 1: Bharatiya Nyaya Sanhita, Section 103".
  source: (n: number, name: string) => string;
  sources: string;
  // "Sources: 2 Citations, 1 web source"
  sourcesOf: (citations: number, web: number) => string;
  countRepealed: (n: number) => string;
  closeSources: string;
  close: string;
  citations: string;
  webSources: string;
  // Said once above the Citations, when the law is not in the reader's language.
  lawLanguage: string | null;
  showText: string;
  hideText: string;
  openProvision: string;
  status: Record<Provision["status"], string>;
  repealDay: string; // of the three old criminal codes
  wasRepealed: (day: string | null) => string;
  currentLaw: (law: ReactNode) => ReactNode;
  modelAct: string;
  note: string; // before LegalLens's note on a Provision, which is in English
  replaces: (law: ReactNode, repealedOn: string | null) => ReactNode;

  copy: string;
  copied: string;
  notCopied: string;
  // After a Provision's name in the copied text.
  repealedCopied: (day: string | null, now: string | null) => string;
  modelCopied: string;

  refusal: string;
  refusalTitle: string;
  suggested: string;
  askSuggested: string;

  // Name, to a screen reader, the Stages and the message that the reply has arrived.
  progress: string;
  notice: string;
  starting: string;
  stageDone: string;
  stageRunning: string;
  stageFailed: string;
  answerReady: string;
  answerRefused: string;
  answerUnsupported: string;

  tryAgain: string;
  signInAgain: string;
  sessionEnded: string;
  signInUnconfirmed: string;
  conversationGone: string;
  unreachable: string;
  tooMany: string;
  tooManyFor: (wait: string) => string;
  wait: (hours: number, minutes: number) => string;
  invalid: string;
  unavailable: string;
  failed: string;
};

const count = (n: number, noun: string) => `${n} ${noun}${n === 1 ? "" : "s"}`;
const listed = (parts: (string | false)[], separator: string) => parts.filter(Boolean).join(separator);

const en: Words = {
  trust: TRUST_TEXT,
  trustNote: { ...TRUST_EXPLANATION, corpus: null },
  found: (n) =>
    n === 1
      ? "1 Provision found in the statute text. Read it to check this answer."
      : `${n} Provisions found in the statute text. Read them to check this answer.`,
  disclaimer: "For information only, not legal advice. Consult a qualified lawyer about your situation.",
  answer: "Answer",
  question: "Question",
  youAsked: "You asked:",
  repealed: "repealed",
  now: "now",
  and: " and ",

  source: (n, name) => `Source ${n}: ${name}`,
  sources: "Sources",
  sourcesOf: (citations, web) =>
    `Sources: ${listed([citations > 0 && count(citations, "Citation"), web > 0 && count(web, "web source")], ", ")}`,
  countRepealed: (n) => `${n} repealed`,
  closeSources: "Close sources",
  close: "Close",
  citations: "Citations",
  webSources: "Web sources",
  lawLanguage: null,
  showText: "Show text",
  hideText: "Hide text",
  openProvision: "Open full Provision",
  status: { in_force: "in force", repealed: "repealed", model: "model Act, not in force by itself" },
  repealDay: "1 July 2024",
  wasRepealed: (day) => `This Provision ${day ? `was repealed on ${day}` : "has been repealed"}.`,
  currentLaw: (law) => <>The current law is {law}.</>,
  modelAct:
    "This is a model Act, a template that States may adopt. It is not law in force by itself. Your State's own law may differ, so check it.",
  note: "Note",
  replaces: (law, day) => (
    <>
      Replaces {law}
      {day && `, repealed on ${day}`}.
    </>
  ),

  copy: "Copy answer",
  copied: "Copied",
  notCopied: "Could not copy",
  repealedCopied: (day, now) => `repealed${day ? ` on ${day}` : ""}${now ? `; now ${now}` : ""}`,
  modelCopied: "model Act, not in force by itself",

  refusal: "Refusal",
  refusalTitle: "LegalLens can't help with that question",
  suggested: "Suggested question",
  askSuggested: "Ask this instead",

  progress: "Progress",
  notice: "Answer notice",
  starting: "Starting…",
  stageDone: "done",
  stageRunning: "in progress",
  stageFailed: "failed",
  answerReady: "Your answer is ready.",
  answerRefused: "LegalLens could not answer that question.",
  answerUnsupported: "LegalLens found no supporting source for that question.",

  tryAgain: "Try again",
  signInAgain: "Sign in again",
  sessionEnded: "Your session has expired. Sign in again to ask your question.",
  signInUnconfirmed: "We could not confirm your sign-in. Please try again.",
  conversationGone:
    "We could not find that conversation. It may have been deleted. Try again to start a new one.",
  unreachable: "We could not reach the LegalLens service. Check your connection and try again.",
  tooMany: "You have asked too many questions in a short time. Please wait a minute and try again.",
  tooManyFor: (wait) => `You have asked too many questions. Please try again in ${wait}.`,
  wait: (h, m) => listed([h > 0 && count(h, "hour"), m > 0 && count(m, "minute")], " "),
  invalid: "That question could not be processed. Please check it and try again.",
  unavailable: "The service is unavailable right now. Please try again shortly.",
  failed: "Something went wrong. Please try again.",
};

const hi: Words = {
  trust: {
    corpus: "कानून के पाठ से",
    fallback: "वेब स्रोतों से (कम भरोसेमंद)",
    corpus_and_fallback: "कानून के पाठ और वेब स्रोतों से",
    none: "समर्थन में कोई स्रोत नहीं मिला",
  },
  trustNote: {
    corpus: null,
    fallback:
      "इस उत्तर में किसी प्रावधान का उद्धरण नहीं है: यह वेब खोज पर आधारित है। स्रोत पढ़ें और इस उत्तर को सावधानी से लें।",
    corpus_and_fallback: "आपके प्रश्न के एक हिस्से का उत्तर कानूनों से है और बाकी वेब स्रोतों से।",
    none: "इस उत्तर के समर्थन में कोई प्रावधान या वेब स्रोत नहीं है। कानून क्या कहता है, यह जानने के लिए इस पर भरोसा न करें।",
  },
  found: (n) =>
    n === 1
      ? "कानून के पाठ में 1 प्रावधान मिला। इस उत्तर को जाँचने के लिए उसे पढ़ें।"
      : `कानून के पाठ में ${n} प्रावधान मिले। इस उत्तर को जाँचने के लिए उन्हें पढ़ें।`,
  disclaimer: "केवल जानकारी के लिए, कानूनी सलाह नहीं। अपनी स्थिति के बारे में किसी योग्य वकील से सलाह लें।",
  answer: "उत्तर",
  question: "प्रश्न",
  youAsked: "आपने पूछा:",
  repealed: "निरस्त",
  now: "अब",
  and: " और ",

  source: (n, name) => `स्रोत ${n}: ${name}`,
  sources: "स्रोत",
  sourcesOf: (citations, web) =>
    `स्रोत: ${listed([citations > 0 && `${citations} उद्धरण`, web > 0 && `${web} वेब स्रोत`], ", ")}`,
  countRepealed: (n) => `${n} निरस्त`,
  closeSources: "स्रोत बंद करें",
  close: "बंद करें",
  citations: "उद्धरण",
  webSources: "वेब स्रोत",
  lawLanguage: "कानून का पाठ अंग्रेज़ी में है।",
  showText: "पाठ दिखाएँ",
  hideText: "पाठ छिपाएँ",
  openProvision: "पूरा प्रावधान खोलें",
  status: { in_force: "लागू", repealed: "निरस्त", model: "मॉडल अधिनियम, अपने आप में लागू नहीं" },
  repealDay: "1 जुलाई 2024",
  wasRepealed: (day) =>
    day ? `यह प्रावधान ${day} को निरस्त किया गया था।` : "यह प्रावधान निरस्त किया जा चुका है।",
  currentLaw: (law) => <>मौजूदा कानून: {law}।</>,
  modelAct:
    "यह एक मॉडल अधिनियम है, यानी एक नमूना जिसे राज्य अपना सकते हैं। यह अपने आप में लागू कानून नहीं है। आपके राज्य का कानून अलग हो सकता है, इसलिए उसे जाँच लें।",
  note: "टिप्पणी",
  replaces: (law, day) => (
    <>
      इसने {law} की जगह ली है{day && `, जो ${day} को निरस्त हुआ`}।
    </>
  ),

  copy: "उत्तर कॉपी करें",
  copied: "कॉपी हो गया",
  notCopied: "कॉपी नहीं हो सका",
  repealedCopied: (day, now) => `${day ? `${day} को ` : ""}निरस्त${now ? `; अब ${now}` : ""}`,
  modelCopied: "मॉडल अधिनियम, अपने आप में लागू नहीं",

  refusal: "उत्तर नहीं दिया गया",
  refusalTitle: "LegalLens इस प्रश्न में मदद नहीं कर सकता",
  suggested: "सुझाया गया प्रश्न",
  askSuggested: "इसकी जगह यह पूछें",

  progress: "प्रगति",
  notice: "उत्तर की सूचना",
  starting: "शुरू हो रहा है…",
  stageDone: "पूरा हुआ",
  stageRunning: "जारी है",
  stageFailed: "विफल",
  answerReady: "आपका उत्तर तैयार है।",
  answerRefused: "LegalLens उस प्रश्न का उत्तर नहीं दे सका।",
  answerUnsupported: "LegalLens को उस प्रश्न के समर्थन में कोई स्रोत नहीं मिला।",

  tryAgain: "फिर से कोशिश करें",
  signInAgain: "फिर से साइन इन करें",
  sessionEnded: "आपका सत्र समाप्त हो गया है। अपना प्रश्न पूछने के लिए फिर से साइन इन करें।",
  signInUnconfirmed: "आपके साइन-इन की पुष्टि नहीं हो सकी। कृपया फिर से कोशिश करें।",
  conversationGone:
    "वह बातचीत नहीं मिली। हो सकता है कि उसे हटा दिया गया हो। नई बातचीत शुरू करने के लिए फिर से कोशिश करें।",
  unreachable: "LegalLens की सेवा से संपर्क नहीं हो सका। अपना इंटरनेट कनेक्शन जाँचें और फिर से कोशिश करें।",
  tooMany: "आपने थोड़े समय में बहुत सारे प्रश्न पूछे हैं। कृपया एक मिनट रुककर फिर से कोशिश करें।",
  tooManyFor: (wait) => `आपने बहुत सारे प्रश्न पूछे हैं। कृपया ${wait} बाद फिर से कोशिश करें।`,
  wait: (h, m) => listed([h > 0 && `${h} घंटे`, m > 0 && `${m} मिनट`], " "),
  invalid: "इस प्रश्न पर काम नहीं हो सका। कृपया इसे जाँचें और फिर से कोशिश करें।",
  unavailable: "सेवा अभी उपलब्ध नहीं है। कृपया थोड़ी देर बाद फिर से कोशिश करें।",
  failed: "कुछ गड़बड़ हो गई। कृपया फिर से कोशिश करें।",
};

export const WORDS: Record<Language, Words> = { en, hi };

// The language of an answer, as the backend names it.
export const languageOf = (code: string): Language => (code === "hi" ? "hi" : "en");
