// The numbers that tie a Point to its sources: a Marker at the end of the Point, and the same
// number beside the source. Violet means checked against the Corpus, so only a Provision's is
// violet; a web source's is in ink. The source being read has its number filled in, in both places.

// The element id of a web source in the sources panel.
export const webSourceId = (n: number) => `web-source-${n}`;

function NumberBox({ n, checked, active }: { n: number; checked: boolean; active: boolean }) {
  const ink = checked
    ? active
      ? "border-stamp bg-stamp text-paper"
      : "border-stamp/60 text-stamp group-hover/marker:border-stamp group-hover/marker:bg-ledger"
    : active
      ? "border-ink bg-ink text-paper"
      : "border-muted/60 text-ink group-hover/marker:border-ink group-hover/marker:bg-ledger";
  return (
    <span
      className={`inline-flex h-[1.125rem] min-w-[1.125rem] items-center justify-center rounded-sm border px-1 font-sans text-xs leading-none font-semibold no-underline ${ink}`}
    >
      {n}
    </span>
  );
}

// The number beside a source. Screen readers skip it: a Marker already gives them the name.
export function SourceNumber({
  n,
  checked = false,
  active = false,
}: {
  n: number;
  checked?: boolean;
  active?: boolean;
}) {
  return (
    <span aria-hidden="true" className="mr-2 shrink-0">
      <NumberBox n={n} checked={checked} active={active} />
    </span>
  );
}

// `checked` says the source is a Provision, and `active` that it is the one being read. `onPress`
// is given the Marker, which is where the reader comes back to.
export type MarkerSource = {
  n: number;
  // What a screen reader calls the Marker.
  label: string;
  checked: boolean;
  active: boolean;
  onPress: (from: HTMLElement) => void;
};

function Marker({ source: { n, label, checked, active, onPress } }: { source: MarkerSource }) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-current={active || undefined}
      onClick={(e) => onPress(e.currentTarget)}
      className="group/marker inline-flex min-h-6 min-w-6 cursor-pointer items-center justify-center align-middle focus-visible:outline-offset-0!"
    >
      <NumberBox n={n} checked={checked} active={active} />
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
