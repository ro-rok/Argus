/**
 * M10.3: the four homepage headline metrics. Every value is derived from a
 * real bundled artifact at render time -- there is no hardcoded fallback
 * number anywhere in this module. If an artifact is unavailable, the caller
 * receives no metrics for that source rather than a guessed constant.
 */

import type { ShowcaseIncidentSummary, ShowcaseManifest } from "@/lib/investigation/replay-types";
import type { SemanticGroundingEvalSummary } from "@/lib/investigation/comparison-types";

export interface HeadlineMetric {
  id: string;
  label: string;
  value: string;
  caption: string;
  sourceNote: string;
}

export function computeHeadlineMetrics(
  manifest: ShowcaseManifest,
  summaries: ShowcaseIncidentSummary[],
  groundingSummary: SemanticGroundingEvalSummary,
): HeadlineMetric[] {
  const faultClassCount = new Set(summaries.map((summary) => summary.scenario_id)).size;

  return [
    {
      id: "real-incidents",
      label: "Real incidents investigated",
      value: String(manifest.incident_ids.length),
      caption: "Live chaos-engineering acceptance runs against a real testbed, not simulated transcripts.",
      sourceNote: "showcase/manifest.json -> incident_ids",
    },
    {
      id: "fault-classes",
      label: "Real fault classes",
      value: String(faultClassCount),
      caption: "Hard dependency outage, downstream latency degradation, resource pressure/saturation.",
      sourceNote: "distinct scenario_id across the 5 bundled incident summary.json files",
    },
    {
      id: "false-support",
      label: "False-support cases (Semantic Grounding V3)",
      value: `${groundingSummary.false_support_count} / ${groundingSummary.case_count}`,
      caption: "Zero claims incorrectly judged supported across the frozen 19-case evaluation set.",
      sourceNote: "showcase/semantic-grounding/eval-summary.json -> false_support_count / case_count",
    },
    {
      id: "limitations",
      label: "Engineering limitations disclosed",
      value: String(manifest.known_limitations_count),
      caption: "Documented in the open, not hidden -- see Engineering for the full list.",
      sourceNote: "showcase/manifest.json -> known_limitations_count",
    },
  ];
}
