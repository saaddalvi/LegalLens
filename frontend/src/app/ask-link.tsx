"use client";

import { useAuth } from "@clerk/nextjs";
import Link from "next/link";

// A link to Ask from a page anyone can read. Ask needs a sign-in, so without one the prefetch
// would only be sent on to the sign-in page; it waits until the reader is known to be signed in.
export default function AskLink(props: Omit<React.ComponentProps<typeof Link>, "prefetch">) {
  const { isSignedIn } = useAuth();
  return <Link {...props} prefetch={isSignedIn ? null : false} />;
}
