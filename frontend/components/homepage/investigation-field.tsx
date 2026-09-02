"use client";

import type { CSSProperties, ReactNode } from "react";
import { motion, useMotionValue, useTransform, type MotionValue } from "motion/react";
import {
  AXIS_TICKS,
  AXIS_Y,
  AUTHORITY_OUTCOMES,
  BOUNDARY_X,
  CITED_OBSERVATION,
  CLAIM_ANCHOR,
  CLAIM_NODE,
  COLUMN_RULES,
  DEPTH_RULES,
  DISTURBANCE,
  FIELD_HEIGHT,
  FIELD_WIDTH,
  OBSERVATIONS,
  RECOVERY_MARK,
  SIGNAL_SEGMENTS,
  SUPPORTING_OBSERVATIONS,
  type ObservationMark,
} from "@/lib/homepage/field-geometry";
import { CHAPTER_COUNT } from "@/lib/homepage/chapters";
import { cn } from "@/lib/utils";

/**
 * Phase 4: the persistent Investigation Field.
 *
 * One SVG survives the whole homepage. It is a narrative renderer over the
 * chapter model -- never application state, never a live view of anything.
 * Its layers arrive in narrative order:
 *
 *   01 a disturbance, and a signal with real gaps in it
 *   02 observations entering the field
 *   03 a chronology axis and an observation frontier
 *   04 a claim forming above the evidence
 *   05 the cited path, then the semantic verdict on it
 *   06 the Human Authority Boundary, which the field stops at
 *   07 a separately verified recovery mark beyond the boundary
 *   08 the whole investigation closed into one record
 *
 * Layer visibility is carried by eight CSS custom properties on a wrapper
 * element, so scroll updates never re-render React and never touch layout:
 * they write eight numbers that only affect `opacity`.
 *
 * The field is an enhancement in the strict sense that removing it costs the
 * reader nothing -- every fact it illustrates is stated in the chapter copy
 * beside it. `role="img"` with a real description keeps it announced rather
 * than silently skipped.
 */

type InvestigationFieldProps = {
  className?: string;
  /** Fractional chapter index (0 .. CHAPTER_COUNT-1) driven by scroll. */
  progress?: MotionValue<number>;
  /** Static rendering up to and including one chapter -- the in-flow
   * tablet/mobile marks. */
  chapterIndex?: number;
  /** Every layer drawn at once, as a measured map rather than a sequence.
   * This is the reduced-motion composition, not a degraded fallback. */
  complete?: boolean;
  /** Drops the smallest annotations so the field stays legible at in-flow
   * sizes. */
  compact?: boolean;
  /** Distinct ids for the accessible name, since more than one field can be
   * present on the page at different breakpoints. */
  idPrefix?: string;
};

const FIELD_DESCRIPTION =
  "A diagram of one investigation. Time runs left to right, from an alert to a closed record; evidence depth runs top to bottom, with raw observations low in the field and causal claims above them. Observations enter, acquire an order, and a claim forms above them. One citation path is checked structurally, then semantically, and is struck through. A vertical gold boundary marks the point past which the system may not act without a human. Recovery is verified beyond that boundary as a separate record.";

/**
 * Layer k (1-based) begins arriving just before chapter k starts and is
 * complete a quarter of the way into it -- a composed handoff rather than a
 * hard switch at the chapter edge (the Kage transition principle, applied
 * to opacity rather than to a camera).
 */
export function layerWindow(layer: number): [number, number] {
  return [layer - 1.42, layer - 0.78];
}

function ObservationGlyph({ mark }: { mark: ObservationMark }) {
  const size = mark.kind === "context" ? 5 : 3.5;

  if (mark.kind === "context") {
    // A diamond: retrieved context is interpreted material, not a raw read.
    return (
      <path
        d={`M ${mark.x} ${mark.y - size} L ${mark.x + size} ${mark.y} L ${mark.x} ${mark.y + size} L ${mark.x - size} ${mark.y} Z`}
        fill="var(--semantic-context)"
        fillOpacity={0.9}
      />
    );
  }
  if (mark.kind === "metric") {
    return <circle cx={mark.x} cy={mark.y} r={size} fill="var(--semantic-observation)" fillOpacity={0.92} />;
  }
  if (mark.kind === "deploy") {
    // Hollow and grey: deploy history is the one simulated source.
    return (
      <rect
        x={mark.x - size}
        y={mark.y - size}
        width={size * 2}
        height={size * 2}
        fill="none"
        stroke="var(--semantic-unavailable)"
        strokeWidth={1.4}
      />
    );
  }
  return (
    <rect
      x={mark.x - size}
      y={mark.y - size}
      width={size * 2}
      height={size * 2}
      fill="var(--semantic-observation)"
      fillOpacity={0.72}
    />
  );
}

export function InvestigationField({
  className,
  progress,
  chapterIndex,
  complete = false,
  compact = false,
  idPrefix = "investigation-field",
}: InvestigationFieldProps) {
  const titleId = `${idPrefix}-title`;
  const descId = `${idPrefix}-desc`;

  return (
    <FieldLayers
      className={cn("relative h-full w-full", className)}
      progress={progress}
      chapterIndex={chapterIndex}
      complete={complete}
    >
      <svg
        viewBox={`0 0 ${FIELD_WIDTH} ${FIELD_HEIGHT}`}
        className="h-full w-full"
        role="img"
        aria-labelledby={titleId}
        aria-describedby={descId}
        preserveAspectRatio="xMidYMid meet"
      >
        <title id={titleId}>The investigation field</title>
        <desc id={descId}>{FIELD_DESCRIPTION}</desc>

        {/* L0 -- structure. Always present: the field is measured before
            anything is put into it. */}
        <g stroke="var(--rule-standard)" strokeWidth={1} strokeOpacity={0.55} fill="none">
          {COLUMN_RULES.map((x) => (
            <line key={`col-${x}`} x1={x} y1={28} x2={x} y2={FIELD_HEIGHT - 28} />
          ))}
          {DEPTH_RULES.map((y) => (
            <line key={`depth-${y}`} x1={28} y1={y} x2={FIELD_WIDTH - 28} y2={y} />
          ))}
        </g>
        <g stroke="var(--rule-standard)" strokeWidth={1} fill="none">
          <path d="M 28 46 L 28 28 L 46 28" />
          <path d={`M ${FIELD_WIDTH - 46} 28 L ${FIELD_WIDTH - 28} 28 L ${FIELD_WIDTH - 28} 46`} />
          <path d={`M 28 ${FIELD_HEIGHT - 46} L 28 ${FIELD_HEIGHT - 28} L 46 ${FIELD_HEIGHT - 28}`} />
          <path
            d={`M ${FIELD_WIDTH - 46} ${FIELD_HEIGHT - 28} L ${FIELD_WIDTH - 28} ${FIELD_HEIGHT - 28} L ${FIELD_WIDTH - 28} ${FIELD_HEIGHT - 46}`}
          />
        </g>

        {/* L1 -- the disturbance, and a signal with real gaps in it. The
            gaps and their label are only true before observations arrive, so
            they fade out rather than persisting as a stale claim. */}
        <g style={{ opacity: "var(--fl-1)" }}>
          <g style={{ opacity: "var(--fl-1x)" }} stroke="var(--semantic-unavailable)" strokeWidth={2} strokeOpacity={0.5}>
            {SIGNAL_SEGMENTS.map((segment) => (
              <line
                key={`sig-${segment.x}`}
                x1={segment.x}
                y1={FIELD_HEIGHT - 62}
                x2={segment.x + segment.width}
                y2={FIELD_HEIGHT - 62}
              />
            ))}
          </g>
          <circle cx={DISTURBANCE.x} cy={DISTURBANCE.y} r={5} fill="var(--semantic-failed)" />
          {[16, 30, 46].map((radius, index) => (
            <circle
              key={`wave-${radius}`}
              cx={DISTURBANCE.x}
              cy={DISTURBANCE.y}
              r={radius}
              fill="none"
              stroke="var(--semantic-failed)"
              strokeWidth={1}
              strokeOpacity={0.42 - index * 0.11}
            />
          ))}
          {compact ? null : (
            <text
              x={DISTURBANCE.x + 58}
              y={DISTURBANCE.y + 4}
              className="fill-text-muted font-mono"
              fontSize={13}
              letterSpacing={0.6}
              style={{ opacity: "var(--fl-1x)" }}
            >
              signal incomplete
            </text>
          )}
        </g>

        {/* L2 -- observations enter the field. */}
        <g style={{ opacity: "var(--fl-2)" }}>
          {OBSERVATIONS.map((mark) => (
            <ObservationGlyph key={mark.id} mark={mark} />
          ))}
        </g>

        {/* L3 -- the field acquires an order. */}
        <g style={{ opacity: "var(--fl-3)" }}>
          <line x1={72} y1={AXIS_Y} x2={BOUNDARY_X - 24} y2={AXIS_Y} stroke="var(--rule-emphasized)" strokeWidth={1} />
          {AXIS_TICKS.map((x) => (
            <line
              key={`tick-${x}`}
              x1={x}
              y1={AXIS_Y - 5}
              x2={x}
              y2={AXIS_Y + 5}
              stroke="var(--rule-emphasized)"
              strokeWidth={1}
            />
          ))}
          <g stroke="var(--semantic-observation)" strokeWidth={1} strokeOpacity={0.22}>
            {OBSERVATIONS.map((mark) => (
              <line key={`stem-${mark.id}`} x1={mark.x} y1={mark.y + 6} x2={mark.tickX} y2={AXIS_Y - 6} />
            ))}
          </g>
          <line
            x1={630}
            y1={AXIS_Y + 26}
            x2={630}
            y2={196}
            stroke="var(--semantic-observation)"
            strokeWidth={1.5}
            strokeDasharray="5 6"
            strokeOpacity={0.6}
          />
          {compact ? null : (
            <text
              x={618}
              y={228}
              textAnchor="end"
              className="fill-text-muted font-mono"
              fontSize={12}
              letterSpacing={0.6}
              style={{ opacity: "var(--fl-3x)" }}
            >
              observation frontier
            </text>
          )}
        </g>

        {/* L4 -- a claim forms above the evidence. */}
        <g style={{ opacity: "var(--fl-4)" }}>
          <g stroke="var(--text-secondary)" strokeWidth={1} strokeOpacity={0.28}>
            {SUPPORTING_OBSERVATIONS.map((mark) => (
              <line key={`support-${mark.id}`} x1={mark.x} y1={mark.y} x2={CLAIM_ANCHOR.x} y2={CLAIM_ANCHOR.y} />
            ))}
          </g>
          <rect
            x={CLAIM_NODE.x}
            y={CLAIM_NODE.y}
            width={CLAIM_NODE.width}
            height={CLAIM_NODE.height}
            fill="var(--surface-inspector)"
            stroke="var(--rule-emphasized)"
            strokeWidth={1}
            rx={4}
          />
          {compact ? null : (
            <>
              <text
                x={CLAIM_NODE.x + 16}
                y={CLAIM_NODE.y + 25}
                className="fill-text-muted font-mono"
                fontSize={11}
                letterSpacing={1.4}
              >
                CLAIM
              </text>
              <text
                x={CLAIM_NODE.x + 16}
                y={CLAIM_NODE.y + 46}
                className="fill-text-secondary font-mono"
                fontSize={13}
              >
                failure_mechanism
              </text>
            </>
          )}
        </g>

        {/* L5 -- the citation path, then the verdict on it. */}
        <g style={{ opacity: "var(--fl-5)" }}>
          <line
            x1={CITED_OBSERVATION.x}
            y1={CITED_OBSERVATION.y}
            x2={CLAIM_ANCHOR.x}
            y2={CLAIM_ANCHOR.y}
            stroke="var(--semantic-observation)"
            strokeWidth={2}
          />
          <circle
            cx={CITED_OBSERVATION.x}
            cy={CITED_OBSERVATION.y}
            r={8}
            fill="none"
            stroke="var(--semantic-observation)"
            strokeWidth={1.5}
          />
          {/* V2 closes: the structural ring completes. */}
          <path
            d={`M ${CLAIM_NODE.x + CLAIM_NODE.width + 30} ${CLAIM_NODE.y - 4} a 17 17 0 1 1 -0.01 0`}
            fill="none"
            stroke="var(--semantic-supported)"
            strokeWidth={2}
          />
          {/* V3 breaks: the semantic ring is severed. */}
          <path
            d={`M ${CLAIM_NODE.x + CLAIM_NODE.width + 30} ${CLAIM_NODE.y + 52} a 17 17 0 1 1 -0.01 0`}
            fill="none"
            stroke="var(--semantic-failed)"
            strokeWidth={2}
            strokeDasharray="13 10"
          />
          {compact ? null : (
            <>
              <text
                x={CLAIM_NODE.x + CLAIM_NODE.width + 60}
                y={CLAIM_NODE.y + 6}
                className="fill-text-muted font-mono"
                fontSize={11}
                letterSpacing={0.8}
              >
                V2 structural
              </text>
              <text
                x={CLAIM_NODE.x + CLAIM_NODE.width + 60}
                y={CLAIM_NODE.y + 62}
                className="fill-text-muted font-mono"
                fontSize={11}
                letterSpacing={0.8}
              >
                V3 semantic
              </text>
            </>
          )}
          {/* The cited path is struck: cited, and still unsupported. */}
          <g stroke="var(--semantic-failed)" strokeWidth={2}>
            <line
              x1={CITED_OBSERVATION.x - 62}
              y1={CITED_OBSERVATION.y - 96}
              x2={CITED_OBSERVATION.x - 36}
              y2={CITED_OBSERVATION.y - 70}
            />
            <line
              x1={CITED_OBSERVATION.x - 36}
              y1={CITED_OBSERVATION.y - 96}
              x2={CITED_OBSERVATION.x - 62}
              y2={CITED_OBSERVATION.y - 70}
            />
          </g>
        </g>

        {/* L6 -- the Human Authority Boundary. */}
        <g style={{ opacity: "var(--fl-6)" }}>
          <line x1={BOUNDARY_X} y1={40} x2={BOUNDARY_X} y2={266} stroke="var(--semantic-human)" strokeWidth={2} />
          <line
            x1={BOUNDARY_X}
            y1={426}
            x2={BOUNDARY_X}
            y2={FIELD_HEIGHT - 40}
            stroke="var(--semantic-human)"
            strokeWidth={2}
          />
          <line
            x1={BOUNDARY_X}
            y1={266}
            x2={BOUNDARY_X}
            y2={426}
            stroke="var(--semantic-human)"
            strokeWidth={1}
            strokeDasharray="4 7"
            strokeOpacity={0.55}
          />
          {AUTHORITY_OUTCOMES.map((outcome) => (
            <g key={outcome.id}>
              <line
                x1={BOUNDARY_X + 10}
                y1={outcome.y}
                x2={BOUNDARY_X + 40}
                y2={outcome.y}
                stroke="var(--semantic-human)"
                strokeWidth={1}
                strokeOpacity={0.7}
              />
              <rect
                x={BOUNDARY_X + 40}
                y={outcome.y - 9}
                width={18}
                height={18}
                fill="none"
                stroke="var(--semantic-human)"
                strokeWidth={1.5}
              />
            </g>
          ))}
          {compact ? null : (
            <text
              x={BOUNDARY_X - 10}
              y={346}
              textAnchor="middle"
              transform={`rotate(-90 ${BOUNDARY_X - 10} 346)`}
              className="fill-semantic-human font-mono"
              fontSize={12}
              letterSpacing={1.6}
            >
              HUMAN AUTHORITY
            </text>
          )}
        </g>

        {/* L7 -- recovery, verified separately, past the boundary. */}
        <g style={{ opacity: "var(--fl-7)" }}>
          <line
            x1={BOUNDARY_X + 68}
            y1={AXIS_Y}
            x2={RECOVERY_MARK.x + 44}
            y2={AXIS_Y}
            stroke="var(--rule-emphasized)"
            strokeWidth={1}
          />
          <line
            x1={RECOVERY_MARK.x}
            y1={AXIS_Y - 8}
            x2={RECOVERY_MARK.x}
            y2={RECOVERY_MARK.y + 34}
            stroke="var(--semantic-supported)"
            strokeWidth={1}
            strokeOpacity={0.45}
          />
          {/* A pre/post pair inside measurement brackets -- recovery is a
              reading taken afterwards, never a success animation. */}
          <rect
            x={RECOVERY_MARK.x - 22}
            y={RECOVERY_MARK.y - 6}
            width={14}
            height={34}
            fill="var(--semantic-failed)"
            fillOpacity={0.5}
          />
          <rect x={RECOVERY_MARK.x + 10} y={RECOVERY_MARK.y + 16} width={14} height={12} fill="var(--semantic-supported)" />
          <path
            d={`M ${RECOVERY_MARK.x - 34} ${RECOVERY_MARK.y - 18} l -8 0 l 0 62 l 8 0`}
            fill="none"
            stroke="var(--semantic-supported)"
            strokeWidth={1.5}
          />
          <path
            d={`M ${RECOVERY_MARK.x + 36} ${RECOVERY_MARK.y - 18} l 8 0 l 0 62 l -8 0`}
            fill="none"
            stroke="var(--semantic-supported)"
            strokeWidth={1.5}
          />
        </g>

        {/* L8 -- the investigation closes into one record. */}
        <g style={{ opacity: "var(--fl-8)" }}>
          <rect
            x={56}
            y={56}
            width={FIELD_WIDTH - 112}
            height={FIELD_HEIGHT - 112}
            fill="none"
            stroke="var(--rule-emphasized)"
            strokeWidth={1}
          />
          {[
            [56, 56],
            [FIELD_WIDTH - 56, 56],
            [56, FIELD_HEIGHT - 56],
            [FIELD_WIDTH - 56, FIELD_HEIGHT - 56],
          ].map(([x, y]) => (
            <rect key={`corner-${x}-${y}`} x={x - 4} y={y - 4} width={8} height={8} fill="var(--text-secondary)" />
          ))}
          {compact ? null : (
            <text
              x={FIELD_WIDTH / 2}
              y={FIELD_HEIGHT - 34}
              textAnchor="middle"
              className="fill-text-muted font-mono"
              fontSize={12}
              letterSpacing={1.8}
            >
              ONE INSPECTABLE RECORD
            </text>
          )}
        </g>
      </svg>
    </FieldLayers>
  );
}

/**
 * Owns the eight layer variables.
 *
 * The eight `useTransform` calls are unconditional; when there is no scroll
 * progress they read a parked MotionValue and their output is discarded, so
 * the static and reduced-motion paths render plain markup with no motion
 * machinery attached to the DOM.
 */
function FieldLayers({
  children,
  className,
  progress,
  chapterIndex,
  complete,
}: {
  children: ReactNode;
  className?: string;
  progress?: MotionValue<number>;
  chapterIndex?: number;
  complete: boolean;
}) {
  const parked = useMotionValue(0);
  const source = progress ?? parked;

  const l1 = useTransform(source, layerWindow(1), [0, 1], { clamp: true });
  const l2 = useTransform(source, layerWindow(2), [0, 1], { clamp: true });
  const l3 = useTransform(source, layerWindow(3), [0, 1], { clamp: true });
  const l4 = useTransform(source, layerWindow(4), [0, 1], { clamp: true });
  const l5 = useTransform(source, layerWindow(5), [0, 1], { clamp: true });
  const l6 = useTransform(source, layerWindow(6), [0, 1], { clamp: true });
  const l7 = useTransform(source, layerWindow(7), [0, 1], { clamp: true });
  const l8 = useTransform(source, layerWindow(8), [0, 1], { clamp: true });

  // Two annotations stop being true as the narrative advances. "Signal
  // incomplete" describes chapter 01 only; the observation frontier is a
  // chapter-03 idea that the claim plane supersedes. Both fade out rather
  // than lingering as a stale assertion over a field that has moved on.
  const l1x = useTransform(source, [0.55, 1.35], [1, 0], { clamp: true });
  const l3x = useTransform(source, [3.1, 4.1], [1, 0], { clamp: true });

  if (progress) {
    return (
      <motion.div
        className={className}
        style={
          {
            "--fl-1": l1,
            "--fl-2": l2,
            "--fl-3": l3,
            "--fl-4": l4,
            "--fl-5": l5,
            "--fl-6": l6,
            "--fl-7": l7,
            "--fl-8": l8,
            "--fl-1x": l1x,
            "--fl-3x": l3x,
          } as CSSProperties
        }
      >
        {children}
      </motion.div>
    );
  }

  const style: Record<string, string> = {};
  for (let layer = 1; layer <= CHAPTER_COUNT; layer += 1) {
    const visible = complete || (chapterIndex !== undefined && chapterIndex + 1 >= layer);
    style[`--fl-${layer}`] = visible ? "1" : "0";
  }
  // `complete` is the reduced-motion map: it draws every state at once, so
  // both time-bound annotations are held rather than faded away.
  style["--fl-1x"] = complete || chapterIndex === 0 ? "1" : "0";
  style["--fl-3x"] = complete || (chapterIndex !== undefined && chapterIndex >= 2 && chapterIndex <= 3) ? "1" : "0";

  return (
    <div className={className} style={style as CSSProperties}>
      {children}
    </div>
  );
}
