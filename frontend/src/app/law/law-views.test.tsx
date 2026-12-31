import { cleanup, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import CitationCard from "../citation-card";
import { ProvisionNotes } from "../provision-notes";
import ActView from "./act-view";
import ActsView from "./acts-view";
import ProvisionView from "./provision-view";
import type { Provision } from "@/lib/ask-types";

const ipc302: Provision = {
  act: "Indian Penal Code",
  chapter: "Chapter XVI",
  number: "302",
  status: "repealed",
  text: "Whoever commits murder shall be punished with death.\nOr imprisonment for life.",
  superseded_by: "Bharatiya Nyaya Sanhita 103",
  supersedes: null,
};

const bns103: Provision = {
  act: "Bharatiya Nyaya Sanhita",
  chapter: "Chapter VI",
  number: "103",
  status: "in_force",
  text: "(1) Whoever commits murder shall be punished with death or imprisonment for life.",
  superseded_by: null,
  supersedes: "Indian Penal Code 302",
};

describe("ProvisionView", () => {
  it("shows a repealed Provision's warning with a link to the law that replaced it", () => {
    render(<ProvisionView provision={ipc302} />);
    const note = screen.getAllByRole("note").find((n) => /was repealed/.test(n.textContent ?? ""))!;
    expect(note).toHaveTextContent("This Provision was repealed on 1 July 2024. The current law is Bharatiya Nyaya Sanhita, Section 103.");
    expect(within(note).getByRole("link", { name: "Bharatiya Nyaya Sanhita, Section 103" })).toHaveAttribute(
      "href",
      "/law/Bharatiya%20Nyaya%20Sanhita/103",
    );
  });

  it("links an in-force Provision back to the one it replaced", () => {
    render(<ProvisionView provision={bns103} />);
    expect(screen.getByRole("link", { name: "Indian Penal Code, Section 302" })).toHaveAttribute(
      "href",
      "/law/Indian%20Penal%20Code/302",
    );
    expect(screen.getByText(/^Replaces/)).toHaveTextContent(
      "Replaces Indian Penal Code, Section 302, repealed on 1 July 2024.",
    );
    expect(screen.queryByText(/This Provision (was|has been) repealed/)).not.toBeInTheDocument();
  });

  it("gives no date for the repeal of anything but the old criminal codes", () => {
    const article = { ...ipc302, act: "Constitution of India", number: "31", superseded_by: null };
    const { rerender } = render(<ProvisionView provision={article} />);
    expect(screen.getByText(/has been repealed/)).toHaveTextContent(/^This Provision has been repealed\.$/);
    rerender(<ProvisionView provision={{ ...bns103, supersedes: "Constitution of India 31" }} />);
    expect(screen.getByText(/^Replaces/)).toHaveTextContent(/^Replaces Constitution of India, Article 31\.$/);
  });

  it("flags a model Act Provision as not in force by itself", () => {
    render(
      <ProvisionView
        provision={{ ...bns103, act: "Model Tenancy Act", number: "11", status: "model", supersedes: null }}
      />,
    );
    expect(screen.getAllByRole("note")[0]).toHaveTextContent(/model Act, a template/);
  });

  const note = "Sub-section (2) is not in force.";

  it("shows a Provision's note in either language", () => {
    render(<ProvisionView provision={{ ...bns103, note }} />);
    expect(screen.getByRole("note")).toHaveTextContent(`Note: ${note}`);
    cleanup();
    render(<ProvisionNotes provision={{ ...bns103, note }} language="hi" />);
    expect(screen.getByRole("note")).toHaveTextContent(`टिप्पणी: ${note}`);
    expect(screen.getByText(note)).toHaveAttribute("lang", "en");
  });

  it("shows a note beside a Provision's other warning", () => {
    render(<ProvisionNotes provision={{ ...ipc302, note }} />);
    expect(screen.getAllByRole("note").map((n) => n.textContent)).toEqual([
      expect.stringContaining("was repealed"),
      `Note: ${note}`,
    ]);
  });

  it("renders a citation saved without a note", () => {
    render(<CitationCard c={bns103} open={false} onToggle={() => {}} active={false} language="en" />);
    expect(screen.queryByRole("note")).not.toBeInTheDocument();
  });

  it("warns on a Citation card in a Hindi answer", () => {
    render(<CitationCard c={{ ...bns103, note }} open={false} onToggle={() => {}} active={false} language="hi" />);
    expect(screen.getByRole("note")).toHaveTextContent(`टिप्पणी: ${note}`);
  });

  it("shows the full text and says it is English", () => {
    render(<ProvisionView provision={ipc302} />);
    const quote = screen.getByText(/Whoever commits murder/);
    expect(quote.textContent).toBe(ipc302.text);
    expect(quote).toHaveAttribute("lang", "en");
  });

  it("lets the text wrap freely, because its line breaks come from the source PDF's layout", () => {
    // Breaking at every stored newline split sentences mid-way ("and shall also be / liable to fine").
    render(<ProvisionView provision={ipc302} />);
    expect(screen.getByText(/Whoever commits murder/).className).not.toMatch(/whitespace-pre/);
  });

  it("links up to its Act and to all Acts", () => {
    render(<ProvisionView provision={ipc302} />);
    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(crumbs).getByRole("link", { name: "All Acts" })).toHaveAttribute("href", "/law");
    expect(within(crumbs).getByRole("link", { name: "Indian Penal Code" })).toHaveAttribute(
      "href",
      "/law/Indian%20Penal%20Code",
    );
  });

  it("offers to ask about the Provision, starting an answer at once", () => {
    render(<ProvisionView provision={bns103} />);
    const link = screen.getByRole("link", { name: "Ask LegalLens about this Provision" });
    const href = link.getAttribute("href")!;
    expect(href.startsWith("/ask?")).toBe(true);
    expect(new URLSearchParams(href.slice(5)).get("q")).toBe(
      "What does Bharatiya Nyaya Sanhita 103 say?",
    );
  });
});

// Short Acts, such as the Dowry Prohibition Act, have no chapters.
const dowry3: Provision = {
  act: "Dowry Prohibition Act",
  chapter: "",
  number: "3",
  status: "in_force",
  text: "(1) If any person gives or takes dowry, he shall be punishable.",
  superseded_by: null,
  supersedes: null,
};

describe("an Act with no chapters", () => {
  it("shows a Provision's Status alone", () => {
    const { container } = render(<ProvisionView provision={dowry3} />);
    expect(screen.getByText("in force")).toBeInTheDocument();
    expect(container.querySelector("header")).not.toHaveTextContent(/, in force/);
  });

  it("shows a Citation's Status alone", () => {
    render(<CitationCard c={dowry3} open={false} onToggle={() => {}} active={false} language="en" />);
    expect(screen.getByRole("heading", { level: 4 })).toHaveTextContent("(in force)");
  });

  it("lists its Provisions with no empty heading", () => {
    render(
      <ActView
        index={{
          act: dowry3.act,
          provisions: [{ number: "3", chapter: "", status: "in_force", snippet: "If any person gives" }],
        }}
      />,
    );
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
    expect(screen.getByRole("link", { name: /3.*If any person gives/ })).toBeInTheDocument();
  });
});

describe("ActView", () => {
  const index = {
    act: "Indian Penal Code",
    provisions: [
      { number: "300", chapter: "Chapter XVI", status: "repealed" as const, snippet: "Murder." },
      { number: "302", chapter: "Chapter XVI", status: "repealed" as const, snippet: "Punishment for murder." },
      { number: "375", chapter: "Chapter XVI-A", status: "in_force" as const, snippet: "Rape." },
    ],
  };

  it("groups consecutive Provisions under their chapter", () => {
    render(<ActView index={index} />);
    const first = screen.getByRole("region", { name: "Chapter XVI" });
    expect(within(first).getAllByRole("listitem")).toHaveLength(2);
    expect(within(screen.getByRole("region", { name: "Chapter XVI-A" })).getAllByRole("listitem")).toHaveLength(1);
  });

  it("links each Provision to its full text and marks repealed ones", () => {
    render(<ActView index={index} />);
    const link = screen.getByRole("link", { name: /302.*Punishment for murder/ });
    expect(link).toHaveAttribute("href", "/law/Indian%20Penal%20Code/302");
    expect(link).toHaveTextContent("repealed");
    expect(screen.getByRole("link", { name: /375/ })).not.toHaveTextContent("repealed");
  });

  it("says how many Provisions the Act has", () => {
    render(<ActView index={index} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Indian Penal Code");
    expect(screen.getByText("3 Provisions")).toBeInTheDocument();
  });
});

describe("ActsView", () => {
  it("lists each Act with its count, linking to it", () => {
    render(
      <ActsView
        acts={[
          { act: "Constitution of India", provisions: 499 },
          { act: "Indian Penal Code", provisions: 575 },
        ]}
      />,
    );
    const link = screen.getByRole("link", { name: /Constitution of India/ });
    expect(link).toHaveAttribute("href", "/law/Constitution%20of%20India");
    expect(link).toHaveTextContent("499 Provisions");
  });

  it("says what replaced a repealed Act", () => {
    render(<ActsView acts={[{ act: "Indian Penal Code", provisions: 575 }]} />);
    expect(screen.getByRole("link", { name: /Indian Penal Code/ })).toHaveTextContent("now BNS");
  });
});
