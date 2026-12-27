import type { Metadata } from "next";
import { EvaluationWorkbench } from "@/components/design-preview/workbench";

export const metadata: Metadata = { title: "Evaluation Workbench preview" };

export default function Page() {
  return <EvaluationWorkbench />;
}
