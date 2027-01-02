// Kept out of corpus.ts: the Act page needs only this in the browser.

// The page that shows an Act's Provisions, or one Provision in full. Names go in
// the address as they are written in the Corpus, encoded.
export const lawHref = (act: string, number?: string) =>
  `/law/${encodeURIComponent(act)}${number === undefined ? "" : `/${encodeURIComponent(number)}`}`;
