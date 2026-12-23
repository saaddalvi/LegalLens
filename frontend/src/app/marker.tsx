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

// A Point's Markers, drawn straight after its last word. The word joiner (U+2060) holds them to
// that word, whatever it ends with: a no-break space would not hold after the Hindi "।".
export function Markers({ sources }: { sources: MarkerSource[] }) {
  if (sources.length === 0) return null;
  return (
    <span className="whitespace-nowrap">
      {"\u2060"}
      {sources.map(({ n, name, checked, onPress }) => (
        <button
          key={n}
          type="button"
          lang="en"
          aria-label={`Source ${n}: ${name}`}
          onClick={onPress}
          className="group/marker inline-flex min-h-6 min-w-6 cursor-pointer items-center justify-center align-middle first:ml-0.5 focus-visible:outline-offset-0!"
        >
          <NumberBox n={n} checked={checked} />
        </button>
      ))}
    </span>
  );
}
