/**
 * Phase 4: deterministic geometry for the persistent Investigation Field.
 *
 * Every coordinate below is computed once, at module scope, from a seeded
 * PRNG -- never from `Math.random()`, `Date.now()`, or viewport
 * measurements. The server render and the client's first paint therefore
 * produce byte-identical SVG, which is what keeps a decorative visual layer
 * from becoming a hydration mismatch.
 *
 * The field is a coordinate space, not a picture:
 *
 *   x  investigation time      (left: alert -> right: closed record)
 *   y  evidence depth          (top: claims -> bottom: raw observations)
 *
 * That mapping is the same Causal Cartography idea the Investigation
 * Theater renders operationally; here it is illustrative and reads from
 * accepted artifacts only for its labels, never for fabricated activity.
 */

export const FIELD_WIDTH = 960;
export const FIELD_HEIGHT = 640;

/** Chronology axis: where the time ruler sits. */
export const AXIS_Y = 566;
/** Where the claim plane sits. */
export const CLAIM_Y = 108;
/** The Human Authority Boundary's x position -- everything the system may
 * do on its own lives to the left of it. */
export const BOUNDARY_X = 742;

/** mulberry32: a small, fast, fully deterministic PRNG. Seeded once so the
 * field's "scatter" is stable across renders, processes and machines. */
function mulberry32(seed: number): () => number {
  let a = seed;
  return function next() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export type ObservationKind = "metric" | "log" | "deploy" | "context";

export interface ObservationMark {
  id: string;
  kind: ObservationKind;
  x: number;
  y: number;
  /** Position on the chronology axis this observation is anchored to. */
  tickX: number;
  /** Draw order / reveal order within chapter 02. */
  order: number;
  /** Whether the claim in chapter 04 draws a support line from this mark. */
  supportsClaim: boolean;
}

/**
 * Twenty-two observation marks spread across the investigation's evidence
 * span. The count and the kind mix mirror the shape of a real accepted run
 * (REAL-INC-003 contributes nine `search_logs` results, four
 * `query_metrics` results, one `list_recent_deploys` result and three
 * `context_retrieved` documents) without claiming to be a one-to-one
 * rendering of it -- this is the narrative field, and the chapter copy
 * beside it carries the exact numbers.
 */
function buildObservations(): ObservationMark[] {
  const random = mulberry32(0xa2645);
  const kinds: ObservationKind[] = [
    "context", "context", "context",
    "log", "log", "log", "log", "log", "log", "log", "log", "log",
    "metric", "metric", "metric", "metric",
    "deploy",
    "log", "log", "metric", "log", "context",
  ];

  const spanStart = 118;
  const spanEnd = 612;

  return kinds.map((kind, index) => {
    const t = index / (kinds.length - 1);
    const jitterX = (random() - 0.5) * 34;
    const x = Math.round(spanStart + t * (spanEnd - spanStart) + jitterX);

    // Context sits nearer the claim plane (it is interpretation), raw tool
    // observations sit deeper in the field.
    const band = kind === "context" ? [286, 372] : kind === "metric" ? [396, 470] : [446, 528];
    const y = Math.round(band[0] + random() * (band[1] - band[0]));

    return {
      id: `obs-${index}`,
      kind,
      x,
      y,
      tickX: x,
      order: index,
      // A deliberate minority: most observations never end up cited by the
      // claim. That asymmetry is the point of chapters 04 and 05.
      supportsClaim: index % 4 === 1,
    };
  });
}

export const OBSERVATIONS: ObservationMark[] = buildObservations();

export const SUPPORTING_OBSERVATIONS = OBSERVATIONS.filter((mark) => mark.supportsClaim);

/** The one observation the chapter-05 claim actually cites. Chosen as the
 * last supporting mark so the citation line is the longest, most legible
 * path in the field. */
export const CITED_OBSERVATION = SUPPORTING_OBSERVATIONS[SUPPORTING_OBSERVATIONS.length - 1];

export const CLAIM_NODE = {
  x: 486,
  y: CLAIM_Y,
  width: 232,
  height: 60,
} as const;

export const CLAIM_ANCHOR = {
  x: CLAIM_NODE.x + CLAIM_NODE.width / 2,
  y: CLAIM_NODE.y + CLAIM_NODE.height,
} as const;

/** Vertical structural rules: eight columns, one per chapter, so the field
 * is visibly measured rather than merely dark. */
export const COLUMN_RULES: number[] = Array.from({ length: 7 }, (_, index) =>
  Math.round(((index + 1) * FIELD_WIDTH) / 8),
);

/** Horizontal depth rules: the evidence-depth bands. */
export const DEPTH_RULES: number[] = [176, 268, 360, 452, 544];

/**
 * Phase 8.1: the instrument frame.
 *
 * The field used to be an unbounded scatter of hairlines in the dark. It is
 * now a bounded, calibrated instrument: a drawn frame, corner registration
 * marks, and graduation ticks along the two axes that carry meaning (time
 * across the top, evidence depth down the left). None of this is data -- it
 * is the coordinate space the investigation is recorded into, present from
 * the first frame and identical in every copy of the field.
 */
export const FRAME_INSET = 22;
export const FRAME = {
  x: FRAME_INSET,
  y: FRAME_INSET,
  width: FIELD_WIDTH - FRAME_INSET * 2,
  height: FIELD_HEIGHT - FRAME_INSET * 2,
} as const;

/** Corner registration brackets, as the arm length and the four origins. */
export const FRAME_BRACKET_ARM = 30;
export const FRAME_CORNERS: ReadonlyArray<readonly [number, number, 1 | -1, 1 | -1]> = [
  [FRAME.x, FRAME.y, 1, 1],
  [FRAME.x + FRAME.width, FRAME.y, -1, 1],
  [FRAME.x, FRAME.y + FRAME.height, 1, -1],
  [FRAME.x + FRAME.width, FRAME.y + FRAME.height, -1, -1],
] as const;

/** Graduation ticks on the two meaningful edges. Evenly spaced, unlabelled
 * except in the accessible description -- a calibration, not a data axis. */
export const TIME_GRADUATIONS: number[] = Array.from({ length: 12 }, (_, index) =>
  Math.round(FRAME.x + ((index + 1) * FRAME.width) / 13),
);
export const DEPTH_GRADUATIONS: number[] = Array.from({ length: 8 }, (_, index) =>
  Math.round(FRAME.y + ((index + 1) * FRAME.height) / 9),
);

/** Where the not yet known claim will sit. Rendered at the hero stage as a
 * measured empty slot, so the upper field reads as a destination held open
 * rather than as blank space, and faded out once the real claim resolves.
 * It is the same footprint as `CLAIM_NODE`, so the real claim lands exactly
 * where the slot promised it would. */
export const CLAIM_SLOT = {
  x: 486,
  y: 108,
  width: 232,
  height: 60,
} as const;

/** Chronology ticks. Evenly spaced, labelled only in the accessible
 * description -- the field never encodes information in position alone. */
export const AXIS_TICKS: number[] = Array.from({ length: 13 }, (_, index) =>
  Math.round(96 + (index * (BOUNDARY_X - 130)) / 12),
);

/** The incomplete-signal band of chapter 01: dashed segments with real gaps,
 * drawn at the deepest evidence band. The gaps are the message. */
export const SIGNAL_SEGMENTS: Array<{ x: number; width: number }> = (() => {
  const random = mulberry32(0x51f0a);
  const segments: Array<{ x: number; width: number }> = [];
  let cursor = 96;
  while (cursor < 620) {
    const width = Math.round(14 + random() * 46);
    segments.push({ x: cursor, width });
    cursor += width + Math.round(18 + random() * 54);
  }
  return segments;
})();

/** Where the disturbance enters. */
export const DISTURBANCE = { x: 96, y: 500 } as const;

/** The two real terminal states of the authority boundary, as marks beyond
 * the gate. Labels come from the artifacts at render time. */
export const AUTHORITY_OUTCOMES = [
  { id: "approved", y: 300 },
  { id: "escalated", y: 392 },
] as const;

export const RECOVERY_MARK = { x: 856, y: AXIS_Y - 92 } as const;
