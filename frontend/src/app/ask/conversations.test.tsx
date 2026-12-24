import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { visit } from "../chat/fake-address";
import AskView from "./ask-view";
import { fakeBackend } from "./fake-backend";

vi.mock("next/navigation", async () => {
  const { usePathname, useSearchParams } = await import("../chat/fake-address");
  return { usePathname, useSearchParams, useRouter: () => ({ push: vi.fn() }) };
});

const session = { userId: "user_1", isSignedIn: true };
const getToken = async () => "session-token";
vi.mock("@clerk/nextjs", () => ({
  useAuth: () => ({ getToken, isLoaded: true, ...session }),
  SignInButton: ({ children, forceRedirectUrl }: { children: React.ReactNode; forceRedirectUrl: string }) => (
    <div data-testid="sign-in" data-return={forceRedirectUrl}>
      {children}
    </div>
  ),
  UserButton: () => null,
}));

const BAIL = { id: "bail", turns: [["What is bail?", "Release before trial."]] };
const RENT = { id: "rent", turns: [["Can my landlord raise the rent?", "Only as agreed."]] };

function open(path = "/ask") {
  visit(path);
  return render(<AskView />);
}

const list = () => within(screen.getByRole("navigation", { name: "Conversations" }));
const titles = () =>
  list()
    .queryAllByRole("listitem")
    .map((row) => within(row).getByRole("link").textContent);
const row = (title: string) => list().getByRole("link", { name: title });
const newQuestion = () => list().getByRole("link", { name: "New question" });
const box = () => screen.getByRole("textbox", { name: "Ask a question about Indian law" });
const listed = (...expected: string[]) => waitFor(() => expect(titles()).toEqual(expected));

async function remove(user: ReturnType<typeof userEvent.setup>, title: string) {
  await user.click(list().getByRole("button", { name: `Delete conversation: ${title}` }));
  await user.click(list().getByRole("button", { name: "Yes, delete" }));
}

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
  session.userId = "user_1";
  session.isSignedIn = true;
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the sidebar of Law conversations", () => {
  it("lists them newest first under New question, marking the one that is open", async () => {
    fakeBackend([RENT, BAIL]);
    open("/ask/bail");
    await listed("Can my landlord raise the rent?", "What is bail?");
    expect(row("What is bail?")).toHaveAttribute("aria-current", "page");
    expect(row("Can my landlord raise the rent?")).not.toHaveAttribute("aria-current");
    expect(newQuestion()).not.toHaveAttribute("aria-current");
  });

  it("marks New question while no saved conversation is open", async () => {
    fakeBackend([BAIL]);
    open();
    await listed("What is bail?");
    expect(newQuestion()).toHaveAttribute("aria-current", "page");
  });

  it("adds a new conversation once its first answer arrives", async () => {
    const backend = fakeBackend([BAIL]);
    const answer = backend.hold();
    open();
    await listed("What is bail?");
    await userEvent.type(box(), "What is Article 14?{Enter}");
    expect(titles()).toEqual(["What is bail?"]);
    await act(async () => answer.finish("What is Article 14?"));
    await listed("What is Article 14?", "What is bail?");
    expect(row("What is Article 14?")).toHaveAttribute("aria-current", "page");
  });

  it("moves a conversation to the top when it is continued", async () => {
    fakeBackend([RENT, BAIL]);
    open("/ask/bail");
    await screen.findByText("Release before trial.");
    await userEvent.type(box(), "And for a minor?{Enter}");
    await listed("What is bail?", "Can my landlord raise the rent?");
  });

  it("opens the one chosen, at its own address", async () => {
    fakeBackend([RENT, BAIL]);
    open();
    await listed("Can my landlord raise the rent?", "What is bail?");
    await userEvent.click(row("What is bail?"));
    expect(window.location.pathname).toBe("/ask/bail");
    expect(await screen.findByText("Release before trial.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Your conversation" })).toHaveFocus();
    await userEvent.click(row("Can my landlord raise the rent?"));
    expect(await screen.findByText("Only as agreed.")).toBeInTheDocument();
    expect(screen.queryByText("Release before trial.")).not.toBeInTheDocument();
  });

  it("cancels an answer still being written when another is chosen", async () => {
    const backend = fakeBackend([RENT, BAIL]);
    backend.hold();
    open("/ask/bail");
    await screen.findByText("Release before trial.");
    await userEvent.type(box(), "And for a minor?{Enter}");
    await waitFor(() => expect(backend.asks()).toHaveLength(1));
    await userEvent.click(row("Can my landlord raise the rent?"));
    expect(await screen.findByText("Only as agreed.")).toBeInTheDocument();
    expect(backend.asks()[0].signal?.aborted).toBe(true);
    expect(screen.queryByText("And for a minor?")).not.toBeInTheDocument();
    expect(titles()).toEqual(["Can my landlord raise the rent?", "What is bail?"]);
  });

  it("leaves no way Back to a link's Query that was switched away from, to be asked again", async () => {
    const backend = fakeBackend([BAIL]);
    backend.hold();
    visit("/law");
    window.history.pushState(null, "", "/ask?q=What+is+Article+14%3F");
    render(<AskView />);
    await listed("What is bail?");
    await waitFor(() => expect(backend.asks()).toHaveLength(1));
    const entries = window.history.length;
    await userEvent.click(row("What is bail?"));
    expect(window.location.pathname).toBe("/ask/bail");
    expect(window.history.length).toBe(entries); // the link's entry is the one replaced
  });

  it("deletes nothing until the deletion is confirmed", async () => {
    const backend = fakeBackend([BAIL]);
    const user = userEvent.setup();
    open();
    await listed("What is bail?");
    await user.click(list().getByRole("button", { name: "Delete conversation: What is bail?" }));
    await user.click(list().getByRole("button", { name: "Cancel" }));
    expect(backend.deleted()).toEqual([]);
    expect(titles()).toEqual(["What is bail?"]);
  });

  it("leaves an empty new question when the open conversation is deleted", async () => {
    const backend = fakeBackend([RENT, BAIL]);
    const user = userEvent.setup();
    open("/ask/rent");
    await screen.findByText("Only as agreed.");
    await listed("Can my landlord raise the rent?", "What is bail?");
    await remove(user, "Can my landlord raise the rent?");
    await listed("What is bail?");
    expect(backend.deleted()).toEqual(["/ask/conversations/rent"]);
    expect(window.location.pathname).toBe("/ask");
    expect(screen.queryByText("Only as agreed.")).not.toBeInTheDocument();
    expect(screen.getByText("आप हिंदी में भी पूछ सकते हैं।")).toBeInTheDocument();
    expect(row("What is bail?")).toHaveFocus();
  });

  it("keeps the open conversation when another is deleted", async () => {
    fakeBackend([RENT, BAIL]);
    const user = userEvent.setup();
    open("/ask/bail");
    await screen.findByText("Release before trial.");
    await listed("Can my landlord raise the rent?", "What is bail?");
    await remove(user, "Can my landlord raise the rent?");
    await listed("What is bail?");
    expect(window.location.pathname).toBe("/ask/bail");
    expect(screen.getByText("Release before trial.")).toBeInTheDocument();
  });

  it("gives focus to New question when the last one is deleted", async () => {
    fakeBackend([BAIL]);
    const user = userEvent.setup();
    open();
    await listed("What is bail?");
    await remove(user, "What is bail?");
    await listed();
    expect(newQuestion()).toHaveFocus();
  });

  it("takes a conversation that turns out to be gone off the list", async () => {
    fakeBackend([BAIL], { alsoListed: [{ id: "gone", title: "An old one" }] });
    open();
    await listed("An old one", "What is bail?");
    await userEvent.click(row("An old one"));
    expect(await screen.findByRole("alert")).toHaveTextContent("We could not find that conversation.");
    await listed("What is bail?");
  });

  it("says when the list cannot be loaded, and loads it on Try again", async () => {
    const backend = fakeBackend([BAIL]);
    backend.failList(true);
    open();
    await waitFor(() => expect(list().getByRole("alert")).toHaveTextContent("could not load your conversations"));
    backend.failList(false);
    await userEvent.click(list().getByRole("button", { name: "Try again" }));
    await listed("What is bail?");
    expect(list().queryByRole("alert")).not.toBeInTheDocument();
    expect(newQuestion()).toHaveFocus();
  });

  it("shows nothing of the last user's list to another", async () => {
    fakeBackend([BAIL]);
    visit("/ask");
    const { rerender } = render(<AskView />);
    await listed("What is bail?");
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    session.userId = "user_2";
    await act(async () => rerender(<AskView />));
    expect(titles()).toEqual([]);
  });
});

describe("confirming a deletion", () => {
  const trash = () => list().getByRole("button", { name: "Delete conversation: What is bail?" });

  // Presses Delete, with `respond` answering the request that follows a confirmation.
  async function pressDelete(respond?: () => Promise<Response>) {
    fakeBackend([BAIL]);
    const usual = fetch;
    vi.stubGlobal("fetch", (url: string, init?: RequestInit) =>
      init?.method === "DELETE" && respond ? respond() : usual(url, init),
    );
    const user = userEvent.setup();
    open();
    await listed("What is bail?");
    await user.click(trash());
    return user;
  }

  it("moves focus to Cancel, which reads out the question", async () => {
    await pressDelete();
    const cancel = list().getByRole("button", { name: "Cancel" });
    expect(cancel).toHaveFocus();
    expect(cancel).toHaveAccessibleDescription(/delete this conversation\?/i);
  });

  it.each(["click", "escape"])("gives focus back to Delete after %s", async (how) => {
    const user = await pressDelete();
    if (how === "click") await user.click(list().getByRole("button", { name: "Cancel" }));
    else await user.keyboard("{Escape}");
    expect(trash()).toHaveFocus();
  });

  it("keeps focus on the button while deleting", async () => {
    const user = await pressDelete(() => new Promise(() => {}));
    await user.click(list().getByRole("button", { name: "Yes, delete" }));
    const busy = list().getByRole("button", { name: "Deleting…" });
    expect(busy).toHaveFocus();
    expect(busy).toBeEnabled();
  });

  it("keeps the conversation and says so when the deletion fails", async () => {
    const user = await pressDelete(async () => new Response(null, { status: 503 }));
    await user.click(list().getByRole("button", { name: "Yes, delete" }));
    expect(await list().findByRole("alert")).toHaveTextContent("We could not delete that conversation.");
    expect(titles()).toEqual(["What is bail?"]);
  });

  it("offers signing in again, back to the conversation, once the session has ended", async () => {
    const user = await pressDelete(async () => new Response(null, { status: 401 }));
    session.isSignedIn = false;
    await user.click(list().getByRole("button", { name: "Yes, delete" }));
    expect(await list().findByRole("alert")).toHaveTextContent(/session has expired.*delete this conversation/i);
    expect(list().getByTestId("sign-in")).toHaveAttribute("data-return", "/ask/bail");
  });
});

describe("the drawer on a phone", () => {
  const menu = () => screen.getByRole("button", { name: /^Show conversations/ });

  it("opens from a button that counts the conversations, and closes on a choice", async () => {
    fakeBackend([RENT, BAIL]);
    const user = userEvent.setup();
    open();
    await listed("Can my landlord raise the rent?", "What is bail?");
    expect(menu()).toHaveAccessibleName("Show conversations (2)");
    await user.click(menu());
    expect(menu()).toHaveAttribute("aria-expanded", "true");
    expect(newQuestion()).toHaveFocus();
    await user.click(row("What is bail?"));
    expect(menu()).toHaveAttribute("aria-expanded", "false");
    expect(window.location.pathname).toBe("/ask/bail");
  });

  it("closes for New question, which takes focus to the box", async () => {
    fakeBackend([BAIL]);
    const user = userEvent.setup();
    open("/ask/bail");
    await screen.findByText("Release before trial.");
    await user.click(menu());
    await user.click(newQuestion());
    expect(menu()).toHaveAttribute("aria-expanded", "false");
    expect(box()).toHaveFocus();
  });

  it("closes on Escape, back to its button", async () => {
    fakeBackend([BAIL]);
    const user = userEvent.setup();
    open();
    await user.click(menu());
    await user.keyboard("{Escape}");
    expect(menu()).toHaveAttribute("aria-expanded", "false");
    expect(menu()).toHaveFocus();
  });

  it("stays open when Escape dismisses a delete confirmation", async () => {
    fakeBackend([BAIL]);
    const user = userEvent.setup();
    open();
    await listed("What is bail?");
    await user.click(menu());
    await user.click(list().getByRole("button", { name: "Delete conversation: What is bail?" }));
    await user.keyboard("{Escape}");
    expect(screen.queryByText(/delete this conversation\?/i)).not.toBeInTheDocument();
    expect(menu()).toHaveAttribute("aria-expanded", "true");
  });
});
