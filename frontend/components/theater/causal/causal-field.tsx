"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { MetaLabel } from "@/components/primitives/typography";
import { EmptyState } from "@/components/primitives/states";
import { DrawEvidenceConnection } from "@/components/motion/primitives";
import type { EvidencePresentation, IncidentPresentationProjection, TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { laneForTimelineEntry, placeTimelineOnLanes, type FieldLaneId } from "@/lib/investigation/field-lanes";
import { cn } from "@/lib/utils";
import { Map as MapIcon } from "lucide-react";
import { ObservationFrontier } from "./observation-frontier";
import { FieldRecordMark } from "./field-record-mark";

const LANE_LABEL_WIDTH = 140;
const LANE_LABEL_WIDTH_NARROW = 84;
const RIGHT_PAD = 80;
const ROW_H = 54;
const HEADER_H = 20;
const FRONTIER_LABEL_H = 30;
const MIN_SLOT = 22;
const MAX_SLOT = 64;
const MIN_FIELD_HEIGHT = 264;

interface EvidencePlacement {
  evidence: EvidencePresentation;
  ordinal: number;
}

/** x of the earliest timeline record that cites this evidence id; falls
 * back to sequential order after the last citing record so an uncited
 * appendix entry still has a deterministic slot. */
function placeEvidence(evidence: EvidencePresentation[], timeline: TimelineEntryPresentation[]): EvidencePlacement[] {
  let fallback = 0;
  return evidence.map((entry) => {
    const citingIndex = timeline.findIndex((record) => record.evidenceIds.includes(entry.evidenceId));
    if (citingIndex >= 0) {
      fallback = Math.max(fallback, citingIndex);
      return { evidence: entry, ordinal: citingIndex };
    }
    return { evidence: entry, ordinal: fallback };
  });
}

export function CausalField({
  projection,
  effectiveCursorOrdinal,
  isHistorical,
  frontierLabel,
  selectedRecordId,
  selectedEvidenceId,
  onSelectRecord,
  onSelectEvidence,
  className,
}: {
  projection: IncidentPresentationProjection;
  /** Index into `projection.timeline` of the scrub cursor / frontier. */
  effectiveCursorOrdinal: number;
  isHistorical: boolean;
  frontierLabel: string;
  selectedRecordId: string | null;
  selectedEvidenceId: string | null;
  onSelectRecord: (id: string | null) => void;
  onSelectEvidence: (id: string | null) => void;
  className?: string;
}) {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [containerWidth, setContainerWidth] = useState(0);

  const measure = useCallback(() => {
    const node = scrollRef.current;
    if (node) setContainerWidth(node.clientWidth);
  }, []);

  useLayoutEffect(() => {
    measure();
    const node = scrollRef.current;
    if (!node || typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", measure);
      return () => window.removeEventListener("resize", measure);
    }
    const observer = new ResizeObserver(() => measure());
    observer.observe(node);
    return () => observer.disconnect();
  }, [measure]);

  const timeline = projection.timeline;

  // Selecting a record that is no longer inside the current as-of prefix
  // clears itself — the same self-healing pattern the Evidence Graph uses
  // for a stale ?claim=. It never invents a record and never blocks render.
  useEffect(() => {
    if (selectedRecordId && !timeline.some((entry) => entry.id === selectedRecordId)) {
      onSelectRecord(null);
    }
  }, [selectedRecordId, timeline, onSelectRecord]);

  const { lanes } = useMemo(() => placeTimelineOnLanes(timeline), [timeline]);
  const laneById = useMemo(() => {
    const map = new Map<string, FieldLaneId>();
    for (const entry of timeline) map.set(entry.id, laneForTimelineEntry(entry));
    return map;
  }, [timeline]);
  const evidencePlacements = useMemo(
    () => placeEvidence(projection.evidence, timeline),
    [projection.evidence, timeline],
  );

  const labelWidth = containerWidth > 0 && containerWidth < 560 ? LANE_LABEL_WIDTH_NARROW : LANE_LABEL_WIDTH;
  const denom = Math.max(timeline.length - 1, 1);
  const available = Math.max(containerWidth - labelWidth - RIGHT_PAD, denom * MIN_SLOT);
  const slot = Math.min(MAX_SLOT, Math.max(MIN_SLOT, containerWidth === 0 ? MAX_SLOT : available / denom));
  const contentWidth = labelWidth + slot * denom + RIGHT_PAD;

  // Row assignment: canonical lane rows, plus a dedicated Evidence row
  // immediately below Observations when there is any evidence.
  const rows = useMemo(() => {
    const out: { key: string; kind: "lane" | "evidence"; laneId?: FieldLaneId; label: string; description: string }[] = [];
    for (const lane of lanes) {
      out.push({ key: lane.def.id, kind: "lane", laneId: lane.def.id, label: lane.def.label, description: lane.def.description });
      if (lane.def.id === "observation" && evidencePlacements.length > 0) {
        out.push({ key: "evidence", kind: "evidence", label: "Evidence", description: "Provenance-addressable records cited by the investigation." });
      }
    }
    if (!lanes.some((lane) => lane.def.id === "observation") && evidencePlacements.length > 0) {
      out.push({ key: "evidence", kind: "evidence", label: "Evidence", description: "Provenance-addressable records cited by the investigation." });
    }
    return out;
  }, [lanes, evidencePlacements.length]);

  const rowIndex = useMemo(() => {
    const map = new Map<string, number>();
    rows.forEach((row, index) => map.set(row.key, index));
    return map;
  }, [rows]);

  const naturalHeight = HEADER_H + rows.length * ROW_H + FRONTIER_LABEL_H;
  const totalHeight = Math.max(naturalHeight, MIN_FIELD_HEIGHT);
  const topInset = Math.max(0, (totalHeight - naturalHeight) / 2);

  const x = useCallback((ordinal: number) => labelWidth + ordinal * slot, [labelWidth, slot]);
  const laneRowY = useCallback(
    (key: string) => topInset + HEADER_H + (rowIndex.get(key) ?? 0) * ROW_H + ROW_H / 2,
    [rowIndex, topInset],
  );

  const frontierOrdinal = Math.max(0, Math.min(effectiveCursorOrdinal, timeline.length - 1));
  const frontierX = x(frontierOrdinal);
  const frontierAlign: "left" | "right" = frontierX > contentWidth - 150 ? "right" : "left";

  // Keep the frontier (the most recent as-of records) in view: if the field
  // overflows its scroller, park the frontier ~96px from the right edge.
  useEffect(() => {
    const node = scrollRef.current;
    if (!node || containerWidth === 0) return;
    if (contentWidth <= containerWidth) {
      node.scrollLeft = 0;
      return;
    }
    node.scrollLeft = Math.max(0, frontierX - containerWidth + 96);
  }, [frontierX, contentWidth, containerWidth]);

  const selectedRecord = selectedRecordId ? timeline.find((entry) => entry.id === selectedRecordId) ?? null : null;

  // Citation connectors: only for an authoritative record<->evidence
  // citation (record.evidenceIds). Never between arbitrary records.
  const connectors = useMemo(() => {
    if (evidencePlacements.length === 0) return [];
    const evByOrdinal = new Map(evidencePlacements.map((placement) => [placement.evidence.evidenceId, placement]));
    const lines: { key: string; x1: number; y1: number; x2: number; y2: number; available: boolean }[] = [];
    const evidenceY = laneRowY("evidence");

    const pushForRecord = (record: TimelineEntryPresentation | null | undefined) => {
      if (!record) return;
      const y1 = laneRowY(laneById.get(record.id) ?? "observation");
      const ord = timeline.findIndex((entry) => entry.id === record.id);
      for (const evidenceId of record.evidenceIds) {
        const placement = evByOrdinal.get(evidenceId);
        if (!placement) continue;
        lines.push({
          key: `${record.id}->${evidenceId}`,
          x1: x(ord),
          y1,
          x2: x(placement.ordinal),
          y2: evidenceY,
          available: true,
        });
      }
    };

    if (selectedRecord) pushForRecord(selectedRecord);
    if (selectedEvidenceId) {
      for (const record of timeline) {
        if (record.evidenceIds.includes(selectedEvidenceId)) pushForRecord(record);
      }
    }
    return lines;
  }, [evidencePlacements, laneById, laneRowY, selectedRecord, selectedEvidenceId, timeline, x]);

  if (timeline.length === 0) {
    return (
      <div className={className}>
        <MetaLabel className="mb-3" as="h3">
          Chronological field
        </MetaLabel>
        <EmptyState
          icon={<MapIcon className="size-6" />}
          title="No records to chart yet"
          description="The field forms as ARGUS records each step of the investigation."
        />
      </div>
    );
  }

  return (
    <div className={cn("flex min-w-0 flex-col gap-2", className)}>
      <div className="flex items-baseline justify-between gap-3">
        <MetaLabel as="h3">Chronological field</MetaLabel>
        <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">
          left to right · sequence order
        </span>
      </div>

      <div
        ref={scrollRef}
        className="relative overflow-x-auto overflow-y-hidden rounded-lg border border-rule-standard bg-surface-field"
        role="group"
        aria-label="Causal field: investigation records by sequence and record class"
      >
        <div className="relative" style={{ width: Math.max(contentWidth, containerWidth || 0), height: totalHeight }}>
          {/* lane rails + labels */}
          {rows.map((row) => {
            const y = laneRowY(row.key);
            return (
              <div key={row.key}>
                <div
                  className="absolute left-0 flex items-center pr-2"
                  style={{ top: y - ROW_H / 2, height: ROW_H, width: labelWidth }}
                >
                  <span
                    className={cn(
                      "truncate font-mono text-[0.625rem] uppercase tracking-[0.12em]",
                      row.kind === "evidence" ? "text-text-muted/80" : "text-text-secondary",
                    )}
                    title={row.description}
                  >
                    {row.label}
                  </span>
                </div>
                <div
                  aria-hidden
                  className="absolute border-t border-rule-quiet"
                  style={{ left: labelWidth, top: y, width: Math.max(contentWidth - labelWidth, 0) }}
                />
              </div>
            );
          })}

          {/* citation connector layer (authoritative citations only) */}
          {connectors.length > 0 ? (
            <svg
              className="pointer-events-none absolute inset-0"
              width={Math.max(contentWidth, containerWidth || 0)}
              height={totalHeight}
              aria-hidden="true"
            >
              {connectors.map((line) => (
                <DrawEvidenceConnection
                  key={line.key}
                  motionKey={line.key}
                  x1={line.x1}
                  y1={line.y1}
                  x2={line.x2}
                  y2={line.y2}
                  strokeWidth={1.5}
                  className="stroke-text-secondary/55"
                />
              ))}
            </svg>
          ) : null}

          {/* observation frontier */}
          <ObservationFrontier
            x={frontierX}
            top={topInset + HEADER_H - 6}
            height={rows.length * ROW_H + 12}
            label={frontierLabel}
            isHistorical={isHistorical}
            align={frontierAlign}
          />

          {/* record marks */}
          {rows
            .filter((row) => row.kind === "lane")
            .flatMap((row) => {
              const laneId = row.laneId!;
              return timeline
                .map((entry, ordinal) => ({ entry, ordinal }))
                .filter(({ entry }) => laneById.get(entry.id) === laneId)
                .map(({ entry, ordinal }) => {
                  const related =
                    selectedEvidenceId != null && entry.evidenceIds.includes(selectedEvidenceId);
                  return (
                    <FieldRecordMark
                      key={entry.id}
                      entry={entry}
                      lane={laneId}
                      x={x(ordinal)}
                      y={laneRowY(row.key)}
                      selected={entry.id === selectedRecordId}
                      atFrontier={ordinal === Math.min(effectiveCursorOrdinal, timeline.length - 1)}
                      related={related}
                      onSelect={(record) => onSelectRecord(record.id === selectedRecordId ? null : record.id)}
                    />
                  );
                });
            })}

          {/* evidence chips */}
          {evidencePlacements.map((placement) => {
            const selected = placement.evidence.evidenceId === selectedEvidenceId;
            const relatedToRecord =
              selectedRecord?.evidenceIds.includes(placement.evidence.evidenceId) ?? false;
            return (
              <button
                key={placement.evidence.evidenceId}
                type="button"
                aria-pressed={selected}
                aria-label={`Evidence ${placement.evidence.evidenceId}. ${placement.evidence.sourceName}. ${placement.evidence.summary ?? "No summary captured."}`}
                title={placement.evidence.summary ?? placement.evidence.evidenceId}
                onClick={() =>
                  onSelectEvidence(selected ? null : placement.evidence.evidenceId)
                }
                style={{ left: x(placement.ordinal), top: laneRowY("evidence") }}
                className={cn(
                  "absolute flex size-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-md",
                  "transition-[background-color,box-shadow] duration-[var(--motion-micro)]",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring hover:bg-surface-hover/60",
                  selected && "bg-surface-selected ring-2 ring-focus-ring",
                  !selected && relatedToRecord && "ring-1 ring-focus-ring/60",
                )}
              >
                <span
                  aria-hidden
                  className={cn(
                    "h-2 w-3 rounded-[1px] border border-text-muted",
                    placement.evidence.kind === "retrieved_context" ? "bg-transparent" : "bg-text-muted/40",
                  )}
                />
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
