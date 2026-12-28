import { SignUp } from "@clerk/nextjs";
import type { Metadata } from "next";
import { CLERK_PAGE_APPEARANCE } from "../../clerk-look";
import SignInFrame, { FormPlaceholder } from "../../sign-in-frame";

export const metadata: Metadata = {
  title: "Create your account | LegalLens",
  description: "Create an account to ask about Indian law in English or Hindi.",
};

// Catches every address below it too, as the sign-in page does.
export default function SignUpPage() {
  return (
    <SignInFrame>
      <SignUp appearance={CLERK_PAGE_APPEARANCE} fallback={<FormPlaceholder />} />
    </SignInFrame>
  );
}
