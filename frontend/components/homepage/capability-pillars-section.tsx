import { CardTitle, Body, Caption } from "@/components/primitives/typography";
import { SemanticDot } from "@/components/status/semantic-dot";
import type { SemanticRole } from "@/lib/design/semantics";

interface Pillar {
  title: string;
  role: SemanticRole;
  description: string;
  capabilities: string[];
}

const PILLARS: Pillar[] = [
  {
    title: "Observe",
    role: "observation",
    description: "Real evidence, gathered from the systems under investigation.",
    capabilities: [
      "Prometheus metrics",
      "Structured logs",
      "Deploy history (simulated -- no CI/CD integration yet)",
      "Atlas Hybrid RAG over runbooks",
    ],
  },
  {
    title: "Reason",
    role: "context",
    description: "A structured causal hypothesis, checked against what the evidence actually says.",
    capabilities: [
      "Causal Hypothesis V3 (symptom vs. root cause)",
      "Evidence validation (structural grounding)",
      "Semantic grounding (opt-in, off by default in production)",
    ],
  },
  {
    title: "Control",
    role: "human",
    description: "Remediation never runs without a human in the loop.",
    capabilities: [
      "Human approval gate",
      "Remediation runs against simulated infrastructure, never production",
      "Recovery verification against real post-restoration metrics",
    ],
  },
];

/** Observe / Reason / Control -- exactly three pillars, restrained detail
 * (Visual Law 1: editorial outside the investigation). */
export function CapabilityPillarsSection() {
  return (
    <div className="grid gap-8 sm:grid-cols-3">
      {PILLARS.map((pillar) => (
        <div key={pillar.title} className="flex flex-col gap-3">
          <div className="flex items-center gap-2">
            <SemanticDot role={pillar.role} />
            <CardTitle>{pillar.title}</CardTitle>
          </div>
          <Body className="text-sm">{pillar.description}</Body>
          <ul className="flex flex-col gap-1.5">
            {pillar.capabilities.map((capability) => (
              <li key={capability}>
                <Caption>{capability}</Caption>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
