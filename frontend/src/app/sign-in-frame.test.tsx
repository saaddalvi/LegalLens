import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SignInFrame from "./sign-in-frame";
import { askHref, EQUALITY, EXAMPLE_QUERIES, lawHref } from "@/lib/corpus";

let search = new URLSearchParams();
vi.mock("next/navigation", () => ({ useSearchParams: () => search }));

beforeEach(() => {
  search = new URLSearchParams();
});

const show = () => render(<SignInFrame><form aria-label="Clerk" /></SignInFrame>);

describe("SignInFrame", () => {
  it("shows the form beside Article 14, linked to its page", () => {
    show();
    expect(screen.getByRole("form", { name: "Clerk" })).toBeInTheDocument();
    expect(screen.getByText(EQUALITY.text)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Constitution of India, Article 14" })).toHaveAttribute(
      "href",
      lawHref("Constitution of India", "14"),
    );
  });

  // The Provision is not an answer, least of all to the Query above the form.
  it("gives the Provision no Trust label", () => {
    const { container } = show();
    expect(container.querySelector("[data-trust]")).toBeNull();
  });

  it("shows a visitor the Query they asked before signing in, in its language", () => {
    const [query] = EXAMPLE_QUERIES.hi;
    search = new URLSearchParams({ redirect_url: `https://legallens.example${askHref(query)}` });
    show();
    expect(screen.getByRole("region", { name: "You asked" })).toHaveTextContent(query);
    expect(screen.getByText(query)).toHaveAttribute("lang", "hi");
  });

  it("says nothing of a Query to a visitor who asked none", () => {
    search = new URLSearchParams({ redirect_url: "https://legallens.example/law" });
    show();
    expect(screen.queryByText("You asked")).not.toBeInTheDocument();
  });
});
