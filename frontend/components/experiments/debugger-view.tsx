"use client";

import { useState } from "react";
import { ContaminationNotice } from "@/components/incidents/contamination-notice";
import type { Diagnosis, DiagnosisSummary, GroundTruth } from "@/lib/experiments/types";
import { cn } from "@/lib/utils";
import { BYOK_ENABLED, ByokJudge } from "./byok-judge";
import { VerdictMark, fieldLabel } from "./verdict";

const short = (id: string) => (id.startsWith("retrieval:") ? `runbook ${id.slice(-6)}` : id.split(":").slice(-2).join(" "));
const pretty = (value: unknown) => JSON.stringify(value, null, 2);

function againstTruth(field: string, value: string | null, truth: GroundTruth): string | null {
  const expected =
    field === "root_cause_component" ? truth.expected_root_cause_component
    : field === "symptom_component" ? truth.expected_symptom_component
    : undefined;
  if (expected === undefined) return null;
  if (expected === null) return value ? "Ground truth: no fault, so naming one is a false positive" : null;
  return value === expected ? "Matches ground truth" : `Does not match ground truth (${expected})`;
}

export function RunFacts({ summary }: { summary: DiagnosisSummary }) {
  const facts: [string, string][] = [
    ["Model", summary.models],
    ["Prompt", summary.promptVersion],
    ["Tool calls", String(summary.toolCalls)],
    ["Tokens", summary.inputTokens === null ? "not captured" : `${summary.inputTokens} in, ${summary.outputTokens} out`],
    ["Cost", summary.costUsd === null ? "not captured" : `$${summary.costUsd.toFixed(4)} estimated`],
    ["Duration", summary.durationSeconds === null ? "not captured" : `${summary.durationSeconds.toFixed(0)} s`],
  ];
  return (
    <dl className="flex flex-wrap gap-x-8 gap-y-2 border-y border-rule-standard py-3">
      {facts.map(([term, value]) => (
        <div key={term} className="min-w-0">
          <dt className="text-xs text-text-muted">{term}</dt>
          <dd className="font-mono text-xs break-words text-text-primary">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Claim by claim: what was said, what was cited, and what the calls returned. */
export function DebuggerView({
  diagnosis,
  summary,
  incidentId,
  truth,
}: {
  diagnosis: Diagnosis;
  summary: DiagnosisSummary;
  incidentId: string;
  truth: GroundTruth | null;
}) {
  const { audit, toolEvidence, retrieved, semantic, timeline } = diagnosis;
  const [selected, setSelected] = useState<string | null>(null);
  const tool = toolEvidence.find((e) => e.evidence_id === selected);
  const chunk = retrieved.find((e) => e.evidence_id === selected);
  const flag = (id: string) =>
    audit.failed_calls.includes(id) ? "failed"
    : audit.rejected_calls.includes(id) ? "rejected"
    : audit.empty_calls.includes(id) ? "no data"
    : "observed";

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <RunFacts summary={summary} />
      <ContaminationNotice incidentId={incidentId} />
      {audit.computed === "after_the_run" ? (
        <p className="text-xs text-text-muted">
          This audit was computed after the recorded run. It is a re-examination of stored output, not a new investigation.
        </p>
      ) : null}
      {audit.warnings.length ? (
        <ul className="flex flex-col gap-1 border-l-2 border-semantic-insufficient pl-3 text-sm text-text-secondary">
          {audit.warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      ) : null}
      <p className="text-sm text-text-secondary">
        <span className="text-text-muted">First observable anomaly in this investigation: </span>
        {audit.first_observed_anomaly
          ? `${audit.first_observed_anomaly.service}, ${audit.first_observed_anomaly.detail}`
          : "none of its calls returned one."}
      </p>

      <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="flex min-w-0 flex-col gap-6">
          <section aria-label="Claims">
            <h3 className="text-sm font-medium text-text-primary">Claims</h3>
            {audit.claims.length === 0 ? <p className="mt-2 text-sm text-text-muted">The run produced no claims.</p> : null}
            <ul className="mt-2 border-t border-rule-standard">
              {audit.claims.map((claim) => {
                const judged = semantic?.claims.find((c) => c.field === claim.field);
                const against = truth ? againstTruth(claim.field, claim.value, truth) : null;
                return (
                  <li key={claim.field} className="border-b border-rule-standard py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs text-text-muted">{fieldLabel(claim.field)}</span>
                      <VerdictMark verdict={claim.verdict} />
                    </div>
                    <p className="mt-1 text-sm break-words text-text-primary">{claim.value ?? "Not stated"}</p>
                    <p className="mt-1 text-xs text-text-secondary">{claim.reason}</p>
                    {against ? <p className="mt-1 text-xs font-medium text-text-primary">{against}</p> : null}
                    {judged ? (
                      <p className="mt-2 border-l-2 border-semantic-context pl-2 text-xs text-text-secondary">
                        Recorded semantic judgment ({judged.answers.map((a) => a.model).join(" then ")}):{" "}
                        <strong className="font-medium text-text-primary">{judged.status.replace(/_/g, " ")}</strong>. {judged.reason}
                      </p>
                    ) : null}
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {claim.evidence.length === 0 ? <span className="text-xs text-text-muted">No evidence cited.</span> : null}
                      {claim.evidence.map((e) => (
                        <button
                          key={`${e.evidence_id}-${e.relationship}`}
                          type="button"
                          aria-pressed={selected === e.evidence_id}
                          onClick={() => setSelected(e.evidence_id)}
                          className="rounded-sm border border-rule-standard px-2 py-0.5 font-mono text-xs text-text-secondary aria-pressed:bg-surface-selected aria-pressed:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
                        >
                          {e.relationship}: {short(e.evidence_id)} ({e.kind.replace(/_/g, " ")})
                        </button>
                      ))}
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>

          <section aria-label="Tool calls">
            <h3 className="text-sm font-medium text-text-primary">Tool calls</h3>
            {toolEvidence.length === 0 ? <p className="mt-2 text-sm text-text-muted">No tool was called.</p> : null}
            <ol className="mt-2 border-t border-rule-standard">
              {toolEvidence.map((e) => (
                <li key={e.evidence_id} className="border-b border-rule-quiet">
                  <button
                    type="button"
                    aria-pressed={selected === e.evidence_id}
                    onClick={() => setSelected(e.evidence_id)}
                    className="flex w-full flex-wrap items-baseline justify-between gap-2 py-1.5 text-left font-mono text-xs hover:bg-surface-hover aria-pressed:bg-surface-selected focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring"
                  >
                    <span className="min-w-0 break-words text-text-primary">
                      {e.tool}({Object.entries(e.args).map(([k, v]) => `${k}=${String(v)}`).join(", ")})
                    </span>
                    <span className={cn(flag(e.evidence_id) === "observed" ? "text-text-muted" : "text-semantic-insufficient")}>
                      {flag(e.evidence_id)}
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          </section>
        </div>

        <aside aria-label="Evidence detail" aria-live="polite" className="min-w-0 self-start rounded-lg border border-rule-standard bg-surface-inspector p-3 lg:sticky lg:top-20">
          {tool ? (
            <>
              <p className="font-mono text-xs break-words text-text-muted">{tool.evidence_id}</p>
              <p className="mt-1 text-sm text-text-primary">
                {tool.tool}, {flag(tool.evidence_id)}
              </p>
              <h4 className="mt-3 text-xs text-text-muted">Input</h4>
              <pre className="mt-1 overflow-x-auto font-mono text-xs text-text-secondary">{pretty(tool.args)}</pre>
              <h4 className="mt-3 text-xs text-text-muted">Output</h4>
              <pre className="mt-1 max-h-96 overflow-auto font-mono text-xs text-text-secondary">{pretty(tool.result)}</pre>
            </>
          ) : chunk ? (
            <>
              <p className="font-mono text-xs break-words text-text-muted">{chunk.evidence_id}</p>
              <p className="mt-1 text-sm text-text-primary">Retrieved text, not an observation of this incident</p>
              <p className="mt-2 text-xs whitespace-pre-wrap text-text-secondary">{chunk.text ?? chunk.summary}</p>
            </>
          ) : selected ? (
            <p className="text-sm text-text-muted">{selected} is not among this run&apos;s recorded evidence.</p>
          ) : (
            <p className="text-sm text-text-muted">Select cited evidence or a tool call to see exactly what it returned.</p>
          )}
        </aside>
      </div>

      {BYOK_ENABLED && diagnosis.judgeRequest ? <ByokJudge document={diagnosis.judgeRequest} /> : null}

      <details>
        <summary className="cursor-pointer text-sm text-text-primary">Execution timeline ({timeline.length} recorded steps)</summary>
        <ol className="mt-2 border-t border-rule-standard">
          {timeline.map((step, i) => (
            <li key={i} className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-2 border-b border-rule-quiet py-1 text-xs">
              <span className="font-mono text-text-muted">{step.offsetSeconds === null ? "" : `+${step.offsetSeconds.toFixed(1)} s`}</span>
              <span className="min-w-0 break-words text-text-secondary">
                <span className="text-text-primary">{step.label}</span>
                {step.detail ? ` · ${step.detail}` : ""}
              </span>
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
