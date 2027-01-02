import { notFound } from "next/navigation";
import { Suspense } from "react";
import ActView from "../act-view";
import LoadingNote from "../loading-note";
import { decodeParam } from "@/lib/corpus";
import { getAct } from "@/lib/law-api";

// Having generateStaticParams is what lets Next keep an Act's finished page after its first visit
// and serve it whole. It must name at least one Act, but the backend is never read while the site is
// built, so it names one that does not exist.
const NO_ACT = "__placeholder__";

export function generateStaticParams() {
  return [{ act: NO_ACT }];
}

async function ActContent({ act }: { act: string }) {
  if (act === NO_ACT) notFound();
  const index = await getAct(decodeParam(act));
  if (!index) notFound();
  return <ActView index={index} />;
}

// The Act is a route param, which is only known per request, so it is read inside Suspense.
export default function ActPage({ params }: { params: Promise<{ act: string }> }) {
  return (
    <Suspense fallback={<LoadingNote />}>
      {params.then(({ act }) => (
        <ActContent act={act} />
      ))}
    </Suspense>
  );
}
