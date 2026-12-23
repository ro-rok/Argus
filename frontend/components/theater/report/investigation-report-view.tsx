"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Check, ClipboardCopy, Download, Printer } from "lucide-react";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { EvidenceKindTag, KeyValueList, NumberedHeading, ProvenanceLabel } from "@/components/workspace/workspace-ui";
import { getShowcaseSummary } from "@/lib/api/showcase";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import { formatRelativeMs } from "@/lib/workspace/evidence-analysis";
import { formatConfidence } from "@/lib/workspace/investigation-index";
import { buildInvestigationReport, recordRows, reportToMarkdown, type InvestigationReport, type ReportClaim, type ReportGrounding } from "@/lib/workspace/report";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { LifecycleBadge } from "../lifecycle-badge";
import { cn } from "@/lib/utils";

/**
 * The findings report: a document-shaped, exportable restatement of the
 * investigation record. It has no review workflow of its own (ARGUS has
 * none), so it says so plainly; the only human decision shown is the real,
 * backend-recorded remediation approval.
 */
export function InvestigationReportView({
  projection,
  evidenceGraph,
  isHistorical,
  liveSnapshot,
}: {
  projection: IncidentPresentationProjection;
  evidenceGraph: Maybe<EvidenceGraphProjection>;
  isHistorical: boolean;
  liveSnapshot?: IncidentRecordDTO | null;
}) {
  const isReplay = projection.source === "showcase_replay";
  const summaryQuery = useQuery({
    queryKey: ["showcase", "summary", projection.incidentId],
    queryFn: () => getShowcaseSummary(projection.incidentId),
    enabled: isReplay,
    staleTime: Infinity,
  });
  const jumpToLive = useInvestigationTheaterStore((state) => state.jumpToLive);

  const report = useMemo(
    () => buildInvestigationReport({ projection, graph: evidenceGraph, liveSnapshot, showcaseSummary: summaryQuery.data ?? null }),
    [projection, evidenceGraph, liveSnapshot, summaryQuery.data],
  );

  const sections = buildSections(report);

  return (
    <div className="argus-report grid min-w-0 grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_17rem] lg:items-start xl:grid-cols-[minmax(0,1fr)_19rem]">
      <article aria-label="Investigation report" className="flex min-w-0 max-w-[54rem] flex-col gap-10 break-words">
        {isHistorical ? (
          <div role="status" className="flex flex-col gap-2 border-l-2 border-semantic-insufficient bg-surface-annotation px-4 py-3 sm:flex-row sm:items-center sm:justify-between" data-print-hide>
            <p className="text-sm text-text-secondary">
              This report reflects the investigation as of timeline sequence {report.asOfSequence ?? "—"}, not its latest state.
            </p>
            <Button variant="outline" size="sm" onClick={jumpToLive}>
              Show latest
            </Button>
          </div>
        ) : null}

        <div className="flex flex-col gap-2 print:gap-1">
          <span className="font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-text-muted">Findings report · {report.incidentId}</span>
          <p className="hidden text-xl font-medium text-text-primary print:block">{report.title}</p>
        </div>

        {sections.map((section, index) => (
          <section key={section.id} aria-labelledby={`report-${section.id}`} className="flex scroll-mt-32 flex-col gap-4 break-inside-avoid-page">
            <NumberedHeading index={index + 1} title={section.title} id={`report-${section.id}`}>
              {section.provenance}
            </NumberedHeading>
            {section.body}
          </section>
        ))}
      </article>

      <ReportAside report={report} sections={sections} />
    </div>
  );
}

interface ReportSection {
  id: string;
  title: string;
  provenance?: ReactNode;
  body: ReactNode;
}

function buildSections(report: InvestigationReport): ReportSection[] {
  const sections: ReportSection[] = [];

  sections.push({
    id: "summary",
    title: "Executive summary",
    provenance: report.summary.available ? (
      <span className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">{report.source === "live" ? "Run summary" : "Replay narrative"}</span>
    ) : report.hypothesis.available ? (
      <ProvenanceLabel kind="model" />
    ) : null,
    body: report.summary.available ? (
      <p className="text-[0.9375rem] leading-relaxed text-text-primary">{report.summary.value}</p>
    ) : report.hypothesis.available ? (
      <p className="text-[0.9375rem] leading-relaxed text-text-primary">{report.hypothesis.value}</p>
    ) : (
      <UnavailableState reason={report.summary.reason} />
    ),
  });

  sections.push({
    id: "assessment",
    title: "Causal assessment",
    provenance: <ProvenanceLabel kind="model" />,
    body: <AssessmentSection report={report} />,
  });

  sections.push({
    id: "confidence",
    title: "Confidence",
    provenance: <ProvenanceLabel kind="model" />,
    body: report.confidence.available ? (
      <div className="flex flex-col gap-4">
        <div className="flex items-baseline gap-3">
          <span className="font-mono text-3xl tabular-nums text-text-primary">{formatConfidence(report.confidence.value.value) ?? String(report.confidence.value.value)}</span>
          <span className="text-sm text-text-muted">model-reported confidence in the hypothesis</span>
        </div>
        {report.confidence.value.components && Object.keys(report.confidence.value.components).length > 0 ? (
          <RecordTable record={report.confidence.value.components} caption="Confidence components" />
        ) : null}
        <p className="text-xs leading-relaxed text-text-muted">
          Confidence is the model&rsquo;s own estimate. It is not a grounding verdict and does not establish that any claim is correct.
        </p>
      </div>
    ) : (
      <UnavailableState reason={report.confidence.reason} />
    ),
  });

  sections.push({
    id: "decision",
    title: "Human decision and proposed action",
    provenance: <ProvenanceLabel kind="human" />,
    body: <DecisionSection report={report} />,
  });

  sections.push({
    id: "outcome",
    title: "Outcome and recovery",
    body: (
      <div className="flex flex-col gap-4">
        {report.recovery.available ? (
          <RecordTable record={report.recovery.value} caption="Recovery check" />
        ) : (
          <UnavailableState reason={report.recovery.reason} />
        )}
        {report.postmortem ? (
          <div className="flex flex-col gap-2">
            <ProvenanceLabel kind="model" />
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-text-secondary">{report.postmortem}</p>
          </div>
        ) : null}
      </div>
    ),
  });

  if (report.evaluation) {
    const evaluation = report.evaluation;
    sections.push({
      id: "evaluation",
      title: "Evaluation against ground truth",
      provenance: <ProvenanceLabel kind="evaluator" />,
      body: (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge
              status={evaluation.overallPass === null ? "not_assessable" : evaluation.overallPass ? "supported" : "failed"}
              label={evaluation.overallPass === null ? "Overall: not recorded" : evaluation.overallPass ? "Overall: pass" : "Overall: fail"}
            />
            <span className="text-xs text-text-muted">Scored after the run against the chaos scenario&rsquo;s known fault.</span>
          </div>
          <ul className="grid grid-cols-1 gap-px overflow-hidden rounded-md border border-rule-quiet bg-rule-quiet sm:grid-cols-2">
            {evaluation.dimensions.map((dimension) => (
              <li key={dimension.field} className="flex items-center justify-between gap-3 bg-surface-field px-3 py-2.5">
                <span className="text-sm text-text-secondary">{dimension.label}</span>
                <span
                  className={cn(
                    "font-mono text-xs",
                    dimension.correct === null ? "text-text-muted" : dimension.correct ? "text-semantic-supported" : "text-semantic-failed",
                  )}
                >
                  {dimension.correct === null ? "Not recorded" : dimension.correct ? "Correct" : "Incorrect"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ),
    });
  }

  sections.push({
    id: "evidence",
    title: "Evidence references",
    body: <EvidenceReferences report={report} />,
  });

  sections.push({
    id: "timeline",
    title: "Timeline",
    body:
      report.timeline.length === 0 ? (
        <p className="text-sm text-text-muted">No timeline entries recorded.</p>
      ) : (
        <ol aria-label="Report timeline" className="flex flex-col">
          {report.timeline.map((entry) => (
            <li key={entry.id} className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-3 border-l border-rule-standard py-1.5 pl-3 sm:grid-cols-[3.5rem_4.5rem_minmax(0,1fr)]">
              <span className="font-mono text-[0.6875rem] tabular-nums text-text-muted">seq {entry.sequence}</span>
              <span className="hidden font-mono text-[0.6875rem] tabular-nums text-text-muted sm:inline">{formatRelativeMs(entry.timestampRelativeMs) ?? ""}</span>
              <span className="min-w-0 text-sm text-text-secondary">
                <span className="text-text-primary">{entry.title}</span>
                <span className="text-text-muted"> · {entry.actor}</span>
              </span>
            </li>
          ))}
        </ol>
      ),
  });

  if (report.limitations.length > 0) {
    sections.push({
      id: "limitations",
      title: "Known limitations",
      body: (
        <ul className="flex list-disc flex-col gap-2 pl-5 text-sm leading-relaxed text-text-secondary marker:text-text-muted">
          {report.limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
      ),
    });
  }

  return sections;
}

function AssessmentSection({ report }: { report: InvestigationReport }) {
  return (
    <div className="flex flex-col gap-5">
      {report.claims.available ? (
        <div className="overflow-x-auto rounded-md border border-rule-quiet">
          <table className="w-full min-w-[40rem] border-collapse text-left text-sm">
            <caption className="sr-only">Causal claims with citations and grounding verdicts</caption>
            <thead>
              <tr className="border-b border-rule-quiet bg-surface-annotation font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">
                <th scope="col" className="px-3 py-2 font-medium">Claim</th>
                <th scope="col" className="px-3 py-2 font-medium">Cites</th>
                <th scope="col" className="px-3 py-2 font-medium">Structural · V2</th>
                <th scope="col" className="px-3 py-2 font-medium">Semantic · V3</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule-quiet">
              {report.claims.value.map((claim) => (
                <ClaimRow key={claim.field} claim={claim} />
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {report.hypothesis.available ? (
            <blockquote className="border-l-2 border-rule-emphasized pl-4 text-sm leading-relaxed text-text-primary">{report.hypothesis.value}</blockquote>
          ) : null}
          <UnavailableState reason={report.claims.reason} />
        </div>
      )}

      {report.liveFindings ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <FindingList title="Supported claims" items={report.liveFindings.supported} status="supported" />
          <FindingList title="Contradicted claims" items={report.liveFindings.contradicted} status="contradicted" />
          <FindingList title="Missing evidence" items={report.liveFindings.missing} status="insufficient" />
        </div>
      ) : null}

      <p className="text-xs leading-relaxed text-text-muted">
        Claims are the model&rsquo;s causal hypothesis. A citation records which evidence a claim pointed to; structural grounding checks the
        citation is well-formed, and semantic support (when assessed) checks whether the evidence actually establishes the claim.
      </p>
    </div>
  );
}

function ClaimRow({ claim }: { claim: ReportClaim }) {
  const setView = useInvestigationTheaterStore((state) => state.setView);
  const selectClaim = useInvestigationTheaterStore((state) => state.selectClaim);
  return (
    <tr className="align-top">
      <td className="px-3 py-3">
        <button
          type="button"
          onClick={() => {
            selectClaim(claim.field);
            setView("evidence_graph");
          }}
          className="group flex flex-col gap-0.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
        >
          <span className="text-xs text-text-muted group-hover:text-text-secondary">{claim.label}</span>
          <span className="break-words text-sm text-text-primary underline-offset-4 group-hover:underline">{claim.value}</span>
        </button>
      </td>
      <td className="px-3 py-3">
        <EvidenceRefList refs={claim.refs} />
      </td>
      <td className="px-3 py-3">
        <GroundingCell grounding={claim.structural} />
      </td>
      <td className="px-3 py-3">
        <GroundingCell grounding={claim.semantic} />
      </td>
    </tr>
  );
}

function GroundingCell({ grounding }: { grounding: ReportGrounding | { unavailable: string } }) {
  if ("unavailable" in grounding) {
    return (
      <span className="text-xs text-text-muted" title={grounding.unavailable}>
        Not assessed
      </span>
    );
  }
  return <StatusBadge status={grounding.role} label={grounding.headline} />;
}

function EvidenceRefList({ refs }: { refs: ReportClaim["refs"] }) {
  const setView = useInvestigationTheaterStore((state) => state.setView);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);
  if (refs.length === 0) return <span className="text-xs text-text-muted">None</span>;
  return (
    <span className="flex flex-wrap gap-1">
      {refs.map(({ ref, evidenceId }) => {
        return evidenceId ? (
          <button
            key={ref}
            type="button"
            onClick={() => {
              selectEvidence(evidenceId);
              setView("evidence");
            }}
            className="rounded-sm border border-rule-standard px-1.5 py-px font-mono text-[0.6875rem] text-text-secondary transition-colors hover:border-rule-emphasized hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
            aria-label={`Open evidence ${ref}`}
          >
            {ref}
          </button>
        ) : (
          <span key={ref} className="rounded-sm border border-dashed border-rule-standard px-1.5 py-px font-mono text-[0.6875rem] text-text-muted" title="Cited evidence was not found in this investigation's evidence list.">
            {ref}
          </span>
        );
      })}
    </span>
  );
}

function FindingList({ title, items, status }: { title: string; items: string[]; status: string }) {
  return (
    <div className="flex flex-col gap-2 rounded-md border border-rule-quiet bg-surface-field p-3">
      <div className="flex items-center justify-between gap-2">
        <StatusBadge status={status} label={title} />
        <span className="font-mono text-xs tabular-nums text-text-muted">{items.length}</span>
      </div>
      {items.length === 0 ? (
        <p className="text-xs text-text-muted">None recorded.</p>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {items.map((item) => (
            <li key={item} className="break-words text-sm leading-snug text-text-secondary">
              {item}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function DecisionSection({ report }: { report: InvestigationReport }) {
  return (
    <div className="flex flex-col gap-4">
      {report.approval.available ? (
        <div className="flex flex-col gap-3 border-l-2 border-semantic-human pl-4">
          <div className="flex flex-wrap items-center gap-2">
            {report.approval.value.decision ? (
              <StatusBadge status="pending_human" label={`Decision: ${formatDecision(report.approval.value.decision)}`} />
            ) : report.approval.value.required && !report.approval.value.resolved ? (
              <StatusBadge status="pending_human" label="Awaiting human decision" />
            ) : (
              <span className="text-sm text-text-secondary">{report.approval.value.required ? "Resolved" : "No approval was required"}</span>
            )}
          </div>
          <KeyValueList
            layout="inline"
            rows={[
              { label: "Required", value: report.approval.value.required ? "Yes" : "No" },
              { label: "Reason", value: report.approval.value.reason ?? <span className="text-text-muted">Not recorded</span> },
            ]}
          />
        </div>
      ) : (
        <UnavailableState reason={report.approval.reason} />
      )}
      {report.actionProposal.available ? (
        <div className="flex flex-col gap-2">
          <ProvenanceLabel kind="model" />
          <RecordTable record={report.actionProposal.value} caption="Proposed remediation action" />
        </div>
      ) : null}
    </div>
  );
}

function EvidenceReferences({ report }: { report: InvestigationReport }) {
  const setView = useInvestigationTheaterStore((state) => state.setView);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);
  if (report.evidence.length === 0) return <p className="text-sm text-text-muted">No evidence recorded.</p>;
  return (
    <ol aria-label="Evidence references" className="flex flex-col divide-y divide-rule-quiet rounded-md border border-rule-quiet">
      {report.evidence.map((item) => (
        <li key={item.evidenceId}>
          <button
            type="button"
            onClick={() => {
              selectEvidence(item.evidenceId);
              setView("evidence");
            }}
            className="grid w-full grid-cols-[2.5rem_minmax(0,1fr)] gap-3 px-3 py-2.5 text-left transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring"
          >
            <span className="font-mono text-xs tabular-nums text-text-muted">{item.ref}</span>
            <span className="flex min-w-0 flex-col gap-1">
              <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <EvidenceKindTag kind={item.kind} />
                <span className="truncate font-mono text-xs text-text-secondary">{item.sourceName}</span>
              </span>
              {item.summary ? <span className="line-clamp-2 text-sm text-text-primary">{item.summary}</span> : null}
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

function RecordTable({ record, caption }: { record: Record<string, unknown>; caption: string }) {
  const rows = recordRows(record);
  if (rows.length === 0) return <p className="text-sm text-text-muted">{caption}: no fields recorded.</p>;
  return (
    <div className="flex flex-col gap-1.5">
      <span className="font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-text-muted">{caption}</span>
      <dl className="grid grid-cols-1 overflow-hidden rounded-md border border-rule-quiet sm:grid-cols-[minmax(8rem,12rem)_minmax(0,1fr)]">
        {rows.map((row) => (
          <div key={row.key} className="contents">
            <dt className="border-b border-rule-quiet bg-surface-annotation px-3 py-2 font-mono text-xs text-text-muted last-of-type:border-b-0">{row.key}</dt>
            <dd className="border-b border-rule-quiet px-3 py-2 font-mono text-xs break-words whitespace-pre-wrap text-text-secondary last-of-type:border-b-0">{row.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function ReportAside({ report, sections }: { report: InvestigationReport; sections: ReportSection[] }) {
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");
  useEffect(() => {
    if (copyState === "idle") return;
    const handle = window.setTimeout(() => setCopyState("idle"), 1800);
    return () => window.clearTimeout(handle);
  }, [copyState]);

  const decision = report.approval.available
    ? (formatDecision(report.approval.value.decision) ?? (report.approval.value.required && !report.approval.value.resolved ? "Awaiting decision" : report.approval.value.required ? "Resolved" : "Not required"))
    : "Not recorded";

  function downloadMarkdown() {
    const blob = new Blob([reportToMarkdown(report)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${report.incidentId}-findings-report.md`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <aside aria-label="Report details" className="flex min-w-0 flex-col gap-4 lg:sticky lg:top-32" data-print-hide>
      <div className="flex flex-col gap-4 rounded-lg border border-rule-standard bg-surface-inspector p-4">
        <div className="flex flex-col gap-1.5">
          <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">Report status</span>
          <span className="text-sm font-medium text-text-primary">Derived, not reviewed</span>
          <p className="text-xs leading-relaxed text-text-muted">
            Generated from the investigation record. ARGUS has no separate report review or sign-off step.
          </p>
        </div>
        <KeyValueList
          rows={[
            { label: "Source", value: report.source === "live" ? "Live investigation" : "Accepted replay" },
            { label: "Lifecycle", value: <LifecycleBadge status={report.lifecycleStatus} /> },
            { label: "Human decision", value: decision },
            { label: "As of", value: report.asOfSequence === null ? "No timeline yet" : `Sequence ${report.asOfSequence}`, mono: true },
          ]}
        />
        <div className="flex flex-col gap-2 border-t border-rule-quiet pt-4">
          <Button
            variant="outline"
            size="sm"
            className="justify-start"
            onClick={() => {
              navigator.clipboard?.writeText(reportToMarkdown(report)).then(
                () => setCopyState("copied"),
                () => setCopyState("failed"),
              );
            }}
          >
            {copyState === "copied" ? <Check aria-hidden /> : <ClipboardCopy aria-hidden />}
            {copyState === "copied" ? "Copied as Markdown" : copyState === "failed" ? "Copy failed" : "Copy as Markdown"}
          </Button>
          <Button variant="outline" size="sm" className="justify-start" onClick={downloadMarkdown}>
            <Download aria-hidden />
            Download .md
          </Button>
          <Button variant="ghost" size="sm" className="justify-start" onClick={() => window.print()}>
            <Printer aria-hidden />
            Print or save as PDF
          </Button>
          <span aria-live="polite" className="sr-only">
            {copyState === "copied" ? "Report copied to clipboard" : copyState === "failed" ? "Copy to clipboard failed" : ""}
          </span>
        </div>
      </div>

      <nav aria-label="Report contents" className="hidden flex-col gap-1 px-1 lg:flex">
        <span className="mb-1 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">Contents</span>
        {sections.map((section, index) => (
          <a
            key={section.id}
            href={`#report-${section.id}`}
            className="flex gap-2 rounded-sm py-0.5 text-xs text-text-secondary transition-colors hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
          >
            <span className="font-mono tabular-nums text-text-muted">{String(index + 1).padStart(2, "0")}</span>
            {section.title}
          </a>
        ))}
      </nav>
    </aside>
  );
}

function formatDecision(decision: string | null): string | null {
  if (!decision) return null;
  const spaced = decision.replace(/_/g, " ");
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}
