import type { Metadata } from "next";
import { Forensics } from "@/components/design-preview/forensics";

export const metadata: Metadata = { title: "Incident Forensics preview" };

export default function Page() {
  return <Forensics />;
}
