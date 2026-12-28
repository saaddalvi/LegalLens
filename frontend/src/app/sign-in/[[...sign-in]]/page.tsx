import { SignIn } from "@clerk/nextjs";
import type { Metadata } from "next";
import { CLERK_PAGE_APPEARANCE } from "../../clerk-look";
import SignInFrame, { FormPlaceholder } from "../../sign-in-frame";

export const metadata: Metadata = {
  title: "Sign in | LegalLens",
  description: "Sign in to ask about Indian law in English or Hindi.",
};

// Catches every address below it too: Clerk gives its later steps, and the way back from Google,
// addresses of their own.
export default function SignInPage() {
  return (
    <SignInFrame>
      <SignIn appearance={CLERK_PAGE_APPEARANCE} fallback={<FormPlaceholder />} />
    </SignInFrame>
  );
}
