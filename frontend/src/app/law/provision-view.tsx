import Link from "next/link";
import AskLink from "../ask-link";
import { ProvisionNotes, ReplacesNote } from "../provision-notes";
import { WORDS } from "@/lib/answer-words";
import type { Provision } from "@/lib/ask-types";
import { askAboutProvision, askHref, lawHref } from "@/lib/corpus";
import { provisionName } from "@/lib/provision-names";

// One Provision in full, with the warnings it carries and its place in its Act.
export default function ProvisionView({ provision: p }: { provision: Provision }) {
  const repealed = p.status === "repealed";
  return (
    <article className="flex flex-col gap-6">
      <nav aria-label="Breadcrumb" className="text-sm text-muted">
        <Link href="/law" className="underline underline-offset-4">
          All Acts
        </Link>
        {" / "}
        <Link href={lawHref(p.act)} className="underline underline-offset-4">
          {p.act}
        </Link>
      </nav>

      <header className="flex flex-col gap-1">
        <h1 className="condensed text-3xl">
          <span className={repealed ? "line-through decoration-redtape decoration-2" : ""}>
            {provisionName(p)}
          </span>
        </h1>
        <p className="text-muted">
          {p.chapter && `${p.chapter}, `}
          {WORDS.en.status[p.status]}
        </p>
      </header>

      <div className="flex flex-col gap-2">
        <ProvisionNotes provision={p} />
        {p.supersedes && <ReplacesNote supersedes={p.supersedes} />}
      </div>

      <blockquote className="break-words bg-ledger px-4 py-3 font-serif text-lg leading-relaxed">
        <p lang="en" className="measure">
          {p.text}
        </p>
      </blockquote>

      <p>
        <AskLink
          href={askHref(askAboutProvision(p.act, p.number))}
          className="underline underline-offset-4"
        >
          Ask LegalLens about this Provision
        </AskLink>
      </p>
    </article>
  );
}
