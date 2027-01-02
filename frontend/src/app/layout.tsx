import { ClerkProvider } from "@clerk/nextjs";
import type { Metadata } from "next";
import { Anek_Devanagari, Anek_Latin, Tiro_Devanagari_Hindi } from "next/font/google";
import { CLERK_APPEARANCE, CLERK_WORDS } from "./clerk-look";
import "./globals.css";
import { SIGN_IN_PATH, SIGN_UP_PATH } from "@/lib/protected-routes";

// The interface: Anek, with its width axis for condensed headings.
const anekLatin = Anek_Latin({
  variable: "--font-anek-latin",
  subsets: ["latin"],
  axes: ["wdth"],
});

// No Hindi is set condensed, and the width axis would nearly triple the file. It is not preloaded,
// so only a page with Hindi in this face fetches it: those under /law have none.
const anekDevanagari = Anek_Devanagari({
  variable: "--font-anek-devanagari",
  subsets: ["devanagari"],
  preload: false,
});

// The law: answers, statute text and Citations, in English and Hindi alike. `subsets` only says
// which files are preloaded: the Hindi ones are fetched by a page that has Hindi in this face,
// which most do not.
const tiro = Tiro_Devanagari_Hindi({
  variable: "--font-tiro",
  subsets: ["latin"],
  weight: "400",
  style: ["normal", "italic"],
});

export const metadata: Metadata = {
  title: "LegalLens",
  description: "Plain-language answers about Indian law, with verifiable citations.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${anekLatin.variable} ${anekDevanagari.variable} ${tiro.variable} h-full antialiased`}
    >
      <head>
        {/* Applies a saved theme before first paint, so there is no flash. */}
        <script
          dangerouslySetInnerHTML={{
            __html: `try{var t=localStorage.getItem("theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`,
          }}
        />
      </head>
      <body className="min-h-full flex flex-col">
        <ClerkProvider
          signInUrl={SIGN_IN_PATH}
          signUpUrl={SIGN_UP_PATH}
          appearance={CLERK_APPEARANCE}
          localization={CLERK_WORDS}
        >
          {children}
        </ClerkProvider>
      </body>
    </html>
  );
}
