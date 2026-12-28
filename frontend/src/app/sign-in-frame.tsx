import { ClerkFailed, ClerkLoading } from "@clerk/nextjs";
import Link from "next/link";
import { Suspense } from "react";
import AskedQuery from "./asked-query";
import ThemeToggle from "./theme-toggle";
import { EQUALITY, lawHref } from "@/lib/corpus";
import { provisionName } from "@/lib/provision-names";

// The page around Clerk's sign-in and sign-up forms: the form beside a leaf of the Constitution,
// set large. It has no AccountNav, which would offer to sign in. On phones the form comes first.
export default function SignInFrame({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className="flex items-center gap-x-5 border-b border-rule px-4 py-1 sm:px-8">
        <p className="condensed mr-auto text-2xl">
          <Link href="/" className="inline-flex min-h-11 items-center">
            LegalLens
          </Link>
        </p>
        <Link
          href="/law"
          className="inline-flex min-h-11 items-center text-sm underline decoration-rule underline-offset-4 hover:decoration-ink"
        >
          Browse the law
        </Link>
        <ThemeToggle />
      </header>
      {/* 65:35. Below 1280px the form's column stops at 28rem, the least it can work in. */}
      <div className="grid flex-1 lg:grid-cols-[minmax(0,65fr)_minmax(28rem,35fr)]">
        <main className="flex flex-col px-4 py-10 sm:px-8 lg:order-last lg:justify-center lg:px-12">
          <div className="mx-auto flex w-full max-w-[25rem] flex-col lg:max-w-[34rem] gap-8">
            {/* The address is only known per request, so what reads it waits inside Suspense. */}
            <Suspense>
              <AskedQuery />
            </Suspense>
            <Suspense fallback={<FormPlaceholder />}>{children}</Suspense>
          </div>
        </main>
        <ConstitutionLeaf />
      </div>
    </>
  );
}

// Holds the form's height, so the page does not jump when Clerk has loaded. If it cannot load,
// says so.
export function FormPlaceholder() {
  return (
    <div className="min-h-[26rem]">
      <ClerkLoading>
        <p className="text-muted">Loading the form…</p>
      </ClerkLoading>
      <ClerkFailed>
        <p role="alert" className="border-l-2 border-redtape pl-4 text-redtape">
          The form could not load. Check your connection, turn off any blocker for this site, and reload the page.
        </p>
      </ClerkFailed>
    </div>
  );
}

// A Provision typeset as in a bare act, its number in the margin, or above the text where the
// leaf is narrow. It carries no Trust label: it is
// not the answer to anything the visitor asked.
function ConstitutionLeaf() {
  return (
    <aside
      aria-label="From the Constitution of India"
      className="flex flex-col justify-center border-t border-rule bg-ledger px-4 py-12 sm:px-8 lg:border-t-0 lg:border-r lg:px-12"
    >
      <figure className="grid gap-x-8 gap-y-5 sm:grid-cols-[auto_minmax(0,1fr)] lg:grid-cols-1 xl:grid-cols-[auto_minmax(0,1fr)]">
        <p aria-hidden="true" className="condensed text-[7rem] sm:-mt-3 sm:border-r sm:border-rule sm:pr-8 sm:text-[9rem] lg:border-r-0 xl:border-r xl:text-[12rem] 2xl:text-[14rem]">
          {EQUALITY.number}.
        </p>
        <div className="flex flex-col gap-5 sm:pt-3">
          <p className="font-serif text-xl italic">{EQUALITY.marginalNote}</p>
          <blockquote className="max-w-[24ch] font-serif text-[1.75rem] leading-[1.35] xl:text-[2.25rem] 2xl:text-[2.75rem]">
            {EQUALITY.text}
          </blockquote>
          <figcaption>
            <Link
              href={lawHref(EQUALITY.act, EQUALITY.number)}
              className="inline-flex min-h-11 items-center text-sm text-muted underline underline-offset-4 hover:text-ink"
            >
              {provisionName(EQUALITY)}
            </Link>
          </figcaption>
        </div>
      </figure>
    </aside>
  );
}
