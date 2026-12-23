/**
 * The Findings Report model: a read-only, document-shaped restatement of
 * one investigation's projection. It builds nothing new. Every value is
 * copied from the projection, the evidence graph, the live incident
 * snapshot (live sources only) or the accepted `summary.json` (showcase
 * replays only), and anything those sources do not carry is `null` /
 * `unavailable` with the reason passed through.
 *
 * The report has no review or sign-off workflow of its own, because ARGUS
 * has none. The only human decision it reports is the real remediation
 * approval decision recorded by the backend.
 */

import type {
  ApprovalPresentation,
  ConfidencePresentation,
  IncidentPresentationProjection,
  Maybe,
  TimelineEntryPresentation,
} from "@/lib/investigation/projection-types";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import type { ShowcaseIncidentSummary } from "@/lib/investigation/replay-types";
import { describeSemantic, describeStructural, isGroundingUnavailable } from "@/lib/investigation/grounding-presentation";
import { formatRelativeMs, humanizeField } from "./evidence-analysis";
import { formatConfidence } from "./investigation-index";

export interface ReportGrounding {
  headline: string;
  role: string;
  statement: string;
}

export interface ReportClaim {
  field: string;
  label: string;
  value: string;
  /** `evidenceId` is null when the cited id is not in this investigation's
   * evidence list; the citation is still shown, under its raw id. */
  refs: { ref: string; evidenceId: string | null }[];
  structural: ReportGrounding | { unavailable: string };
  semantic: ReportGrounding | { unavailable: string };
}

export interface ReportEvidenceRef {
  ref: string;
  evidenceId: string;
  kind: "tool_observation" | "retrieved_context";
  sourceName: string;
  summary: string | null;
}

export interface ReportEvaluationDimension {
  field: string;
  label: string;
  correct: boolean | null;
}

export interface InvestigationReport {
  incidentId: string;
  title: string;
  source: IncidentPresentationProjection["source"];
  lifecycleStatus: IncidentPresentationProjection["lifecycleStatus"];
  asOfSequence: number | null;
  summary: Maybe<string>;
  hypothesis: Maybe<string>;
  claims: Maybe<ReportClaim[]>;
  liveFindings: { supported: string[]; contradicted: string[]; missing: string[] } | null;
  confidence: Maybe<ConfidencePresentation>;
  approval: Maybe<ApprovalPresentation>;
  actionProposal: Maybe<Record<string, unknown>>;
  recovery: Maybe<Record<string, unknown>>;
  postmortem: string | null;
  evidence: ReportEvidenceRef[];
  timeline: TimelineEntryPresentation[];
  evaluation: { overallPass: boolean | null; dimensions: ReportEvaluationDimension[] } | null;
  limitations: string[];
}

export interface ReportInputs {
  projection: IncidentPresentationProjection;
  graph: Maybe<EvidenceGraphProjection>;
  liveSnapshot?: IncidentRecordDTO | null;
  showcaseSummary?: ShowcaseIncidentSummary | null;
}

function toGrounding(described: ReturnType<typeof describeStructural> | ReturnType<typeof describeSemantic>): ReportGrounding | { unavailable: string } {
  if (isGroundingUnavailable(described)) return { unavailable: described.reason };
  return { headline: described.headline, role: described.role, statement: described.statement };
}

const DIMENSION_SUFFIX = /_correct$/;

export function buildInvestigationReport({ projection, graph, liveSnapshot, showcaseSummary }: ReportInputs): InvestigationReport {
  const evidence: ReportEvidenceRef[] = projection.evidence.map((item, index) => ({
    ref: `E${index + 1}`,
    evidenceId: item.evidenceId,
    kind: item.kind,
    sourceName: item.sourceName,
    summary: item.summary,
  }));
  const refById = new Map(evidence.map((item) => [item.evidenceId, item.ref]));

  let claims: Maybe<ReportClaim[]>;
  if (!graph.available) {
    claims = { available: false, reason: graph.reason };
  } else if (!graph.value.metadata.claimLevelDataAvailable) {
    claims = {
      available: false,
      reason: graph.value.metadata.unavailableReason ?? "No claim-level causal hypothesis was recorded for this investigation.",
    };
  } else {
    const groundingByField = new Map(graph.value.groundingResults.map((result) => [result.claimField, result]));
    claims = {
      available: true,
      value: graph.value.claims.map((claim) => {
        const grounding = groundingByField.get(claim.assertionField);
        return {
          field: claim.assertionField,
          label: humanizeField(claim.assertionField),
          value: claim.value,
          refs: claim.evidenceIds.map((id) => (refById.has(id) ? { ref: refById.get(id)!, evidenceId: id } : { ref: id, evidenceId: null })),
          structural: grounding ? toGrounding(describeStructural(grounding.structural)) : { unavailable: "No grounding result was recorded for this claim." },
          semantic: grounding ? toGrounding(describeSemantic(grounding.semantic)) : { unavailable: "No grounding result was recorded for this claim." },
        };
      }),
    };
  }

  const isLive = projection.source === "live";
  const liveFindings =
    isLive && liveSnapshot
      ? {
          supported: liveSnapshot.supported_claims ?? [],
          contradicted: liveSnapshot.contradicted_claims ?? [],
          missing: liveSnapshot.missing_evidence ?? [],
        }
      : null;

  let evaluation: InvestigationReport["evaluation"] = null;
  if (!isLive && showcaseSummary) {
    evaluation = {
      overallPass: showcaseSummary.overall_pass,
      dimensions: Object.entries(showcaseSummary.dimension_matches ?? {}).map(([field, value]) => ({
        field,
        label: humanizeField(field.replace(DIMENSION_SUFFIX, "")),
        correct: typeof value === "boolean" ? value : null,
      })),
    };
  }

  const timeline = projection.timeline;
  return {
    incidentId: projection.incidentId,
    title: projection.title,
    source: projection.source,
    lifecycleStatus: projection.lifecycleStatus,
    asOfSequence: timeline.length > 0 ? timeline[timeline.length - 1].sequence : null,
    summary: projection.narrativeSummary,
    hypothesis: projection.hypothesis.available ? { available: true, value: projection.hypothesis.value.excerpt } : projection.hypothesis,
    claims,
    liveFindings,
    confidence: projection.confidence,
    approval: projection.approval,
    actionProposal: projection.actionProposal,
    recovery: projection.recovery,
    postmortem: isLive && liveSnapshot?.postmortem?.trim() ? liveSnapshot.postmortem.trim() : null,
    evidence,
    timeline,
    evaluation,
    limitations: !isLive && showcaseSummary ? showcaseSummary.known_limitations : [],
  };
}

/** Flattens one level of a backend record into display rows. Nested
 * objects/arrays are JSON-stringified rather than dropped. */
export function recordRows(record: Record<string, unknown>): { key: string; value: string }[] {
  return Object.entries(record)
    .filter(([, value]) => value !== undefined)
    .map(([key, value]) => ({
      key,
      value: value === null ? "null" : typeof value === "object" ? JSON.stringify(value) : String(value),
    }));
}

function groundingText(grounding: ReportGrounding | { unavailable: string }): string {
  return "unavailable" in grounding ? `unavailable (${grounding.unavailable})` : grounding.headline;
}

/** Plain Markdown export of the same report model -- no fields beyond it. */
export function reportToMarkdown(report: InvestigationReport): string {
  const lines: string[] = [];
  const sourceLabel = report.source === "live" ? "Live investigation" : "Accepted showcase replay";
  lines.push(`# ${report.title}`, "");
  lines.push(`- Incident: \`${report.incidentId}\``);
  lines.push(`- Source: ${sourceLabel}`);
  lines.push(`- Lifecycle: ${report.lifecycleStatus}`);
  if (report.asOfSequence !== null) lines.push(`- As of timeline sequence: ${report.asOfSequence}`);
  lines.push(`- Report status: derived from the investigation record; not independently reviewed.`, "");

  lines.push("## Executive summary", "");
  lines.push(report.summary.available ? report.summary.value : report.hypothesis.available ? report.hypothesis.value : `_Unavailable: ${report.summary.reason}_`, "");

  lines.push("## Causal assessment (model claims)", "");
  if (report.claims.available) {
    lines.push("| Claim | Value | Cites | Structural (V2) | Semantic (V3) |", "| --- | --- | --- | --- | --- |");
    for (const claim of report.claims.value) {
      const cell = (text: string) => text.replace(/\|/g, "\\|").replace(/\n/g, " ");
      lines.push(`| ${claim.label} | ${cell(claim.value)} | ${claim.refs.map((item) => item.ref).join(", ") || "none"} | ${cell(groundingText(claim.structural))} | ${cell(groundingText(claim.semantic))} |`);
    }
  } else {
    lines.push(`_Unavailable: ${report.claims.reason}_`);
  }
  lines.push("");

  if (report.liveFindings) {
    const list = (title: string, items: string[]) => {
      lines.push(`### ${title}`, "");
      lines.push(...(items.length ? items.map((item) => `- ${item}`) : ["_None recorded._"]), "");
    };
    list("Supported claims", report.liveFindings.supported);
    list("Contradicted claims", report.liveFindings.contradicted);
    list("Missing evidence", report.liveFindings.missing);
  }

  lines.push("## Confidence", "");
  lines.push(report.confidence.available ? (formatConfidence(report.confidence.value.value) ?? String(report.confidence.value.value)) : `_Unavailable: ${report.confidence.reason}_`, "");

  lines.push("## Human decision", "");
  if (report.approval.available) {
    const approval = report.approval.value;
    lines.push(`- Approval required: ${approval.required ? "yes" : "no"}`);
    lines.push(`- Decision: ${approval.decision ?? (approval.resolved ? "resolved" : "pending")}`);
    if (approval.reason) lines.push(`- Reason: ${approval.reason}`);
  } else {
    lines.push(`_Unavailable: ${report.approval.reason}_`);
  }
  lines.push("");

  if (report.evaluation) {
    lines.push("## Evaluation against ground truth", "");
    lines.push(`Overall: ${report.evaluation.overallPass === null ? "not recorded" : report.evaluation.overallPass ? "pass" : "fail"}`, "");
    for (const dimension of report.evaluation.dimensions) {
      lines.push(`- ${dimension.label}: ${dimension.correct === null ? "not recorded" : dimension.correct ? "correct" : "incorrect"}`);
    }
    lines.push("");
  }

  lines.push("## Evidence references", "");
  if (report.evidence.length === 0) lines.push("_No evidence recorded._");
  for (const item of report.evidence) {
    const kind = item.kind === "tool_observation" ? "tool observation" : "retrieved context";
    lines.push(`- **${item.ref}** \`${item.evidenceId}\` (${kind}, ${item.sourceName})${item.summary ? `: ${item.summary}` : ""}`);
  }
  lines.push("");

  lines.push("## Timeline", "");
  for (const entry of report.timeline) {
    const offset = formatRelativeMs(entry.timestampRelativeMs);
    lines.push(`- seq ${entry.sequence}${offset ? ` (${offset})` : ""} · ${entry.title} [${entry.actor}]`);
  }
  lines.push("");

  if (report.limitations.length) {
    lines.push("## Known limitations", "", ...report.limitations.map((item) => `- ${item}`), "");
  }

  return lines.join("\n");
}
