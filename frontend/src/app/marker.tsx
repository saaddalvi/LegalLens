// The numbers that tie a Point to its sources: a Marker at the end of the Point, and the same
// number beside the source. Violet means checked against the Corpus, so only a Provision's is
// violet; a Clause's or a web source's is in ink.

function NumberBox({ n, checked }: { n: number; checked: boolean }) {
  return (
    <span
      className={`inline-flex h-[1.125rem] min-w-[1.125rem] items-center justify-center rounded-sm border px-1 font-sans text-xs leading-none font-semibold no-underline ${
        checked
          ? "border-stamp/60 text-stamp group-hover/marker:border-stamp"
          : "border-muted/60 text-ink group-hover/marker:border-ink"
      } group-hover/marker:bg-ledger`}
    >
      {n}
    </span>
  );
}

// The number beside a source. Screen readers skip it: a Marker already gives them the name.
export function SourceNumber({ n, checked = false }: { n: number; checked?: boolean }) {
  return (
    <span aria-hidden="true" className="mr-2 shrink-0">
      <NumberBox n={n} checked={checked} />
    </span>
  );
}

// `checked` says the source is a Provision.
export type MarkerSource = { n: number; name: string; checked: boolean; onPress: () => void };

function Marker({ source: { n, name, checked, onPress } }: { source: MarkerSource }) {
  return (
    <button
      type="button"
      lang="en"
      aria-label={`Source ${n}: ${name}`}
      onClick={onPress}
      className="group/marker inline-flex min-h-6 min-w-6 cursor-pointer items-center justify-center align-middle focus-visible:outline-offset-0!"
    >
      <NumberBox n={n} checked={checked} />
    </button>
  );
}

// A Point's Markers, drawn straight after its last word. The word joiner (U+2060) holds the
// first to that word, whatever it ends with: a no-break space would not hold after the Hindi
// "।". The rest may wrap, so that a long run fits a phone.
export function Markers({ sources: [first, ...rest] }: { sources: MarkerSource[] }) {
  if (!first) return null;
  return (
    <>
      <span className="pl-0.5 whitespace-nowrap">
        {"\u2060"}
        <Marker source={first} />
      </span>
      {rest.map((source) => (
        <Marker key={source.n} source={source} />
      ))}
    </>
  );
}
