"use client";

import { useEffect, type CSSProperties, type ReactNode } from "react";
import { motion, useMotionValue, useSpring, useTransform, type MotionValue } from "motion/react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { HERO, HERO_FIELD } from "@/lib/motion/homepage-choreography";
import {
  AXIS_TICKS,
  AXIS_Y,
  AUTHORITY_OUTCOMES,
  BOUNDARY_X,
  CITED_OBSERVATION,
  CLAIM_ANCHOR,
  CLAIM_NODE,
  CLAIM_SLOT,
  COLUMN_RULES,
  DEPTH_GRADUATIONS,
  DEPTH_RULES,
  DISTURBANCE,
  FIELD_HEIGHT,
  FIELD_WIDTH,
  FRAME,
  FRAME_BRACKET_ARM,
  FRAME_CORNERS,
  OBSERVATIONS,
  RECOVERY_MARK,
  SIGNAL_SEGMENTS,
  SUPPORTING_OBSERVATIONS,
  TIME_GRADUATIONS,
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
 * Layer visibility is carried by CSS custom properties on a wrapper element,
 * so scroll updates never re-render React and never touch layout: they write
 * numbers that only affect `opacity`, `stroke-dashoffset` and `transform`.
 *
 * Phase 8 adds three things and changes nothing about what the field means:
 *
 *  - AN ENTRANCE. The hero's copy of the field composes itself once, in the
 *    order an instrument is actually built: the frame is measured, the
 *    columns and depth bands are drawn, and only then does the disturbance
 *    enter it. This is CSS (see the Phase 8 block in globals.css), so it
 *    runs at first paint rather than waiting on hydration.
 *
 *  - INTRA LAYER SEQUENCING. A layer used to be one opacity ramp, so
 *    chapter 05's whole argument -- the cited path, the structural ring that
 *    closes, the semantic ring that does not -- arrived as a single
 *    undifferentiated fade. Each layer now resolves its own internal order
 *    from the same scroll scalar, using additional custom properties. There
 *    is still exactly one source of scroll truth.
 *
 *  - DEPTH. Structure and marks sit on two planes that respond very
 *    slightly to a fine pointer, and the whole field carries a 2.5px drift.
 *    Neither encodes anything; both are switched off for reduced motion and
 *    for coarse pointers.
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
  /** Phase 8: run the one-shot composing entrance. Only the hero's copy of
   * the field does this; the sticky and in-flow copies are already the
   * continuation of a field the reader has seen composed. */
  entrance?: boolean;
  /** Phase 8: the ambient drift and the pointer depth response. Hero only. */
  ambient?: boolean;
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

/**
 * Phase 8: a window for one step INSIDE a layer.
 *
 * `layerWindow` says when a chapter's material starts existing. This says
 * when one part of it resolves relative to the others, as a fraction of the
 * chapter's own span. Chapter 05 uses it to make the difference between a
 * structural check that closes and a semantic check that does not into two
 * separate, separately timed events rather than one fade.
 */
export function stepWindow(layer: number, from: number, to: number): [number, number] {
  const [start] = layerWindow(layer);
  return [start + from, start + to];
}

/** The straight line distance a dashed stroke has to cover, so a draw can be
 * expressed once as a dash length and reused for both the CSS entrance and
 * the scroll driven reveal. */
function span(x1: number, y1: number, x2: number, y2: number): number {
  return Math.round(Math.hypot(x2 - x1, y2 - y1)) + 2;
}

/** Circumference of the two verdict rings, r = 17. */
const RING_LENGTH = Math.round(2 * Math.PI * 17) + 2;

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

/** The two depth planes. Both read custom properties that are only ever set
 * when the pointer response is active, so every other instance of the field
 * renders an untransformed group and pays nothing. */
const FAR_PLANE: CSSProperties = {
  transform: "translate3d(var(--field-far-x, 0px), var(--field-far-y, 0px), 0)",
};
const NEAR_PLANE: CSSProperties = {
  transform: "translate3d(var(--field-near-x, 0px), var(--field-near-y, 0px), 0)",
};

/** Entrance timing for one element of the hero field, expressed relative to
 * the field's own origin beat. Returns nothing at all when the field is not
 * the one that composes, so no other instance carries entrance markup. */
function entranceStyle(
  entrance: boolean,
  beatKey: keyof typeof HERO_FIELD,
  offsetMs = 0,
  drawLength?: number,
): CSSProperties | undefined {
  if (!entrance) return undefined;
  const beat = HERO_FIELD[beatKey];
  const style: Record<string, string | number> = {
    "--argus-delay": `${HERO.fieldOrigin.delay + beat.delay + offsetMs}`,
    "--argus-dur": `${beat.duration}`,
  };
  if (drawLength !== undefined) {
    style.strokeDasharray = drawLength;
    style["--argus-draw-length"] = drawLength;
  }
  return style as CSSProperties;
}

export function InvestigationField({
  className,
  progress,
  chapterIndex,
  complete = false,
  compact = false,
  idPrefix = "investigation-field",
  entrance = false,
  ambient = false,
}: InvestigationFieldProps) {
  const titleId = `${idPrefix}-title`;
  const descId = `${idPrefix}-desc`;

  /** Only the composing field carries entrance classes. Everywhere else the
   * class list is empty, so the same markup renders inert. */
  const enter = (preset: "draw" | "mark" | "fade") => (entrance ? `argus-${preset}` : undefined);

  return (
    <FieldLayers
      className={cn("relative h-full w-full", ambient && "argus-field-drift", className)}
      progress={progress}
      chapterIndex={chapterIndex}
      complete={complete}
      ambient={ambient}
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

        {/* The far plane: structure only. It is measured before anything is
            put into it, and it moves least under the pointer, because it is
            the thing everything else is measured against. */}
        <g style={FAR_PLANE}>
          {/* L0 -- the minor coordinate grid. Deliberately recessive: it is
              visible if looked for, and it lets the frame and the marks
              carry the composition rather than competing with them. */}
          <g stroke="var(--rule-standard)" strokeWidth={1} strokeOpacity={0.4} fill="none">
            {COLUMN_RULES.map((x, index) => (
              <line
                key={`col-${x}`}
                x1={x}
                y1={FRAME.y}
                x2={x}
                y2={FRAME.y + FRAME.height}
                className={enter("draw")}
                style={entranceStyle(entrance, "columns", index * 30, FRAME.height)}
              />
            ))}
            {DEPTH_RULES.map((y, index) => (
              <line
                key={`depth-${y}`}
                x1={FRAME.x}
                y1={y}
                x2={FRAME.x + FRAME.width}
                y2={y}
                className={enter("draw")}
                style={entranceStyle(entrance, "depths", index * 34, FRAME.width)}
              />
            ))}
          </g>

          {/* Phase 8.1 -- the instrument frame. A bounded, calibrated
              coordinate space: a drawn boundary, corner registration marks,
              and graduation ticks on the two edges that carry meaning (time
              across the top, evidence depth down the left). Present from the
              first frame, identical in every copy of the field, and never
              data -- it is the space a record is kept in.

              Stroke widths run heavier than they look: the field renders at
              roughly 0.55x, so a 1 unit stroke lands sub pixel and washes
              out. These are tuned to resolve as a crisp hairline on screen. */}
          <g fill="none">
            <rect
              x={FRAME.x}
              y={FRAME.y}
              width={FRAME.width}
              height={FRAME.height}
              stroke="var(--rule-emphasized)"
              strokeWidth={1.75}
              className={enter("draw")}
              style={entranceStyle(entrance, "corners", 0, 2 * (FRAME.width + FRAME.height))}
            />

            <g stroke="var(--text-muted)" strokeWidth={2.5}>
              {FRAME_CORNERS.map(([cx, cy, sx, sy], index) => (
                <path
                  key={`bracket-${index}`}
                  d={`M ${cx + sx * FRAME_BRACKET_ARM} ${cy} L ${cx} ${cy} L ${cx} ${cy + sy * FRAME_BRACKET_ARM}`}
                  className={enter("draw")}
                  style={entranceStyle(entrance, "corners", 90, FRAME_BRACKET_ARM * 2 + 2)}
                />
              ))}
            </g>
            <g className={enter("fade")} style={entranceStyle(entrance, "corners", 150)}>
              {FRAME_CORNERS.map(([cx, cy], index) => (
                <rect key={`square-${index}`} x={cx - 4} y={cy - 4} width={8} height={8} fill="var(--text-secondary)" stroke="none" />
              ))}
            </g>

            <g
              className={enter("fade")}
              style={entranceStyle(entrance, "calibration", 0)}
              stroke="var(--rule-emphasized)"
              strokeWidth={1.6}
              strokeOpacity={0.7}
            >
              {TIME_GRADUATIONS.map((x) => (
                <line key={`time-grad-${x}`} x1={x} y1={FRAME.y} x2={x} y2={FRAME.y + 9} />
              ))}
              {DEPTH_GRADUATIONS.map((y) => (
                <line key={`depth-grad-${y}`} x1={FRAME.x} y1={y} x2={FRAME.x + 9} y2={y} />
              ))}
            </g>

            {/* A neutral ghost of the human authority boundary. It is
                structurally always there -- the system's reach ends at this
                line whatever chapter the reader is on -- and chapter 06
                draws the real gold limit directly over it. */}
            <line
              x1={BOUNDARY_X}
              y1={FRAME.y + 16}
              x2={BOUNDARY_X}
              y2={FRAME.y + FRAME.height - 16}
              stroke="var(--rule-standard)"
              strokeWidth={1.5}
              strokeOpacity={0.9}
              strokeDasharray="2 10"
              className={enter("fade")}
              style={entranceStyle(entrance, "calibration", 120)}
            />
          </g>

          {compact ? null : (
            <g
              className={cn("fill-text-muted font-mono", enter("fade"))}
              style={entranceStyle(entrance, "calibration", 200)}
              fontSize={12}
              letterSpacing={2}
            >
              <text x={FRAME.x + 8} y={FRAME.y + FRAME.height - 11} style={{ opacity: 0.6 }}>
                INVESTIGATION TIME
              </text>
              <text
                x={FRAME.x - 4}
                y={FRAME.y + FRAME.height / 2}
                textAnchor="middle"
                transform={`rotate(-90 ${FRAME.x - 4} ${FRAME.y + FRAME.height / 2})`}
                style={{ opacity: 0.6 }}
              >
                EVIDENCE DEPTH
              </text>
            </g>
          )}
        </g>

        {/* The near plane: everything the investigation actually put into
            the field. */}
        <g style={NEAR_PLANE}>
          {/* L1 -- the disturbance, and a signal with real gaps in it. The
              gaps and their label are only true before observations arrive,
              so they fade out rather than persisting as a stale claim. */}
          <g style={{ opacity: "var(--fl-1)" }}>
            <g style={{ opacity: "var(--fl-1x)" }}>
              {/* A faint continuous seat behind the segments, so the gaps
                  read as missing intervals of a signal rather than as a
                  dashed line. */}
              <line
                x1={SIGNAL_SEGMENTS[0].x}
                y1={FIELD_HEIGHT - 62}
                x2={612}
                y2={FIELD_HEIGHT - 62}
                stroke="var(--rule-standard)"
                strokeWidth={1.4}
                strokeOpacity={0.7}
              />
              <g stroke="var(--semantic-unavailable)" strokeWidth={3} strokeOpacity={0.7}>
                {SIGNAL_SEGMENTS.map((segment, index) => (
                  <line
                    key={`sig-${segment.x}`}
                    x1={segment.x}
                    y1={FIELD_HEIGHT - 62}
                    x2={segment.x + segment.width}
                    y2={FIELD_HEIGHT - 62}
                    className={enter("draw")}
                    style={entranceStyle(entrance, "signal", index * 40, segment.width + 2)}
                  />
                ))}
              </g>
            </g>

            {/* The disturbance as a surveyed point. A drop line ties it to
                the incomplete signal it was detected in; a crosshair locks
                the instrument onto it; and ONE bounded ring is drawn as its
                single recorded consequence. No pulse, no bloom, no repeat. */}
            <line
              x1={DISTURBANCE.x}
              y1={DISTURBANCE.y + 12}
              x2={DISTURBANCE.x}
              y2={FIELD_HEIGHT - 66}
              stroke="var(--semantic-failed)"
              strokeWidth={1.4}
              strokeOpacity={0.45}
              strokeDasharray="2 5"
              className={enter("fade")}
              style={entranceStyle(entrance, "disturbance", 140)}
            />
            <circle
              cx={DISTURBANCE.x}
              cy={DISTURBANCE.y}
              r={40}
              fill="none"
              stroke="var(--semantic-failed)"
              strokeWidth={1.4}
              strokeOpacity={0.6}
              className={enter("draw")}
              style={entranceStyle(entrance, "rings", 0, Math.round(2 * Math.PI * 40) + 2)}
            />
            {[15, 26].map((radius) => (
              <circle
                key={`wave-${radius}`}
                cx={DISTURBANCE.x}
                cy={DISTURBANCE.y}
                r={radius}
                fill="none"
                stroke="var(--semantic-failed)"
                strokeWidth={1.4}
                strokeOpacity={radius === 15 ? 0.5 : 0.3}
                className={enter("mark")}
                style={entranceStyle(entrance, "disturbance", 60)}
              />
            ))}
            <g stroke="var(--semantic-failed)" strokeWidth={2}>
              {(
                [
                  [DISTURBANCE.x - 20, DISTURBANCE.y, DISTURBANCE.x - 10, DISTURBANCE.y],
                  [DISTURBANCE.x + 10, DISTURBANCE.y, DISTURBANCE.x + 20, DISTURBANCE.y],
                  [DISTURBANCE.x, DISTURBANCE.y - 20, DISTURBANCE.x, DISTURBANCE.y - 10],
                  [DISTURBANCE.x, DISTURBANCE.y + 10, DISTURBANCE.x, DISTURBANCE.y + 20],
                ] as const
              ).map(([x1, y1, x2, y2], index) => (
                <line
                  key={`crosshair-${index}`}
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  className={enter("draw")}
                  style={entranceStyle(entrance, "disturbance", 40, 12)}
                />
              ))}
            </g>
            <circle
              cx={DISTURBANCE.x}
              cy={DISTURBANCE.y}
              r={6}
              fill="var(--semantic-failed)"
              className={enter("mark")}
              style={entranceStyle(entrance, "disturbance")}
            />
            {compact ? null : (
              // Two elements, because two different things own opacity here:
              // the group owns the one shot entrance, and "signal
              // incomplete" owns the narrative variable that fades it out
              // once observations start arriving. "t0" is the permanent name
              // of the investigation's time origin and does not fade.
              <g className={enter("fade")} style={entranceStyle(entrance, "annotation")}>
                <text
                  x={DISTURBANCE.x + 28}
                  y={DISTURBANCE.y - 26}
                  className="fill-semantic-failed font-mono"
                  fontSize={13}
                  letterSpacing={1}
                  style={{ opacity: 0.9 }}
                >
                  t0
                </text>
                <text
                  x={DISTURBANCE.x + 38}
                  y={FIELD_HEIGHT - 42}
                  className="fill-text-muted font-mono"
                  fontSize={13}
                  letterSpacing={0.6}
                  style={{ opacity: "var(--fl-1x)" }}
                >
                  signal incomplete
                </text>
              </g>
            )}
          </g>

          {/* Phase 8.1 -- the claim slot. At the hero stage ARGUS does not
              yet know the claim, so the upper field holds a measured empty
              destination rather than blank space: the same footprint the
              real claim will occupy, labelled with the epistemic condition,
              faded out as chapter 04 resolves the actual claim into exactly
              this spot. It never asserts a claim ARGUS has not made. */}
          <g style={{ opacity: "var(--fl-4x)" }}>
            <g className={enter("fade")} style={entranceStyle(entrance, "calibration", 160)}>
              <rect
                x={CLAIM_SLOT.x}
                y={CLAIM_SLOT.y}
                width={CLAIM_SLOT.width}
                height={CLAIM_SLOT.height}
                fill="none"
                stroke="var(--text-muted)"
                strokeWidth={1.4}
                strokeOpacity={0.8}
                strokeDasharray="5 5"
                rx={4}
              />
              {compact ? null : (
                <>
                  <text
                    x={CLAIM_SLOT.x + 16}
                    y={CLAIM_SLOT.y + 25}
                    className="fill-text-secondary font-mono"
                    fontSize={12}
                    letterSpacing={1.8}
                  >
                    CLAIM
                  </text>
                  <text
                    x={CLAIM_SLOT.x + 16}
                    y={CLAIM_SLOT.y + 45}
                    className="fill-text-muted font-mono"
                    fontSize={12}
                  >
                    awaiting evidence
                  </text>
                </>
              )}
            </g>
          </g>

          {/* L2 -- observations enter the field, in the order they were
              gathered rather than all at once. */}
          <g style={{ opacity: "var(--fl-2)" }}>
            {OBSERVATIONS.map((mark, index) => (
              <g
                key={mark.id}
                style={{
                  opacity: `var(--fl-2s-${index % 4})`,
                }}
              >
                <ObservationGlyph mark={mark} />
              </g>
            ))}
          </g>

          {/* L3 -- the field acquires an order. The axis draws first, then
              each observation drops a stem onto it. */}
          <g style={{ opacity: "var(--fl-3)" }}>
            <line
              x1={72}
              y1={AXIS_Y}
              x2={BOUNDARY_X - 24}
              y2={AXIS_Y}
              stroke="var(--rule-emphasized)"
              strokeWidth={1}
              strokeDasharray={BOUNDARY_X - 96}
              style={{ strokeDashoffset: "var(--fl-3axis)" }}
            />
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
            <g stroke="var(--semantic-observation)" strokeWidth={1} strokeOpacity={0.22} style={{ opacity: "var(--fl-3stems)" }}>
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

          {/* L4 -- a claim forms above the evidence: the supporting lines
              reach up to it before the claim itself resolves. */}
          <g style={{ opacity: "var(--fl-4)" }}>
            <g stroke="var(--text-secondary)" strokeWidth={1} strokeOpacity={0.28} style={{ opacity: "var(--fl-4lines)" }}>
              {SUPPORTING_OBSERVATIONS.map((mark) => (
                <line key={`support-${mark.id}`} x1={mark.x} y1={mark.y} x2={CLAIM_ANCHOR.x} y2={CLAIM_ANCHOR.y} />
              ))}
            </g>
            <g style={{ opacity: "var(--fl-4node)" }}>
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
                    fontSize={12}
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
          </g>

          {/* L5 -- the citation path, then the verdict on it. Four separately
              timed events, because they are four separate findings:
              the claim cites something, the citation is structurally valid,
              the semantic check is asked, and the semantic check fails. */}
          <g style={{ opacity: "var(--fl-5)" }}>
            <line
              x1={CITED_OBSERVATION.x}
              y1={CITED_OBSERVATION.y}
              x2={CLAIM_ANCHOR.x}
              y2={CLAIM_ANCHOR.y}
              stroke="var(--semantic-observation)"
              strokeWidth={2}
              strokeDasharray={span(CITED_OBSERVATION.x, CITED_OBSERVATION.y, CLAIM_ANCHOR.x, CLAIM_ANCHOR.y)}
              style={{ strokeDashoffset: "var(--fl-5cite)" }}
            />
            <circle
              cx={CITED_OBSERVATION.x}
              cy={CITED_OBSERVATION.y}
              r={8}
              fill="none"
              stroke="var(--semantic-observation)"
              strokeWidth={1.5}
              style={{ opacity: "var(--fl-5citemark)" }}
            />
            {/* V2 closes: the structural ring completes. */}
            <path
              d={`M ${CLAIM_NODE.x + CLAIM_NODE.width + 30} ${CLAIM_NODE.y - 4} a 17 17 0 1 1 -0.01 0`}
              fill="none"
              stroke="var(--semantic-supported)"
              strokeWidth={2}
              strokeDasharray={RING_LENGTH}
              style={{ strokeDashoffset: "var(--fl-5v2)" }}
            />
            {/* V3 breaks: the semantic ring is drawn from the same origin and
                stops short. The gap is the verdict, and it is the reason
                this ring is never allowed to close. */}
            <path
              d={`M ${CLAIM_NODE.x + CLAIM_NODE.width + 30} ${CLAIM_NODE.y + 52} a 17 17 0 1 1 -0.01 0`}
              fill="none"
              stroke="var(--semantic-failed)"
              strokeWidth={2}
              strokeDasharray={RING_LENGTH}
              style={{ strokeDashoffset: "var(--fl-5v3)" }}
            />
            {compact ? null : (
              <>
                <text
                  x={CLAIM_NODE.x + CLAIM_NODE.width + 60}
                  y={CLAIM_NODE.y + 6}
                  className="fill-text-muted font-mono"
                  fontSize={12}
                  letterSpacing={0.8}
                  style={{ opacity: "var(--fl-5v2label)" }}
                >
                  V2 structural
                </text>
                <text
                  x={CLAIM_NODE.x + CLAIM_NODE.width + 60}
                  y={CLAIM_NODE.y + 62}
                  className="fill-text-muted font-mono"
                  fontSize={12}
                  letterSpacing={0.8}
                  style={{ opacity: "var(--fl-5v3label)" }}
                >
                  V3 semantic
                </text>
              </>
            )}
            {/* The cited path is struck: cited, and still unsupported. It
                lands last, after both verdicts have been stated. */}
            <g stroke="var(--semantic-failed)" strokeWidth={2} style={{ opacity: "var(--fl-5strike)" }}>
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

          {/* L6 -- the Human Authority Boundary. It draws outward from the
              middle of the field, so it reads as a limit closing across the
              investigation rather than as one more mark inside it. Nothing
              the system produced ever crosses it. */}
          <g style={{ opacity: "var(--fl-6)" }}>
            <line
              x1={BOUNDARY_X}
              y1={40}
              x2={BOUNDARY_X}
              y2={266}
              stroke="var(--semantic-human)"
              strokeWidth={2}
              strokeDasharray={228}
              style={{ strokeDashoffset: "var(--fl-6upper)" }}
            />
            <line
              x1={BOUNDARY_X}
              y1={426}
              x2={BOUNDARY_X}
              y2={FIELD_HEIGHT - 40}
              stroke="var(--semantic-human)"
              strokeWidth={2}
              strokeDasharray={FIELD_HEIGHT - 464}
              style={{ strokeDashoffset: "var(--fl-6lower)" }}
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
            <g style={{ opacity: "var(--fl-6outcomes)" }}>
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
            </g>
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

          {/* L7 -- recovery, verified separately, past the boundary. The
              measurement brackets are set up first and the readings arrive
              afterwards, which is the order the corpus actually records:
              the check is defined, then it is taken. */}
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
            <g style={{ opacity: "var(--fl-7brackets)" }}>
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
            {/* A pre/post pair inside measurement brackets -- recovery is a
                reading taken afterwards, never a success animation. */}
            <rect
              x={RECOVERY_MARK.x - 22}
              y={RECOVERY_MARK.y - 6}
              width={14}
              height={34}
              fill="var(--semantic-failed)"
              fillOpacity={0.5}
              style={{ opacity: "var(--fl-7pre)" }}
            />
            <rect
              x={RECOVERY_MARK.x + 10}
              y={RECOVERY_MARK.y + 16}
              width={14}
              height={12}
              fill="var(--semantic-supported)"
              style={{ opacity: "var(--fl-7post)" }}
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
              strokeDasharray={2 * (FIELD_WIDTH - 112) + 2 * (FIELD_HEIGHT - 112)}
              style={{ strokeDashoffset: "var(--fl-8frame)" }}
            />
            <g style={{ opacity: "var(--fl-8corners)" }}>
              {[
                [56, 56],
                [FIELD_WIDTH - 56, 56],
                [56, FIELD_HEIGHT - 56],
                [FIELD_WIDTH - 56, FIELD_HEIGHT - 56],
              ].map(([x, y]) => (
                <rect key={`corner-${x}-${y}`} x={x - 4} y={y - 4} width={8} height={8} fill="var(--text-secondary)" />
              ))}
            </g>
            {compact ? null : (
              <text
                x={FIELD_WIDTH / 2}
                y={FIELD_HEIGHT - 34}
                textAnchor="middle"
                className="fill-text-muted font-mono"
                fontSize={12}
                letterSpacing={1.8}
                style={{ opacity: "var(--fl-8corners)" }}
              >
                ONE INSPECTABLE RECORD
              </text>
            )}
          </g>
        </g>
      </svg>
    </FieldLayers>
  );
}

/**
 * Owns the layer variables.
 *
 * Every `useTransform` call here is unconditional; when there is no scroll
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
  ambient,
}: {
  children: ReactNode;
  className?: string;
  progress?: MotionValue<number>;
  chapterIndex?: number;
  complete: boolean;
  ambient: boolean;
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

  // Phase 8.1 -- the empty claim slot. Held open across chapters 01 to 03,
  // then dissolved as chapter 04 resolves the real claim into the same
  // footprint. The two windows are tight against each other on purpose, so
  // the slot reads as becoming the claim rather than as a second box.
  const l4x = useTransform(source, [2.7, 3.35], [1, 0], { clamp: true });

  // Phase 8 -- intra layer order. Each of these resolves one step of a
  // chapter's own argument against the same single scroll scalar, so the
  // field can never disagree with the rail or the copy about where the
  // reader is; it only has a more detailed opinion about it.
  const l2s0 = useTransform(source, stepWindow(2, 0, 0.34), [0, 1], { clamp: true });
  const l2s1 = useTransform(source, stepWindow(2, 0.1, 0.44), [0, 1], { clamp: true });
  const l2s2 = useTransform(source, stepWindow(2, 0.2, 0.54), [0, 1], { clamp: true });
  const l2s3 = useTransform(source, stepWindow(2, 0.3, 0.64), [0, 1], { clamp: true });

  const l3axis = useTransform(source, stepWindow(3, 0, 0.4), [BOUNDARY_X - 96, 0], { clamp: true });
  const l3stems = useTransform(source, stepWindow(3, 0.3, 0.75), [0, 1], { clamp: true });

  const l4lines = useTransform(source, stepWindow(4, 0, 0.42), [0, 1], { clamp: true });
  const l4node = useTransform(source, stepWindow(4, 0.34, 0.72), [0, 1], { clamp: true });

  const citeLength = span(CITED_OBSERVATION.x, CITED_OBSERVATION.y, CLAIM_ANCHOR.x, CLAIM_ANCHOR.y);
  const l5cite = useTransform(source, stepWindow(5, 0, 0.3), [citeLength, 0], { clamp: true });
  const l5citemark = useTransform(source, stepWindow(5, 0.16, 0.36), [0, 1], { clamp: true });
  const l5v2 = useTransform(source, stepWindow(5, 0.3, 0.52), [RING_LENGTH, 0], { clamp: true });
  const l5v2label = useTransform(source, stepWindow(5, 0.34, 0.5), [0, 1], { clamp: true });
  // The semantic ring is given the same span and deliberately never reaches
  // zero: it stops at 28% of its circumference still undrawn. A ring that
  // cannot close is the whole verdict, so the end value is a constant of the
  // composition, not a timing artefact.
  const l5v3 = useTransform(source, stepWindow(5, 0.62, 0.86), [RING_LENGTH, RING_LENGTH * 0.28], {
    clamp: true,
  });
  const l5v3label = useTransform(source, stepWindow(5, 0.64, 0.8), [0, 1], { clamp: true });
  const l5strike = useTransform(source, stepWindow(5, 0.84, 1.02), [0, 1], { clamp: true });

  const l6upper = useTransform(source, stepWindow(6, 0, 0.42), [228, 0], { clamp: true });
  const l6lower = useTransform(source, stepWindow(6, 0, 0.42), [FIELD_HEIGHT - 464, 0], { clamp: true });
  const l6outcomes = useTransform(source, stepWindow(6, 0.46, 0.8), [0, 1], { clamp: true });

  const l7brackets = useTransform(source, stepWindow(7, 0, 0.36), [0, 1], { clamp: true });
  const l7pre = useTransform(source, stepWindow(7, 0.3, 0.56), [0, 1], { clamp: true });
  // The post restoration reading is the last thing in the chapter to arrive,
  // and it arrives well after the action that preceded it. That distance is
  // the point of chapter 07 and is not a timing preference.
  const l7post = useTransform(source, stepWindow(7, 0.72, 1), [0, 1], { clamp: true });

  const frameLength = 2 * (FIELD_WIDTH - 112) + 2 * (FIELD_HEIGHT - 112);
  const l8frame = useTransform(source, stepWindow(8, 0, 0.55), [frameLength, 0], { clamp: true });
  const l8corners = useTransform(source, stepWindow(8, 0.5, 0.8), [0, 1], { clamp: true });

  const pointer = usePointerDepth(ambient);

  if (progress) {
    return (
      <motion.div
        className={className}
        // A stable hook for the scroll driven copy of the field. Its custom
        // properties are the field's whole state, so this is what a spec
        // reads to prove the composition reconstructs from scroll position
        // rather than from the path taken to reach it.
        data-argus-field="scroll"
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
            "--fl-4x": l4x,
            "--fl-2s-0": l2s0,
            "--fl-2s-1": l2s1,
            "--fl-2s-2": l2s2,
            "--fl-2s-3": l2s3,
            "--fl-3axis": l3axis,
            "--fl-3stems": l3stems,
            "--fl-4lines": l4lines,
            "--fl-4node": l4node,
            "--fl-5cite": l5cite,
            "--fl-5citemark": l5citemark,
            "--fl-5v2": l5v2,
            "--fl-5v2label": l5v2label,
            "--fl-5v3": l5v3,
            "--fl-5v3label": l5v3label,
            "--fl-5strike": l5strike,
            "--fl-6upper": l6upper,
            "--fl-6lower": l6lower,
            "--fl-6outcomes": l6outcomes,
            "--fl-7brackets": l7brackets,
            "--fl-7pre": l7pre,
            "--fl-7post": l7post,
            "--fl-8frame": l8frame,
            "--fl-8corners": l8corners,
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
  // The empty claim slot is held open only before the real claim exists.
  // `complete` draws the actual claim, so the slot must be gone there.
  style["--fl-4x"] = !complete && chapterIndex !== undefined && chapterIndex <= 2 ? "1" : "0";
  // Every intra layer step resolves to its finished value on the static
  // path. A field that is not being scrolled through is a map, not a
  // sequence: nothing is withheld, and the semantic ring is still the one
  // thing that is drawn open.
  for (const key of ["2s-0", "2s-1", "2s-2", "2s-3", "3stems", "4lines", "4node", "5citemark", "5v2label", "5v3label", "5strike", "6outcomes", "7brackets", "7pre", "7post", "8corners"]) {
    style[`--fl-${key}`] = "1";
  }
  style["--fl-3axis"] = "0";
  style["--fl-5cite"] = "0";
  style["--fl-5v2"] = "0";
  style["--fl-5v3"] = `${RING_LENGTH * 0.28}`;
  style["--fl-6upper"] = "0";
  style["--fl-6lower"] = "0";
  style["--fl-8frame"] = "0";

  if (pointer) {
    return (
      <motion.div
        className={className}
        data-argus-field="static"
        style={{ ...(style as CSSProperties), ...pointer }}
      >
        {children}
      </motion.div>
    );
  }

  return (
    <div className={className} data-argus-field="static" style={style as CSSProperties}>
      {children}
    </div>
  );
}

/**
 * A very small pointer response on the two depth planes, for fine pointers
 * only.
 *
 * Amplitude is 4px on the near plane and 1.5px, in the opposite direction,
 * on the far plane: enough for the field to read as two surfaces at slightly
 * different distances, far too little to be mistaken for something moving.
 * It encodes nothing. It is switched off entirely for reduced motion and for
 * touch, and it is never the only way to perceive anything.
 *
 * There is no animation loop here. A spring runs only while it is settling
 * and then stops on its own, and the springs write CSS custom properties
 * directly, so a pointer moving across the hero never re-renders React.
 */
function usePointerDepth(enabled: boolean) {
  const shouldReduceMotion = useReducedMotionSafe();
  const active = enabled && !shouldReduceMotion;

  const rawX = useMotionValue(0);
  const rawY = useMotionValue(0);
  const springConfig = { stiffness: 90, damping: 26, mass: 0.6 };
  const nearX = useSpring(rawX, springConfig);
  const nearY = useSpring(rawY, springConfig);
  const farX = useTransform(nearX, (value) => value * -0.38);
  const farY = useTransform(nearY, (value) => value * -0.38);

  const nearXPx = useTransform(nearX, (value) => `${value.toFixed(2)}px`);
  const nearYPx = useTransform(nearY, (value) => `${value.toFixed(2)}px`);
  const farXPx = useTransform(farX, (value) => `${value.toFixed(2)}px`);
  const farYPx = useTransform(farY, (value) => `${value.toFixed(2)}px`);

  useEffect(() => {
    if (!active) {
      rawX.set(0);
      rawY.set(0);
      return;
    }
    if (!window.matchMedia("(pointer: fine)").matches) return;

    const onPointerMove = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      const halfWidth = window.innerWidth / 2;
      const halfHeight = window.innerHeight / 2;
      rawX.set(((event.clientX - halfWidth) / halfWidth) * 4);
      rawY.set(((event.clientY - halfHeight) / halfHeight) * 4);
    };

    window.addEventListener("pointermove", onPointerMove, { passive: true });
    return () => window.removeEventListener("pointermove", onPointerMove);
  }, [active, rawX, rawY]);

  if (!active) return null;

  return {
    "--field-near-x": nearXPx,
    "--field-near-y": nearYPx,
    "--field-far-x": farXPx,
    "--field-far-y": farYPx,
  } as unknown as CSSProperties;
}
