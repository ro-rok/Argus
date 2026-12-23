"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Check, Copy, GitBranch } from "lucide-react";
import { EmptyState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { EvidenceKindTag, KeyValueList, ProvenanceLabel, SearchField, SegmentedControl } from "@/components/workspace/workspace-ui";
import { CITATION_MEANING, describeSemantic, describeStructural, isGroundingUnavailable } from "@/lib/investigation/grounding-presentation";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import {
  buildEvidenceAnalysis,
  filterEvidence,
  formatRelativeMs,
  humanizeField,
  type EvidenceAnalysisItem,
  type EvidenceCitation,
  type EvidenceKindFilter,
} from "@/lib/workspace/evidence-analysis";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { cn } from "@/lib/utils";

/**
 * The evidence ledger: every piece of evidence this investigation gathered,
 * with the observed content on one side and the model claims that cite it on
 * the other. Observation and interpretation are labelled separately and
 * never merged; a citation is shown as a citation, with its grounding
 * verdicts beside it, never as proof.
 */
export function EvidenceAnalysisView({
  projection,
  evidenceGraph,
  isHistorical,
}: {
  projection: IncidentPresentationProjection;
  evidenceGraph: Maybe<EvidenceGraphProjection>;
  isHistorical: boolean;
}) {
  const selectedEvidenceId = useInvestigationTheaterStore((state) => state.selectedEvidenceId);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);

  const [kind, setKind] = useState<EvidenceKindFilter>("all");
  const [query, setQuery] = useState("");
  const [citedOnly, setCitedOnly] = useState(false);
  const viewerRef = useRef<HTMLDivElement>(null);

  const analysis = useMemo(() => buildEvidenceAnalysis(projection.evidence, evidenceGraph), [projection.evidence, evidenceGraph]);
  const visible = useMemo(() => filterEvidence(analysis.items, { kind, query, citedOnly }), [analysis.items, kind, query, citedOnly]);

  // Selection is shared with the Investigation view's inspector. If the
  // stored id is not in the visible list, fall back to the first visible item
  // for display only -- without writing that fallback back to the store.
  const selected = visible.find((item) => item.evidence.evidenceId === selectedEvidenceId) ?? visible[0] ?? null;

  if (projection.evidence.length === 0) {
    const stillRunning = projection.lifecycleStatus === "running" || projection.lifecycleStatus === "starting" || projection.lifecycleStatus === "idle";
    return (
      <EmptyState
        title={stillRunning ? "No evidence gathered yet" : "No evidence recorded"}
        description={
          stillRunning
            ? "Tool observations and retrieved context appear here as ARGUS gathers them."
            : isHistorical
              ? "No evidence had been recorded at this point in the timeline. Jump to the latest state to see everything gathered."
              : "This investigation did not record any evidence."
        }
      />
    );
  }

  const { coverage } = analysis;

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-col gap-3 rounded-lg border border-rule-standard bg-surface-field p-4 lg:flex-row lg:items-center lg:justify-between">
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-5" aria-label="Evidence coverage">
          <CoverageStat label="Evidence items" value={coverage.total} />
          <CoverageStat label="Tool observations" value={coverage.toolObservations} />
          <CoverageStat label="Retrieved context" value={coverage.retrievedContext} />
          <CoverageStat label="Cited by a claim" value={coverage.cited ?? "—"} title={coverage.cited === null ? (analysis.citationsUnavailableReason ?? undefined) : undefined} />
          <CoverageStat label="Zero-match results" value={coverage.zeroMatch} tone={coverage.zeroMatch > 0 ? "insufficient" : "default"} />
        </dl>
        {isHistorical ? (
          <p className="font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-text-secondary">As of the selected timeline position</p>
        ) : null}
      </div>

      {!analysis.citationsAvailable && analysis.citationsUnavailableReason ? (
        <UnavailableState reason={`Claim citations: ${analysis.citationsUnavailableReason}`} />
      ) : null}

      <div className="grid min-w-0 grid-cols-1 gap-4 lg:grid-cols-[minmax(18rem,24rem)_minmax(0,1fr)] lg:items-start">
        <section aria-label="Evidence list" className="flex min-w-0 flex-col rounded-lg border border-rule-standard bg-surface-field">
          <div className="flex flex-col gap-2.5 border-b border-rule-quiet p-3">
            <SearchField label="Filter evidence" value={query} onChange={setQuery} placeholder="Filter by tool, id, or content" />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <SegmentedControl
                label="Evidence kind"
                value={kind}
                onChange={setKind}
                options={[
                  { value: "all", label: "All", count: coverage.total },
                  { value: "tool_observation", label: "Tool", count: coverage.toolObservations },
                  { value: "retrieved_context", label: "Context", count: coverage.retrievedContext },
                ]}
              />
              {analysis.citationsAvailable ? (
                <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-text-secondary">
                  <input
                    type="checkbox"
                    checked={citedOnly}
                    onChange={(event) => setCitedOnly(event.target.checked)}
                    className="size-3.5 accent-[var(--text-primary)]"
                  />
                  Cited only
                </label>
              ) : null}
            </div>
          </div>
          {visible.length === 0 ? (
            <p className="px-4 py-8 text-center text-sm text-text-muted">No evidence matches these filters.</p>
          ) : (
            <ul aria-label="Evidence items" className="max-h-[70vh] divide-y divide-rule-quiet overflow-y-auto">
              {visible.map((item) => (
                <li key={item.evidence.evidenceId}>
                  <EvidenceListRow
                    item={item}
                    ordinal={analysis.items.indexOf(item) + 1}
                    selected={selected?.evidence.evidenceId === item.evidence.evidenceId}
                    onSelect={() => {
                      selectEvidence(item.evidence.evidenceId);
                      if (window.matchMedia("(max-width: 1023px)").matches) {
                        viewerRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
                      }
                    }}
                  />
                </li>
              ))}
            </ul>
          )}
        </section>

        <div ref={viewerRef} className="min-w-0 scroll-mt-20 lg:sticky lg:top-32">
          {selected ? (
            <EvidenceViewer item={selected} ordinal={analysis.items.indexOf(selected) + 1} citationsAvailable={analysis.citationsAvailable} />
          ) : (
            <EmptyState title="Select evidence to inspect" description="Choose an item from the list to see what was observed and which claims cite it." />
          )}
        </div>
      </div>
    </div>
  );
}

function CoverageStat({ label, value, tone = "default", title }: { label: string; value: number | string; tone?: "default" | "insufficient"; title?: string }) {
  return (
    <div className="flex flex-col gap-1" title={title}>
      <dt className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">{label}</dt>
      <dd className={cn("font-mono text-lg leading-none tabular-nums", tone === "insufficient" ? "text-semantic-insufficient" : "text-text-primary")}>{value}</dd>
    </div>
  );
}

function EvidenceListRow({
  item,
  ordinal,
  selected,
  onSelect,
}: {
  item: EvidenceAnalysisItem;
  ordinal: number;
  selected: boolean;
  onSelect: () => void;
}) {
  const { evidence } = item;
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={cn(
        "relative flex w-full flex-col gap-1.5 px-4 py-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring",
        selected ? "bg-surface-selected" : "hover:bg-surface-hover",
      )}
    >
      <span aria-hidden className="argus-select-marker absolute inset-y-2 left-0 w-0.5 rounded-full bg-text-primary" />
      <span className="flex items-center justify-between gap-2">
        <EvidenceKindTag kind={evidence.kind} />
        <span className="font-mono text-[0.625rem] tabular-nums text-text-muted">E{ordinal}</span>
      </span>
      <span className="truncate font-mono text-xs text-text-secondary">{evidence.sourceName}</span>
      <span className="line-clamp-2 text-sm leading-snug text-text-primary">{evidence.summary ?? "No summary recorded."}</span>
      <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.6875rem] text-text-muted">
        {item.matchCount !== null ? (
          <span className={item.matchCount === 0 ? "text-semantic-insufficient" : undefined}>
            {item.matchCount} {item.matchCount === 1 ? "match" : "matches"}
          </span>
        ) : null}
        {item.citedBy !== null ? (
          <span>{item.citedBy.length === 0 ? "Not cited" : `Cited by ${item.citedBy.length} ${item.citedBy.length === 1 ? "claim" : "claims"}`}</span>
        ) : null}
        {formatRelativeMs(evidence.timestampRelativeMs) ? <span className="font-mono">{formatRelativeMs(evidence.timestampRelativeMs)}</span> : null}
      </span>
    </button>
  );
}

function EvidenceViewer({ item, ordinal, citationsAvailable }: { item: EvidenceAnalysisItem; ordinal: number; citationsAvailable: boolean }) {
  const { evidence } = item;
  const isTool = evidence.kind === "tool_observation";
  const [expanded, setExpanded] = useState(false);
  const detailIsLong = (evidence.detail?.length ?? 0) > 900;

  return (
    <article aria-label={`Evidence E${ordinal}`} className="flex min-w-0 flex-col rounded-lg border border-rule-standard bg-surface-inspector">
      <header className="flex flex-col gap-3 border-b border-rule-quiet p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <EvidenceKindTag kind={evidence.kind} />
          <span className="font-mono text-[0.625rem] tabular-nums text-text-muted">E{ordinal}</span>
          {/* A clean status restates the kind tag; only a non-clean one is worth a badge. */}
          {evidence.status && evidenceStatusRole(evidence.status, isTool) !== (isTool ? "observed" : "retrieved") ? (
            <StatusBadge status={evidenceStatusRole(evidence.status, isTool)} label={evidence.status} className="ml-auto" />
          ) : null}
        </div>
        <h3 className="break-words font-mono text-sm text-text-primary">{evidence.sourceName}</h3>
        <CopyableId id={evidence.evidenceId} />
      </header>

      <div className="flex flex-col gap-6 p-4 sm:p-5">
        <section aria-label="Observed content" className="flex flex-col gap-3">
          <ProvenanceLabel kind={isTool ? "observed" : "retrieved"} />
          <p className="text-xs leading-relaxed text-text-muted">
            {isTool
              ? "Returned by a tool call ARGUS made during this investigation. This is what the tool reported, not a conclusion."
              : "Retrieved from the knowledge base by similarity search. It is background context, not an observation of this incident."}
          </p>
          {evidence.summary ? <p className="text-sm leading-relaxed text-text-primary">{evidence.summary}</p> : null}
          {evidence.detail ? (
            <div className="relative">
              <pre
                className={cn(
                  "overflow-x-auto whitespace-pre-wrap break-words rounded-md border border-rule-quiet bg-surface-annotation p-3 font-mono text-xs leading-relaxed text-text-secondary",
                  detailIsLong && !expanded && "max-h-72 overflow-hidden",
                )}
              >
                {evidence.detail}
              </pre>
              {detailIsLong ? (
                <div className={cn("flex justify-center", !expanded && "absolute inset-x-0 bottom-0 bg-gradient-to-t from-surface-inspector pt-10 pb-2")}>
                  <Button variant="outline" size="xs" onClick={() => setExpanded((value) => !value)} aria-expanded={expanded}>
                    {expanded ? "Collapse" : "Show full content"}
                  </Button>
                </div>
              ) : null}
            </div>
          ) : (
            <UnavailableState variant="inline" reason="No raw content was recorded for this evidence item." />
          )}
        </section>

        <section aria-label="Provenance" className="flex flex-col gap-3">
          <h4 className="font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-text-secondary">Provenance</h4>
          <KeyValueList
            layout="inline"
            rows={[
              { label: "Provenance", value: evidence.provenanceClass ?? "Not recorded", mono: true },
              ...(evidence.occurredAt ? [{ label: "Recorded at", value: evidence.occurredAt, mono: true }] : []),
              ...(formatRelativeMs(evidence.timestampRelativeMs) ? [{ label: "Offset", value: `${formatRelativeMs(evidence.timestampRelativeMs)} from alert`, mono: true }] : []),
              ...(item.matchCount !== null ? [{ label: "Matches", value: String(item.matchCount), mono: true }] : []),
            ]}
          />
          {evidence.toolArgs && Object.keys(evidence.toolArgs).length > 0 ? (
            <div className="flex flex-col gap-1.5">
              <span className="font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-text-muted">Tool arguments</span>
              <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-md border border-rule-quiet bg-surface-annotation p-3 font-mono text-xs text-text-secondary">
                {JSON.stringify(evidence.toolArgs, null, 2)}
              </pre>
            </div>
          ) : null}
        </section>

        <section aria-label="Claims citing this evidence" className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5">
            <ProvenanceLabel kind="model" />
            <h4 className="text-sm font-medium text-text-primary">Claims that cite this evidence</h4>
            <p className="text-xs leading-relaxed text-text-muted">{CITATION_MEANING}</p>
          </div>
          {item.citedBy === null ? (
            <UnavailableState variant="inline" reason={citationsAvailable ? "Citation data is unavailable." : "Claim-level citation data is not available for this investigation source."} />
          ) : item.citedBy.length === 0 ? (
            <p className="text-sm text-text-muted">No causal claim cites this evidence.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {item.citedBy.map((citation) => (
                <li key={citation.claim.assertionField}>
                  <CitingClaim citation={citation} evidenceId={evidence.evidenceId} />
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </article>
  );
}

/** Maps a raw evidence status onto the canonical vocabulary. Only a clean
 * result keeps the observation/context colour; an error reads as failed and
 * anything unrecognised fails safe to "not assessable". */
function evidenceStatusRole(status: string, isTool: boolean): string {
  const normalized = status.toLowerCase();
  if (["ok", "success", "succeeded", "completed", "observed", "retrieved"].includes(normalized)) return isTool ? "observed" : "retrieved";
  if (["error", "failed", "failure", "timeout"].includes(normalized)) return "failed";
  return "not_assessable";
}

function CitingClaim({ citation, evidenceId }: { citation: EvidenceCitation; evidenceId: string }) {
  const setView = useInvestigationTheaterStore((state) => state.setView);
  const selectClaim = useInvestigationTheaterStore((state) => state.selectClaim);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);

  const structural = citation.grounding ? describeStructural(citation.grounding.structural) : null;
  const semantic = citation.grounding ? describeSemantic(citation.grounding.semantic) : null;

  return (
    <div className="flex flex-col gap-2 rounded-md border border-rule-quiet bg-surface-annotation p-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-xs font-medium text-text-secondary">
          {humanizeField(citation.claim.assertionField)} <span className="font-mono text-text-muted">· {citation.claim.assertionField}</span>
        </span>
        <Button
          variant="ghost"
          size="xs"
          onClick={() => {
            selectClaim(citation.claim.assertionField);
            selectEvidence(evidenceId);
            setView("evidence_graph");
          }}
        >
          <GitBranch aria-hidden />
          Open in graph
        </Button>
      </div>
      <p className="break-words text-sm text-text-primary">{citation.claim.value}</p>
      <div className="flex flex-wrap items-center gap-2">
        {structural && !isGroundingUnavailable(structural) ? (
          <StatusBadge status={structural.role} label={`Structural · ${structural.headline}`} />
        ) : (
          <span className="font-mono text-[0.6875rem] text-text-muted">Structural · not recorded</span>
        )}
        {semantic && !isGroundingUnavailable(semantic) ? (
          <StatusBadge status={semantic.role} label={`Semantic · ${semantic.headline}`} />
        ) : (
          <span className="font-mono text-[0.6875rem] text-text-muted">Semantic · not assessed</span>
        )}
      </div>
      {semantic && !isGroundingUnavailable(semantic) ? <p className="text-xs leading-relaxed text-text-muted">{semantic.statement}</p> : null}
    </div>
  );
}

function CopyableId({ id }: { id: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const handle = window.setTimeout(() => setCopied(false), 1500);
    return () => window.clearTimeout(handle);
  }, [copied]);
  return (
    <button
      type="button"
      onClick={() => {
        navigator.clipboard?.writeText(id).then(
          () => setCopied(true),
          () => undefined,
        );
      }}
      className="group inline-flex w-fit max-w-full items-center gap-1.5 rounded-sm font-mono text-[0.6875rem] text-text-muted hover:text-text-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      aria-label={`Copy evidence id ${id}`}
    >
      <span className="truncate">{id}</span>
      {copied ? <Check aria-hidden className="size-3 shrink-0 text-text-primary" /> : <Copy aria-hidden className="size-3 shrink-0 opacity-60 group-hover:opacity-100" />}
      <span aria-live="polite" className="sr-only">{copied ? "Copied" : ""}</span>
    </button>
  );
}
