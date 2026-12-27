import type { Metadata } from "next";
import { MissionControl } from "@/components/design-preview/mission-control";

export const metadata: Metadata = { title: "Mission Control preview" };

export default function Page() {
  return <MissionControl />;
}
