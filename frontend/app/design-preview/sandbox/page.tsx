import type { Metadata } from "next";
import { Sandbox } from "@/components/design-preview/sandbox";

export const metadata: Metadata = { title: "Chaos Sandbox preview" };

export default function Page() {
  return <Sandbox />;
}
