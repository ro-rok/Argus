import type { Metadata } from "next";
import { FailedInvestigations } from "@/components/design-preview/failures";

export const metadata: Metadata = { title: "Failed investigations" };

export default function Page() {
  return <FailedInvestigations />;
}
