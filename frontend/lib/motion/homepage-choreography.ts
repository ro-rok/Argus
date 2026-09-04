/**
 * Phase 8: the homepage's entrance choreography, as data.
 *
 * Every delay and duration the hero and the chapters use is declared here in
 * milliseconds, in one place, so the sequence can be reasoned about and
 * tested as a timeline rather than reverse engineered from class names
 * scattered across six components. The components read these numbers and
 * hand them to CSS through `--argus-delay` / `--argus-dur`; the browser owns
 * the actual timeline (see the Phase 8 block in app/globals.css for why the
 * entrance is CSS rather than JavaScript).
 *
 * Two hard rules govern the numbers below, and `tests/homepage-choreography`
 * asserts both:
 *
 *  1. READABILITY BUDGET. Every element carrying words the reader needs must
 *     have finished arriving within `HERO_READABLE_BY_MS`. A cinematic intro
 *     that makes someone wait to read the product's own thesis is a worse
 *     product, not a more premium one. There is no preloader, and nothing is
 *     gated behind a completed animation.
 *
 *  2. MONOTONIC HIERARCHY. The order of the delays is the order of the
 *     hierarchy: structure, then category, then claim, then argument, then
 *     action, then evidence. Motion here is the composition explaining its
 *     own reading order once, not decoration.
 */

/** Everything a reader needs in order to read and act has arrived by here. */
export const HERO_READABLE_BY_MS = 1500;

/** The last, lowest priority element in the whole opening has settled by
 * here. Beyond this point the hero is completely still apart from the
 * ambient field drift. */
export const HERO_SETTLED_BY_MS = 2000;

export interface Beat {
  /** When this element starts moving, in ms after first paint. */
  delay: number;
  /** How long it takes, in ms. */
  duration: number;
}

const editorial = 620;
const structural = 520;
const control = 420;

/**
 * The hero timeline.
 *
 * Two tracks, running at once.
 *
 * STRUCTURE, from 0ms. The two hairlines that measure the composition: the
 * one above the eyebrow and the one above the accepted replay strip. They
 * are the page saying "here is the frame" before it puts anything in it,
 * which is the same grammar the investigation field itself uses.
 *
 * CONTENT, in reading order. Eyebrow, then the headline as four masked word
 * groups, then the thesis behind its own drawn rule, then the two calls to
 * action.
 *
 * The strip's frame is deliberately on the STRUCTURE track rather than at
 * the end of the content track. It used to be last, and the recorded
 * production frames showed the consequence: the accepted replay resolves
 * asynchronously, so its records regularly arrived BEFORE the rule and label
 * that frame them, and the strip composed itself bottom upward. Structure
 * that is always in place first cannot be overtaken by data.
 *
 * The records inside the strip are not on this timeline at all, and must not
 * be. They appear when the accepted REAL-INC-003 replay resolves, with a
 * short stagger measured from their own arrival. Putting a finding on a
 * presentation clock would mean withholding it, and nothing on this page is
 * allowed to do that.
 *
 * The head of the sequence was pulled in after reviewing the recorded
 * entrance: the original numbers left roughly 190ms of an empty dark page
 * before the first word appeared.
 */
export const HERO: Record<string, Beat> = {
  // Structure.
  frameRule: { delay: 0, duration: structural },
  stripRule: { delay: 110, duration: structural },
  stripLabel: { delay: 170, duration: control },
  // Content, in reading order.
  eyebrow: { delay: 60, duration: control },
  headline1: { delay: 150, duration: editorial },
  headline2: { delay: 215, duration: editorial },
  headline3: { delay: 275, duration: editorial },
  headline4: { delay: 335, duration: editorial },
  thesisRule: { delay: 460, duration: structural },
  thesis: { delay: 520, duration: editorial },
  ctaPrimary: { delay: 610, duration: control },
  ctaSecondary: { delay: 665, duration: control },
  /** The field's own internal sequence is expressed as an offset from this
   * beat, so the whole right hand column can be shifted as one unit. */
  fieldOrigin: { delay: 200, duration: structural },
};

/** The field's internal entrance, relative to `HERO.fieldOrigin.delay`. It
 * composes the same way the narrative does: measure first, then the thing
 * being measured.
 *
 * Phase 8.1 sharpened this into the hero's one memorable gesture. The
 * instrument is drawn -- `corners` now carries a full bounding frame and its
 * registration marks, `calibration` carries the graduation ticks, the
 * neutral authority ghost and the empty claim slot -- and then, after the
 * grid has settled, the disturbance registers into it: the core lands, a
 * crosshair locks onto it, and `rings` draws ONE bounded consequence ring,
 * slower and later than before so it reads as a single recorded event rather
 * than a stack of expanding circles.
 */
export const HERO_FIELD: Record<string, Beat> = {
  corners: { delay: 0, duration: 640 },
  columns: { delay: 120, duration: 620 },
  depths: { delay: 200, duration: 620 },
  calibration: { delay: 220, duration: 560 },
  signal: { delay: 480, duration: 520 },
  disturbance: { delay: 640, duration: 480 },
  rings: { delay: 780, duration: 720 },
  annotation: { delay: 1000, duration: 420 },
};

/**
 * A chapter's own sequence, in ms after the chapter enters the viewport.
 *
 * Deliberately about half the hero's span. The hero is the one place on the
 * product that gets to be cinematic; a chapter the reader has chosen to
 * scroll to should feel like it was already there and is simply settling,
 * not like a slide arriving.
 */
export const CHAPTER: Record<string, Beat> = {
  rule: { delay: 0, duration: 460 },
  number: { delay: 40, duration: 380 },
  question: { delay: 110, duration: 420 },
  statement: { delay: 160, duration: 560 },
  statementStagger: { delay: 34, duration: 0 },
  lead: { delay: 330, duration: 520 },
  body: { delay: 420, duration: 520 },
  source: { delay: 500, duration: 420 },
};

/**
 * Beats for a chapter's own content block.
 *
 * These are measured from when that block MOUNTS, not from when the chapter
 * enters view, and the difference matters. Chapters 05 to 07 render from
 * accepted artifacts fetched asynchronously, so their content arrives some
 * unpredictable time after the chapter shell does. A delay measured from
 * the chapter's entrance would drift by exactly that amount; a delay
 * measured from the block's own arrival is stable and says the true thing:
 * this material has just arrived, and here is the order to read it in.
 */
export const AUTHORITY: Record<string, Beat> = {
  /** The boundary draws outward from its own label, so it reads as a limit
   * closing across the composition rather than one more mark inside it. */
  boundary: { delay: 0, duration: 560 },
  boundaryLabel: { delay: 120, duration: 420 },
  /** Both outcomes arrive together and identically. An approval and an
   * escalation are equally legitimate results of a human deciding, and
   * giving either one a better entrance would be an editorial claim the
   * corpus does not support. */
  outcome: { delay: 380, duration: 460 },
  note: { delay: 560, duration: 420 },
};

export const RECOVERY: Record<string, Beat> = {
  identifier: { delay: 0, duration: 400 },
  /** What was decided. */
  action: { delay: 100, duration: 440 },
  /** And, separately, whether the system actually got better. The gap
   * between these two beats is the chapter's entire argument: in the
   * accepted corpus these are two records, written by different actors,
   * several events apart. Closing the gap would make the page assert
   * something the transcripts do not. */
  verificationRule: { delay: 380, duration: 460 },
  verification: { delay: 460, duration: 440 },
  distance: { delay: 700, duration: 400 },
  caption: { delay: 820, duration: 420 },
};

/** The measured distance, in ms, between an action decision arriving and its
 * separately recorded verification arriving. Asserted by
 * `tests/homepage-choreography.test.ts` so a later tidy up cannot quietly
 * collapse chapter 07's argument into a single simultaneous reveal. */
export const RECOVERY_SEPARATION_MS = RECOVERY.verification.delay - RECOVERY.action.delay;

/**
 * The hero to chapter field handoff.
 *
 * The hero renders its own copy of the Investigation Field and the narrative
 * stage renders the persistent one. They live in different containers, so
 * without this both were briefly on screen at once, at different heights,
 * which read as two diagrams taking turns rather than as one instrument
 * evolving through the page.
 *
 * `fieldHandoffProgress` is the single source both halves read: the hero's
 * copy is drawn at `1 - p` and the stage's at `p`, so their opacities always
 * sum to exactly one and the field's total presence never dips or doubles
 * across the boundary.
 *
 * Expressed against raw page scroll in units of one viewport height, rather
 * than against either container's own scroll progress. An element relative
 * measure stops being meaningful once its element has left the viewport,
 * which produced a visible flash of the departing field returning to full
 * opacity after the handoff had finished.
 */
export const FIELD_HANDOFF = { start: 0.42, end: 0.82 } as const;

export function fieldHandoffProgress(scrollY: number, viewportHeight: number): number {
  if (viewportHeight <= 0) return 0;
  const start = viewportHeight * FIELD_HANDOFF.start;
  const end = viewportHeight * FIELD_HANDOFF.end;
  if (scrollY <= start) return 0;
  if (scrollY >= end) return 1;
  return (scrollY - start) / (end - start);
}

/** Chapter statements are revealed word group by word group. This caps how
 * much total stagger a long statement can accumulate, so a seven word
 * heading never takes meaningfully longer to read than a three word one. */
export const CHAPTER_STATEMENT_MAX_STAGGER_MS = 240;

/**
 * Narrow viewports run the same choreography, compressed.
 *
 * This is not the desktop sequence at a smaller size. Everything moves for
 * less time and the whole span closes up, because a phone reader is much
 * closer to the type, sees far less of the composition at once, and is very
 * often already scrolling when a section arrives. A sequence tuned for a
 * 1440px composition simply reads as lag on a 390px one.
 *
 * Both scales are applied by ONE declaration in globals.css rather than by
 * any component, which is why beats are emitted unitless (see `beatStyle`).
 * The pointer depth response and the ambient field drift are separately
 * restricted to fine pointers, so neither reaches a phone or a tablet at
 * all.
 */
export const MOBILE_SCALE = 0.62;

/** Roughly 820px. Between the two, not a smaller desktop. */
export const TABLET_SCALE = 0.82;

/**
 * The CSS custom properties a beat contributes.
 *
 * Deliberately UNITLESS numbers rather than `190ms` strings. The stylesheet
 * multiplies both by `--argus-scale` before turning them into a time, which
 * is what lets one media query compress the entire choreography for a narrow
 * viewport (see `MOBILE_SCALE` and the Phase 8 block in globals.css). A
 * component cannot express "shorter on a phone" through an inline style, and
 * an emitted `ms` string would make the scale impossible to apply.
 *
 * Returned as a plain object so it can be spread straight into a `style`
 * prop, and so a test can assert the exact values a component will emit.
 */
export function beatStyle(beat: Beat, ease?: string): Record<string, string> {
  const style: Record<string, string> = {
    "--argus-delay": `${beat.delay}`,
    "--argus-dur": `${beat.duration}`,
  };
  if (ease) style["--argus-ease"] = ease;
  return style;
}

/** Every hero beat that carries words the reader needs, for the readability
 * budget assertion.
 *
 * The field is excluded on purpose: it is an illustration of facts the copy
 * already states, so it is allowed to finish last. The strip's records are
 * excluded because they are not on a timeline at all: they arrive with the
 * accepted replay, whenever that resolves. */
export const HERO_READABLE_BEATS = [
  "eyebrow",
  "headline1",
  "headline2",
  "headline3",
  "headline4",
  "thesis",
  "ctaPrimary",
  "ctaSecondary",
  "stripLabel",
] as const;
