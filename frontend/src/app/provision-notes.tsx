import Link from "next/link";
import { Fragment } from "react";
import type { Provision } from "@/lib/ask-types";
import { lawHref, repealDate } from "@/lib/corpus";
import { parseRefs, provisionName } from "@/lib/provision-names";

export const STATUS_TEXT: Record<Provision["status"], string> = {
  in_force: "in force",
  repealed: "repealed",
  model: "model Act, not in force by itself",
};

// "Bharatiya Nyaya Sanhita, Section 103 and Bharatiya Nyaya Sanhita, Section 104", each one a link to
// that Provision. A value that is not a reference is shown as it is.
export function RefLinks({ value }: { value: string }) {
  const refs = parseRefs(value);
  if (refs.length === 0) return value;
  return refs.map((r, i) => (
    <Fragment key={`${r.act}-${r.number}`}>
      {i > 0 && " and "}
      <Link href={lawHref(r.act, r.number)} className="underline underline-offset-4">
        {provisionName(r)}
      </Link>
    </Fragment>
  ));
}

// The warnings a Provision carries wherever it is shown: a repealed one points to
// the law that replaced it, and a model Act's is not law in force by itself.
export function ProvisionNotes({ provision }: { provision: Pick<Provision, "act" | "status" | "superseded_by"> }) {
  const repealed = repealDate(provision.act);
  return (
    <>
      {provision.status === "repealed" && (
        <p role="note" className="measure text-redtape">
          This Provision {repealed ? `was repealed on ${repealed}` : "has been repealed"}
          {provision.superseded_by ? (
            <>
              . The current law is <RefLinks value={provision.superseded_by} />.
            </>
          ) : (
            "."
          )}
        </p>
      )}
      {provision.status === "model" && (
        <p role="note" className="border-l-4 border-warn-border bg-warn-bg px-3 py-2 text-warn">
          <span className="measure block">
            This is a model Act, a template that States may adopt. It is not law in force by
            itself. Your State&apos;s own law may differ, so check it.
          </span>
        </p>
      )}
    </>
  );
}

// Says which older Provision an in-force one replaced, and when that one was repealed, if the
// date is known.
export function ReplacesNote({ supersedes }: { supersedes: string }) {
  const dates = new Set(parseRefs(supersedes).map((r) => repealDate(r.act)));
  const [date] = dates.size === 1 ? dates : [null];
  return (
    <p className="text-muted">
      Replaces <RefLinks value={supersedes} />
      {date && `, repealed on ${date}`}.
    </p>
  );
}
