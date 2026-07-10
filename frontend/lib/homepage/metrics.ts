/**
 * M10.3: the four homepage headline metrics. Every value is derived from a
 * real bundled artifact at render time -- there is no hardcoded fallback
 * number anywhere in this module. If the artifacts are unavailable OR the
 * incident-summary corpus doesn't exactly match the showcase manifest
 * (missing, extra, or duplicated incidents), this fails closed to
 * `unavailable` rather than computing a corpus-wide figure (e.g. the
 * fault-class count) from a partial or inconsistent corpus.
 */

import type { ShowcaseIncidentSummary, ShowcaseManifest } from "@/lib/investigation/replay-types";
import type { SemanticGroundingEvalSummary } from "@/lib/investigation/comparison-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface HeadlineMetric {
  id: string;
  label: string;
  value: string;
  caption: string;
  sourceNote: string;
}

/**
 * The false-support metric is only meaningful over cases whose EXPECTED
 * verdict was not "supported" -- a case genuinely expected to be supported
 * can never count as a "false support." `eval-summary.json`'s
 * `confusion_matrix` breaks the 19-case set down by (expected, actual)
 * pair; summing the counts of every row where `expected !== "supported"`
 * gives the real denominator (13 for the frozen set) without hardcoding it
 * and without conflating it with the unrelated total `case_count` (19).
 */
function deriveFalseSupportDenominator(groundingSummary: SemanticGroundingEvalSummary): number {
  return groundingSummary.confusion_matrix
    .filter((entry) => entry.expected !== "supported")
    .reduce((total, entry) => total + entry.count, 0);
}

/**
 * Requires the summary corpus to exactly match the manifest's incident set,
 * using set semantics (order-independent). Fails closed on any mismatch --
 * a missing manifest incident, an unexpected extra incident, or a
 * duplicated `incident_id` -- since a partial or inconsistent corpus must
 * never silently produce an authoritative corpus-wide count.
 */
function checkCorpusCompleteness(manifest: ShowcaseManifest, summaries: ShowcaseIncidentSummary[]): Maybe<true> {
  const summaryIds = summaries.map((summary) => summary.incident_id);
  const summaryIdSet = new Set(summaryIds);

  if (summaryIdSet.size !== summaryIds.length) {
    return unavailable(
      `Duplicate incident summaries detected (${summaryIds.length} summaries, ${summaryIdSet.size} distinct incident IDs) -- refusing to compute a corpus-wide metric from a duplicated corpus.`,
    );
  }

  const manifestIdSet = new Set(manifest.incident_ids);
  const missing = manifest.incident_ids.filter((id) => !summaryIdSet.has(id));
  if (missing.length > 0) {
    return unavailable(
      `Missing summary for manifest incident(s): ${missing.join(", ")} -- refusing to compute a corpus-wide metric from a partial corpus.`,
    );
  }

  const unexpected = summaryIds.filter((id) => !manifestIdSet.has(id));
  if (unexpected.length > 0) {
    return unavailable(
      `Incident summary present for ${unexpected.join(", ")}, which is not in the showcase manifest -- refusing to compute a corpus-wide metric from an inconsistent corpus.`,
    );
  }

  return available(true);
}

export function computeHeadlineMetrics(
  manifest: ShowcaseManifest,
  summaries: ShowcaseIncidentSummary[],
  groundingSummary: SemanticGroundingEvalSummary,
): Maybe<HeadlineMetric[]> {
  const completeness = checkCorpusCompleteness(manifest, summaries);
  if (!completeness.available) {
    return completeness;
  }

  const falseSupportDenominator = deriveFalseSupportDenominator(groundingSummary);
  if (falseSupportDenominator <= 0) {
    return unavailable(
      "Semantic Grounding V3 evaluation summary's confusion_matrix has no non-\"supported\"-expected cases -- refusing to render a false-support metric with a zero or missing denominator.",
    );
  }

  const faultClassCount = new Set(summaries.map((summary) => summary.scenario_id)).size;

  return available([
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
      sourceNote: "distinct scenario_id across the manifest-aligned incident summary.json files",
    },
    {
      id: "false-support",
      label: "False-support cases (Semantic Grounding V3)",
      value: `${groundingSummary.false_support_count} / ${falseSupportDenominator}`,
      caption: "Zero claims incorrectly judged supported across the cases genuinely expected not to be supported.",
      sourceNote: 'showcase/semantic-grounding/eval-summary.json -> false_support_count / confusion_matrix (expected != "supported")',
    },
    {
      id: "limitations",
      label: "Engineering limitations disclosed",
      value: String(manifest.known_limitations_count),
      caption: "Documented in the open, not hidden -- see Engineering for the full list.",
      sourceNote: "showcase/manifest.json -> known_limitations_count",
    },
  ]);
}
