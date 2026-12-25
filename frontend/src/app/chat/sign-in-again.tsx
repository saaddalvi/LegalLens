"use client";

import { SignInButton } from "@clerk/nextjs";
import { BUTTON_CLASS } from "../ask-box";
import { WORDS } from "@/lib/answer-words";
import type { Language } from "@/lib/ask-types";

// What to say when the service answers 401. `ended` is for a session that is over: it says so, and
// what signing in again is for.
export function sessionMessage(isSignedIn: boolean | undefined, ended: string, language: Language = "en"): string {
  return isSignedIn === false ? ended : WORDS[language].signInUnconfirmed;
}

// Signs in over the page, then goes to `returnTo`.
export default function SignInAgain({ returnTo, language = "en" }: { returnTo: string; language?: Language }) {
  return (
    <SignInButton mode="modal" forceRedirectUrl={returnTo} signUpForceRedirectUrl={returnTo}>
      <button type="button" className={BUTTON_CLASS}>
        {WORDS[language].signInAgain}
      </button>
    </SignInButton>
  );
}
