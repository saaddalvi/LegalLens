import { WORDS } from "@/lib/answer-words";
import type { Language } from "@/lib/ask-types";
import type { TrustLabel } from "@/lib/trust-labels";

// A Trust label, drawn as a stamp-pad impression. `press` plays the stamping
// animation once, when an answer settles.
export default function Stamp({
  trust,
  press = false,
  large = false,
  language = "en",
}: {
  trust: TrustLabel;
  press?: boolean;
  large?: boolean;
  language?: Language;
}) {
  const size = large ? "stamp-large text-lg" : "text-sm";
  return (
    <span data-trust={trust} className={`stamp ${size} ${press ? "stamp-in" : ""}`}>
      {WORDS[language].trust[trust]}
    </span>
  );
}
