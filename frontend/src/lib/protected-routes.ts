// The pages that need a signed-in user: Ask. The landing page and /law stay public so that
// anyone can learn what LegalLens is and follow a shared Citation.
const PROTECTED = /^\/ask(\/|$)/;

export const needsSignIn = (pathname: string): boolean => PROTECTED.test(pathname);
