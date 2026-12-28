import type { ClerkProvider } from "@clerk/nextjs";

type ProviderProps = React.ComponentProps<typeof ClerkProvider>;

const FOCUS = { outline: "2px solid var(--stamp)", outlineOffset: "0", boxShadow: "none" };
const OUTLINED = { border: "1px solid var(--rule)", boxShadow: "none" };
// The landing page's field: a ledger inset over a heavy ink rule.
const RULED = { borderWidth: "0 0 2px", borderStyle: "solid", borderColor: "var(--ink)", borderRadius: "4px 4px 0 0", boxShadow: "none" };
const LINK = {
  color: "var(--ink)",
  fontWeight: 500,
  textDecoration: "underline",
  textUnderlineOffset: "4px",
  "&:hover": { color: "var(--ink)" },
};

// Clerk's sign-in and sign-up in LegalLens's paper and ink, on their pages and in the "Sign in
// again" window alike. The colours are the theme's own properties, so they follow it into dark.
// These are style objects, not classes, because Clerk's own styles would win over Tailwind's. Its
// borders and shadows hang on attributes as well, and only a repeated class (`&&&&`) outranks them.
const LOOK = {
  variables: {
    colorPrimary: "var(--ink)",
    colorPrimaryForeground: "var(--ink-contrast)",
    colorForeground: "var(--ink)",
    colorMutedForeground: "var(--muted)",
    colorMuted: "var(--ledger)",
    colorNeutral: "var(--ink)",
    colorBackground: "var(--paper)",
    colorInput: "var(--ledger)",
    colorInputForeground: "var(--ink)",
    colorBorder: "var(--rule)",
    colorDanger: "var(--redtape)",
    colorRing: "var(--stamp)",
    fontFamily: "var(--font-sans)",
    fontSize: "1rem",
    borderRadius: "4px",
  },
  elements: {
    header: { textAlign: "left", alignItems: "flex-start", gap: "0.5rem" },
    // The .condensed heading of every other page.
    headerTitle: {
      fontSize: "2.25rem",
      fontWeight: 700,
      fontStretch: "78%",
      letterSpacing: "-0.005em",
      lineHeight: 1.02,
    },
    headerSubtitle: { marginTop: "0.5rem", fontSize: "1rem", lineHeight: 1.5 },
    socialButtonsBlockButton: {
      minHeight: "2.75rem",
      "&&&&": OUTLINED,
      "&&&&:hover": { backgroundColor: "transparent", borderColor: "var(--ink)" },
      "&&&&:focus-visible": FOCUS,
    },
    socialButtonsBlockButtonText: { fontSize: "1rem", fontWeight: 600, color: "var(--ink)" },
    dividerLine: { backgroundColor: "var(--rule)" },
    formFieldLabel: { fontSize: "1rem", fontWeight: 500 },
    formFieldInput: {
      minHeight: "2.75rem",
      padding: "0.5rem 0.75rem",
      fontSize: "1rem",
      "&&&&": RULED,
      "&&&&:focus": FOCUS,
      "&&&&[aria-invalid='true']": { borderBottomColor: "var(--redtape)" },
    },
    otpCodeFieldInput: {
      "&&&&": { ...RULED, backgroundColor: "var(--ledger)" },
      "&&&&:focus, &&&&[data-focus-within='true']": FOCUS,
    },
    formButtonPrimary: {
      minHeight: "2.75rem",
      fontSize: "1rem",
      fontWeight: 600,
      "&&&&": { boxShadow: "none" },
      "&&&&::after": { display: "none" },
      "&&&&:hover": { backgroundColor: "color-mix(in srgb, var(--ink) 85%, transparent)" },
      "&&&&:focus-visible": { ...FOCUS, outlineOffset: "3px" },
    },
    buttonArrowIcon: { display: "none" },
    formFieldAction: LINK,
    formResendCodeLink: LINK,
    identityPreviewEditButton: LINK,
    backLink: LINK,
    alternativeMethodsBlockButton: { minHeight: "2.75rem", "&&&&": OUTLINED },
    // The email address in the later steps, on the heading's left edge.
    identityPreview: { "&&&&": { marginInline: 0, paddingInline: 0, justifyContent: "flex-start" } },
    footer: { "&&&&": { alignItems: "flex-start" } },
    footerAction: { marginInline: 0 },
    footerItem: { width: "auto", paddingInline: 0 },
    footerActionText: { fontSize: "1rem" },
    footerActionLink: { ...LINK, fontSize: "1rem" },
  },
} satisfies NonNullable<ProviderProps["appearance"]>["signIn"];

// Only the sign-in screens: the user menu keeps Clerk's look.
export const CLERK_APPEARANCE: ProviderProps["appearance"] = { signIn: LOOK, signUp: LOOK };

// On their own pages the forms have no card, and fill the column. In the "Sign in again" window
// they keep Clerk's width.
export const CLERK_PAGE_APPEARANCE = {
  options: { elevation: "flush" },
  elements: {
    rootBox: { width: "100%" },
    cardBox: { "&&&&": { width: "100%", maxWidth: "none" } },
  },
} satisfies NonNullable<ProviderProps["appearance"]>["signIn"];

export const CLERK_WORDS: ProviderProps["localization"] = {
  signIn: {
    start: {
      title: "Sign in to LegalLens",
      subtitle: "Ask about Indian law and come back to your saved conversations.",
      actionText: "New to LegalLens?",
      actionLink: "Create an account",
    },
  },
  signUp: {
    start: {
      title: "Create your account",
      subtitle: "Ask about Indian law and keep your conversations.",
    },
  },
};
