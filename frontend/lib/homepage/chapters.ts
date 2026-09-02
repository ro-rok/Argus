/**
 * Phase 4: the homepage's explicit chapter model.
 *
 * The homepage is a guided investigation, not a feature list. This module is
 * the single place that declares what the chapters are, what question each
 * one answers, and which accepted artifact supplies its facts. Everything
 * else -- the chapter rail, the anchors, the persistent Investigation Field,
 * the scroll orchestration -- derives from this array rather than
 * re-deriving its own ordering.
 *
 * This is presentation structure, deliberately NOT application state: no
 * component writes to it, nothing here is persisted, and no URL owns it.
 * The Investigation Theater's chronology and the Evidence Graph's claim
 * selection remain the only authorities over real incident state.
 */

/** The visual states the persistent Investigation Field moves through. One
 * per chapter, in narrative order -- the field's layer stack is keyed off
 * these, so adding a chapter here without a matching field state is a type
 * error rather than a silent visual gap. */
export const FIELD_STATES = [
  "disturbance",
  "observation",
  "chronology",
  "claim",
  "proof",
  "authority",
  "recovery",
  "record",
] as const;

export type FieldState = (typeof FIELD_STATES)[number];

export interface HomepageChapter {
  /** Anchor id -- real `#` navigation, used by the chapter rail. */
  id: string;
  /** Editorial chapter number, e.g. "01". Presentation only. */
  number: string;
  /** Short rail title, e.g. "Disturbance". */
  title: string;
  /** The chapter's editorial statement -- rendered as its `<h2>`. Chapters
   * assert; they do not merely label. */
  statement: string;
  /** The question this chapter answers, printed as a mono annotation above
   * the statement. */
  question: string;
  /** What this chapter is for, narratively. Also the rail link's accessible
   * description, so the rail is never decoration-only. */
  purpose: string;
  /** Which accepted ARGUS artifact supplies this chapter's facts. Rendered
   * as a mono provenance annotation -- the homepage never asserts anything
   * it cannot point at. */
  source: string;
  /** The persistent field's state while this chapter is active. */
  fieldState: FieldState;
}

export const HOMEPAGE_CHAPTERS: HomepageChapter[] = [
  {
    id: "disturbance",
    number: "01",
    title: "Disturbance",
    statement: "An incident begins as an incomplete signal.",
    question: "What happened?",
    purpose: "An incident enters the investigation field as an incomplete signal.",
    source: "REAL-INC-003 · evt-0 alert_received",
    fieldState: "disturbance",
  },
  {
    id: "observation",
    number: "02",
    title: "Observation",
    statement: "Evidence is gathered, not assumed.",
    question: "What do we actually know?",
    purpose: "Metrics, logs, deploy history and retrieved runbook context enter the field as separate observations.",
    source: "REAL-INC-003 · context_retrieved and tool_result events",
    fieldState: "observation",
  },
  {
    id: "investigation",
    number: "03",
    title: "Investigation",
    statement: "The investigation acquires an order.",
    question: "What changed before the failure?",
    purpose: "Observations acquire an order. The field becomes a chronology with an observation frontier.",
    source: "REAL-INC-003 · projected replay timeline",
    fieldState: "chronology",
  },
  {
    id: "claim",
    number: "04",
    title: "Hypothesis",
    statement: "A hypothesis is a claim, not a conclusion.",
    question: "What explanation fits the evidence?",
    purpose: "A structured causal hypothesis forms above the evidence. It is a claim, not yet a conclusion.",
    source: "REAL-INC-003 · evt-22 / evt-23 causal hypothesis",
    fieldState: "claim",
  },
  {
    id: "proof",
    number: "05",
    title: "Proof",
    statement: "A valid citation is not proof",
    question: "Does the citation actually support the claim?",
    purpose: "A claim can cite real evidence, pass every structural check, and still be unsupported.",
    source: "REAL-INC-005 · replay, evidence appendix, falsification report",
    fieldState: "proof",
  },
  {
    id: "authority",
    number: "06",
    title: "Authority",
    statement: "The system proposes. A human decides.",
    question: "What may the system do?",
    purpose: "The investigation reaches a boundary it cannot cross by itself.",
    source: "REAL-INC-001 and REAL-INC-003 · approval_or_escalation events",
    fieldState: "authority",
  },
  {
    id: "recovery",
    number: "07",
    title: "Recovery",
    statement: "Recovery is verified, not declared.",
    question: "Did the system actually recover?",
    purpose: "Recovery is verified separately from the action, by a different actor, against post-restoration checks.",
    source: "REAL-INC-001 and REAL-INC-003 · recovery events",
    fieldState: "recovery",
  },
  {
    id: "record",
    number: "08",
    title: "Record",
    statement: "An investigation becomes a record.",
    question: "What is left afterwards?",
    purpose: "The whole investigation becomes one inspectable, replayable, citable record.",
    source: "showcase/manifest.json and the accepted incident corpus",
    fieldState: "record",
  },
];

export const CHAPTER_COUNT = HOMEPAGE_CHAPTERS.length;

/** Index of a chapter by id; -1 when unknown. Kept here so the rail and the
 * field agree on ordering without either owning it. */
export function chapterIndexById(id: string): number {
  return HOMEPAGE_CHAPTERS.findIndex((chapter) => chapter.id === id);
}
