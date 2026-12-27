import type { Metadata } from "next";
import { Showcase } from "@/components/design-preview/showcase";

export const metadata: Metadata = { title: "Engineering Showcase preview" };

export default function Page() {
  return <Showcase />;
}
