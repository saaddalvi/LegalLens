// The pages that need a signed-in user: Ask. The landing page and /law stay public so that
// anyone can learn what LegalLens is and follow a shared Citation.
const PROTECTED = /^\/ask(\/|$)/;

export const needsSignIn = (pathname: string): boolean => PROTECTED.test(pathname);

// This app's own sign-in pages. Clerk is told of them in the root layout and in proxy.ts; without
// that it sends visitors to a page on its own site.
export const SIGN_IN_PATH = "/sign-in";
export const SIGN_UP_PATH = "/sign-up";
