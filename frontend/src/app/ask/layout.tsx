import type { Metadata, Viewport } from "next";
import { Suspense } from "react";
import { preconnect } from "react-dom";
import SiteHeader from "../site-header";
import AskView from "./ask-view";
import { API_URL } from "@/lib/api-url";

export const metadata: Metadata = {
  title: "Ask a question | LegalLens",
  description: "Ask a question about Indian law in English or Hindi.",
};

// Where an on-screen keyboard allows it, the page shrinks to stay above it, question box and all.
export const viewport: Viewport = { interactiveWidget: "resizes-content" };

// One page as tall as the window, held here so that a conversation getting its own address keeps
// it on screen: AskView reads which one to show from the address, and the routes below only name
// those addresses. The address is only known per request, so it is read inside Suspense, whose
// fallback holds the header's place.
export default function AskLayout({ children }: LayoutProps<"/ask">) {
  // The list of conversations is asked for as soon as Clerk has a token, so the way is opened now.
  preconnect(API_URL, { crossOrigin: "anonymous" });
  return (
    <div className="flex h-dvh flex-col overflow-clip">
      <Suspense
        fallback={
          <>
            <SiteHeader current="ask" compact />
            <p className="p-4 text-muted">Loading…</p>
          </>
        }
      >
        <AskView />
      </Suspense>
      {children}
    </div>
  );
}
