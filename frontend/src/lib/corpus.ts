// The Acts in the Corpus, by name (mirrors the backend's ingestion).
export const CORPUS_ACTS = [
  "Constitution of India",
  "Bharatiya Nyaya Sanhita",
  "Bharatiya Nagarik Suraksha Sanhita",
  "Bharatiya Sakshya Adhiniyam",
  "Indian Penal Code",
  "Code of Criminal Procedure",
  "Indian Evidence Act",
  "Indian Contract Act",
  "Consumer Protection Act",
  "Transfer of Property Act",
  "Model Tenancy Act",
  "Code on Wages",
  "Industrial Relations Code",
  "Code on Social Security",
  "Occupational Safety, Health and Working Conditions Code",
] as const;

export const REPEAL_NOTE =
  "The Indian Penal Code, Code of Criminal Procedure and Indian Evidence Act are repealed. Their Provisions point to the replacements in the Bharatiya Nyaya Sanhita (BNS), Bharatiya Nagarik Suraksha Sanhita (BNSS) and Bharatiya Sakshya Adhiniyam (BSA), so you can still ask about an old section number.";

export const EXAMPLE_QUERIES = {
  en: [
    "What rights do I have if I am arrested?",
    "What is the punishment for murder?",
    "I bought a defective product. Where can I file a consumer complaint?",
    "What is the punishment for cheating under IPC 420?",
  ],
  hi: [
    "अगर मुझे गिरफ्तार किया जाए तो मेरे क्या अधिकार हैं?",
    "हत्या की सज़ा क्या है?",
    "मेरी कंपनी समय पर वेतन नहीं दे रही है, कानून क्या कहता है?",
  ],
};

// The landing page's specimen: one Query and the Provision that answers it,
// as typeset in the Gazette (BNS 103(1), checked against bns_gaz.pdf).
export const SPECIMEN = {
  query: "What is the punishment for murder?",
  act: "Bharatiya Nyaya Sanhita",
  number: "103",
  marginalNote: "Punishment for murder.",
  text: "(1) Whoever commits murder shall be punished with death or imprisonment for life, and shall also be liable to fine.",
  repealed: "IPC 302",
  current: "BNS 103",
};

// Short names of the current Acts that replace a repealed one, by Act.
export const REPLACED_BY: Partial<Record<(typeof CORPUS_ACTS)[number], string>> = {
  "Indian Penal Code": "BNS",
  "Code of Criminal Procedure": "BNSS",
  "Indian Evidence Act": "BSA",
};

// The day an Act was repealed, for the three old criminal codes only (mirrors the backend's
// repeal_date). Other repealed Provisions have other dates, so none is given for them.
export const repealDate = (act: string): string | null => (act in REPLACED_BY ? "1 July 2024" : null);

// The longest Query the backend accepts.
export const MAX_QUERY = 2000;

// A Hindi letter takes nine characters in an address, and a server turns down one that is too
// long. Past this length a Query is packed, at under three characters a letter, unless it is
// shorter as it is.
const LONG_ADDRESS = 2000;

// Two bytes a letter, in the characters an address carries unchanged (base64url).
function pack(q: string): string {
  let bytes = "";
  for (let i = 0; i < q.length; i++) {
    const code = q.charCodeAt(i);
    bytes += String.fromCharCode(code >> 8, code & 0xff);
  }
  return btoa(bytes).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
}

function unpack(packed: string): string {
  let q = "";
  try {
    const bytes = atob(packed.replaceAll("-", "+").replaceAll("_", "/"));
    for (let i = 0; i + 1 < bytes.length; i += 2)
      q += String.fromCharCode((bytes.charCodeAt(i) << 8) | bytes.charCodeAt(i + 1));
  } catch {
    // Not base64, so there is no Query to ask. One only cut short still decodes, to a shorter
    // Query, as a cut-short ?q= would.
  }
  return q;
}

// The address that starts an answer to a Query on the asking screen.
export function askHref(q: string): string {
  const plain = `/ask?${new URLSearchParams({ q })}`;
  if (plain.length <= LONG_ADDRESS) return plain;
  const packed = `/ask?packed=${pack(q)}`;
  return packed.length < plain.length ? packed : plain;
}

// The Query in such an address, if it has one.
export function queryOf(search: URLSearchParams): string | undefined {
  const packed = search.get("packed");
  return (packed === null ? search.get("q") : unpack(packed))?.trim() || undefined;
}

// The page that shows an Act's Provisions, or one Provision in full. Names go in
// the address as they are written in the Corpus, encoded.
export const lawHref = (act: string, number?: string) =>
  `/law/${encodeURIComponent(act)}${number === undefined ? "" : `/${encodeURIComponent(number)}`}`;

// A Provision's name as a Citation gives it: "Indian Contract Act, Section 74". The
// Constitution is numbered in Articles.
export const provisionName = (p: { act: string; number: string }) =>
  `${p.act}, ${p.act === "Constitution of India" ? "Article" : "Section"} ${p.number}`;

const SHORT_NAMES: Record<string, string> = {
  "Bharatiya Nyaya Sanhita": "BNS",
  "Bharatiya Nagarik Suraksha Sanhita": "BNSS",
  "Bharatiya Sakshya Adhiniyam": "BSA",
};

// A Provision's name short enough to sit inside a sentence: "BNS 318".
export const shortProvisionName = (p: { act: string; number: string }) =>
  SHORT_NAMES[p.act] ? `${SHORT_NAMES[p.act]} ${p.number}` : provisionName(p);

// Route params arrive from the address, so they may still be encoded; decoding a decoded
// Act name or number changes nothing, as neither contains a "%".
export function decodeParam(value: string): string {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

// A Query that asks about one Provision, for the "ask about this" link on its page.
export function askAboutProvision(act: string, number: string): string {
  return act === "Constitution of India"
    ? `What does Article ${number} of the Constitution of India say?`
    : `What does ${act} ${number} say?`;
}
