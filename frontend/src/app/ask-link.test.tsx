import { render } from "@testing-library/react";
import type { ComponentProps } from "react";
import { describe, expect, it, vi } from "vitest";
import LandingPage from "./landing-page";
import ProvisionView from "./law/provision-view";
import SiteHeader from "./site-header";

let signedIn: boolean | undefined;
vi.mock("@clerk/nextjs", () => ({
  useAuth: () => ({ isLoaded: signedIn !== undefined, isSignedIn: signedIn }),
  SignInButton: ({ children }: { children: React.ReactNode }) => children,
  UserButton: () => null,
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
// Next prefetches a link unless it is told not to, which does not show in the page.
vi.mock("next/link", () => ({
  default: ({ prefetch, ...props }: ComponentProps<"a"> & { prefetch?: boolean | null }) => (
    <a {...props} data-prefetched={prefetch !== false} />
  ),
}));

const pages = () => (
  <>
    <LandingPage />
    <SiteHeader current="law" />
    <ProvisionView
      provision={{
        act: "Bharatiya Nyaya Sanhita",
        chapter: "Chapter VI",
        number: "103",
        status: "in_force",
        text: "Whoever commits murder shall be punished.",
        superseded_by: null,
        supersedes: null,
      }}
    />
  </>
);

// Whether the links to Ask, and those to everything else, are prefetched.
function prefetched() {
  const { container } = render(pages());
  const of = (selector: string) => {
    const links = [...container.querySelectorAll<HTMLElement>(selector)];
    expect(links.length).toBeGreaterThan(3);
    return [...new Set(links.map((a) => a.dataset.prefetched))];
  };
  return { ask: of('a[href^="/ask"]'), rest: of('a:not([href^="/ask"])') };
}

describe("links to Ask", () => {
  // Ask needs a sign-in, so a prefetch without one is sent to Clerk's site, where it fails.
  it.each([
    ["signed out", false],
    ["not yet known to be signed in", undefined],
  ])("are not prefetched for a visitor who is %s, while other links are", (_, state) => {
    signedIn = state;
    expect(prefetched()).toEqual({ ask: ["false"], rest: ["true"] });
  });

  it("are prefetched once signed in", () => {
    signedIn = true;
    expect(prefetched()).toEqual({ ask: ["true"], rest: ["true"] });
  });
});
