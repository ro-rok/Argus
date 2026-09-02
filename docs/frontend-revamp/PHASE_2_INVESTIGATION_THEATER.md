# ARGUS Frontend Revamp — Phase 2: Investigation Theater Causal Cartography Workspace

## 1. Verdict

**PASS WITH LIMITATIONS.**

The Investigation Theater is recomposed from a vertically stacked dashboard of
equally weighted panels into a coordinated chronological instrument: an
Incident Spine, a deterministic Causal Field with an explicit observation
frontier, a persistent adaptive Inspector, an explicit human-authority
boundary band, a compact evidence index, and a precise playback rail. Replay
and live feed the same presentation architecture. Every truth, temporal,
`Maybe`, approval, and recovery contract is preserved. The full serialized
release gate is green.

Remaining limitations are cosmetic or deferred to Phase 3 (see §20); none
weaken temporal or evidence truth and none change a protected contract.

## 2. Before → after

**Before.** `investigation-theater.tsx` rendered a fixed vertical stack:
header → surface tablist → (Timeline heading + playback controls +
`TimelinePanel` list) → 2-up grid of `NodeGraphPanel` / `ReasoningPanel` →
full-width `EvidencePanel` card grid → 2-up grid of `ApprovalPanel` /
`CompletionPanel`. Every region competed for attention at the same weight;
chronology was a scrollable list; the cursor was implicit in that list.

**After.** A single `TheaterWorkspace` arranges:

- **Incident Spine** (`<header>`): source, historical/live context, the one
  `LifecycleBadge`, transport `Connection:` label, and a non-authoritative
  as-of / latest position chip. Hosts the surface tablist.
- **Causal Field** (SVG + DOM): records placed on a deterministic
  chronological x-axis in stable record-class lanes, with an explicit
  **observation frontier** at the scrub cursor and authoritative citation
  connectors on selection.
- **Persistent Inspector**: adapts to the selected record / evidence, and
  always anchors Reasoning (hypothesis + V2/V3 + confidence) plus a
  collapsible live Process graph.
- **Human Authority Boundary** band: `ApprovalPanel` wrapped in the Phase 1
  `SemanticBoundary`, with explicit stage labelling.
- **Outcome and recovery** band: `CompletionPanel`, full width.
- **Compact Evidence index**: the whole evidence set, collapsed by default.
- **Playback Rail**: exact `PlaybackControls` plus a horizontal
  scrubber-style chronology strip that owns the cursor.
- Below `sm`, the horizontal field is replaced by a dedicated vertical
  `MobileChronologyRail`; the Inspector falls into document flow.

The result reads as an investigation forming along a timeline, not a page of
cards.

## 3. Final workspace architecture

```
Incident Spine  (<header>: identity · source · historical/live · lifecycle · connection · as-of chip · [Investigation | Evidence Graph])
────────────────────────────────────────────────────────────────────────────────────────
  desktop (lg+)                                     │  Inspector (sticky, 22–26rem)
  ┌ Causal Field (SVG+DOM lanes + frontier) ──────┐ │  selection detail (record | evidence | none)
  │ Onset · Context · Observations · Evidence ·   │ │  Reasoning (hypothesis, V2/V3, confidence)
  │ Reasoning · Human gate · Action               │ │  Process graph (live only, collapsible)
  └──────────────────────────────────────────────┘ │
  Evidence index (compact, collapsed)              │
  Human Authority Boundary (SemanticBoundary)      │
  Outcome and recovery (CompletionPanel)           │
────────────────────────────────────────────────────────────────────────────────────────
  Playback Rail (full width): |< < play > >|  1x 2x 4x 8x  ·  role=list "Investigation timeline" horizontal scrubber
```

- **Tablet (820)**: same order, single column — field full width, Inspector
  docks directly below it, then the boundary / outcome / evidence / rail.
- **Mobile (390)**: `MobileChronologyRail` (vertical, `order-first`), then the
  Inspector in flow, then evidence / boundary / outcome, then the rail.

Data flow is unchanged: `live-investigation-theater.tsx` /
`showcase-investigation-theater.tsx` build the one
`IncidentPresentationProjection` and pass it to the single
`InvestigationTheater`, which renders one `TheaterWorkspace`. No source-specific
layout or state branch exists (only projection-driven conditionals, e.g. the
Process graph renders only when `projection.nodes.available`).

## 4. Chronological field

- **Data source.** `projection.timeline` (`TimelineEntryPresentation[]`) and
  `projection.evidence` (`EvidencePresentation[]`), read-only. Both are
  already the exact as-of prefix produced by the reducers.
- **Record classes (lanes).** `lib/investigation/field-lanes.ts` maps each
  record to one of six reading-order lanes purely from its own
  `phaseOrEventType` (live `event_type` or replay `phase`) plus `nodeName`:
  Onset, Context, Observations, Reasoning, Human gate, Action. The mapping is
  total and deterministic; an unknown vocabulary value falls back to
  Observations rather than throwing. A dedicated Evidence row is inserted
  directly below Observations only when evidence exists. Lanes with zero
  records do not render.
- **Ordering.** Left to right, `projection.timeline` array order (which is
  sequence order). Ordinal, not proportional to elapsed time — every record
  gets one slot.
- **Geometry.** `x(i) = labelWidth + i·slot`, `slot = clamp(available /
  (n-1), 22, 64)` measured from the container via `ResizeObserver`;
  `y(lane) = topInset + HEADER + laneIndex·54 + 27`. A minimum field height
  keeps the instrument present at low record counts. If the content exceeds
  the scroller width, an isolated `overflow-x-auto` scroller parks the
  frontier ~96px from the right edge. Geometry lives only in component
  state — never in Zustand or the projection.
- **Selected state.** A new `selectedRecordId` (Zustand, an id string only —
  identical in kind to `selectedEvidenceId` / `selectedClaimField`) marks the
  inspected record. Selecting a field mark opens the Inspector and does **not**
  move the frontier. A selection that leaves the current prefix clears itself
  (the same self-healing pattern the Evidence Graph uses for a stale
  `?claim=`). Marks are real `<button>`s with full text `aria-label` and
  `aria-pressed`.

## 5. Observation frontier

- **Meaning.** "Everything up to here belongs to the currently selected
  as-of window." A knowledge-in-time boundary, not certainty and not
  progress. A restrained 2px vertical registration line with 6px caps and a
  DOM text label; no glow, no scanner.
- **Position.** At the scrub cursor's ordinal, which in this architecture is
  always the last record of the current prefix (rail clicks and playback
  re-slice the projection). At tip the label reads
  `LATEST AVAILABLE · SEQ n`; at a historical cursor it reads
  `AS OF SEQ n` and the whole rule turns to the human-decision gold so a
  non-tip window is unmistakable.
- **Future records.** Never rendered, never dimmed, never previewed — they
  are simply absent from `projection.timeline`. The mobile rail closes with
  an explicit `AS OF SEQ n · later records withheld at this cursor` line.
- **Cursor behaviour.** Forward/backward stepping, jump-to-start,
  jump-to-latest, speed 1x–8x, and clicking a strip record all set
  `cursorIndex`; the wrapper re-projects the prefix; the field, frontier,
  frontier label, and spine chip update immediately. Returning to tip
  (`cursorIndex = null`) restores full tip authority.

## 6. Playback rail

`PlaybackControls` is unchanged: `|<` jump to start, `<` step backward,
play/pause, `>` step forward, `>|` jump to latest, and 1x/2x/4x/8x speed,
all DOM, keyboard-first, always visible. Beside it, `ChronologyStrip` is the
canonical accessible equivalent of the field: `role="list"` named
"Investigation timeline", one `role="listitem"` `<button>` per record in
sequence, `aria-current="step"` on the frontier record, click sets the
cursor (clicking the last record returns to the tip). This preserves the
exact interaction contract the prior `TimelinePanel` carried (the browser
specs click `.first()` and `.nth(14)` and assert counts). Engineering mode
adds a `phaseOrEventType · nodeName` line per strip card.

## 7. Inspector

`TheaterInspector` is a stack of small sections, not a conditional monolith:

- **Selection detail** — adapts to the selection kind:
  - *Evidence*: reuses `EvidenceCard` for the body, plus (Engineering) the
    bounded detail and scrubbed tool arguments, plus a "Cited by" list of
    records.
  - *Record*: identity + lane, status, summary, any
    `historicalUnavailableReason`, a Sequence and source block (seq, actor,
    node; Engineering adds type / provenance / occurred), a "Cited evidence"
    list, and (Engineering) the raw event.
  - *None*: a short prompt to select a mark.
  Evidence rows and record rows cross-link (selecting one swaps the
  Inspector to the other).
- **Reasoning** — `ReasoningPanel` verbatim: hypothesis excerpt, V2 / V3
  structured-causal status badges, and numeric confidence or its exact
  unavailable reason. Confidence is never represented spatially.
- **Process graph** — `NodeGraphPanel` verbatim, collapsible, rendered only
  when `projection.nodes.available` (live). Absent for replay.

Story vs Engineering changes density and identifier exposure here (raw
event, event type, provenance class, tool arguments), never facts,
unfavourable findings, unavailable reasons, or approval visibility.

## 8. Evidence treatment

Three coordinated surfaces over one truth:

- **Field** — an Evidence row under Observations places each evidence datum
  at the x of the earliest record that cites it; selecting it opens the
  Inspector and highlights the citing records.
- **Inspector** — full evidence detail (reusing `EvidenceCard`), and the
  citation relationship stated in text.
- **Evidence index** — the complete set, collapsed by default behind a
  visible `Evidence (n)` header, as a dense one-row-per-entry list; selecting
  a row uses the same shared `selectedEvidenceId`.

`EvidenceCard`, `EvidencePanel`'s `kind` handling, and the `Evidence (n)`
header text are preserved. There is no second representation of evidence
truth — the field, index, and Inspector all read `projection.evidence` and
share one selection.

## 9. Hypothesis / grounding / confidence

- Hypothesis is shown as its exact text excerpt in the Inspector's Reasoning
  section, next in the field only implicitly (the Reasoning lane marks the
  point at which causal-hypothesis records exist).
- **Structural (V2)** and **semantic (V3)** grounding stay distinct status
  badges with their current semantic vocabulary; they are not collapsed into
  a single "verified" state. The Evidence Graph view keeps its separate
  citation / V2 bracket / V3 stamp / policy-gate treatment unchanged (Phase 3
  owns its redesign).
- Confidence is numeric text (`n%`) or the exact unavailable reason — no
  gauge, meter, or count-up.

## 10. Approval / recovery

- **Human boundary.** `ApprovalGate` wraps the unchanged `ApprovalPanel` in
  the Phase 1 `SemanticBoundary` (gold left rule, `bg-surface-annotation`).
  It names the stage explicitly — "Remediation proposed", "Approval
  requested — awaiting a human decision", "Decision recorded: <decision>",
  "No human-approval gate was required", "Human-approval gate not reached" —
  derived only from `projection.approval` / `projection.actionProposal`. The
  underlying mutation is untouched: server-confirmed, non-optimistic, with
  the double-submit guard and the "reason text is not exposed by the API"
  disclosure intact. Approve is neutral primary; Reject is the outlined
  destructive control; neither glows and nothing renders past the gate
  before resolution.
- **Recovery.** Separate "Outcome and recovery" band via the unchanged
  `CompletionPanel`: the bounded "Why it stopped" reason, terminal scalar
  fields, and the recovery record or its exact unavailable reason. Recovery
  is never implied by crossing approval, by lifecycle completion, or by
  confidence.

## 11. Responsive behaviour

Capture harness asserts `scrollWidth <= clientWidth + 2` before every
screenshot, and the release `responsive.spec.ts` asserts the same on the
Theater and Evidence Graph at all three widths.

| Viewport | Composition | Overflow |
| --- | --- | --- |
| **1440** | 2-column: Causal Field + Evidence index + boundary + outcome in the left column, sticky Inspector right; full-width Playback Rail below. 30-record REAL-INC-003 fits without a field scroll. | none (`scrollWidth === clientWidth`) |
| **820** | Single column: field full width, Inspector docked directly below, then boundary / outcome / evidence / rail. | none; approval-state 55px overflow found and fixed (`min-w-0` + contained `pre`) |
| **390×844** | `MobileChronologyRail` (vertical record cards on a timeline spine, gold frontier close line) floated first; Inspector in document flow; sticky playback controls. No horizontal field, no drag-only nav, no tiny SVG labels. | none |

`playwright.config.ts` serialization (`fullyParallel: false`, `workers: 1`)
and `vitest.config.ts` (`fileParallelism: false`, `maxWorkers: 1`) are
unchanged.

## 12. Accessibility

- Every record and evidence mark is a real `<button>` with a descriptive
  `aria-label` (`Sequence n. <lane>. <title>. <summary>`) and `aria-pressed`.
- The canonical `role="list"` "Investigation timeline" with one
  `role="listitem"` per record is preserved as the field's text/keyboard
  equivalent and the cursor control.
- The SVG connector layer is `aria-hidden`; the citation relationship is
  stated in the Inspector as text ("Cited evidence", "Cited by").
- `<header>` landmark preserved (temporal test reads it as `banner`); one
  `h1` per route (verified in production).
- The observation frontier is DOM with a real text label (legible at high
  zoom); the frontier state is also stated in the spine chip and the mobile
  close line, never by colour/position alone.
- Focus-visible rings on every interactive element; the tablist roles/ids
  and tabpanel ids are unchanged.

## 13. Reduced motion

`prefers-reduced-motion: reduce` is a complete equivalent: the global CSS
clamps all transitions/animations; field marks, frontier, selection, and
inspector swaps are immediate; citation connectors use the existing
`DrawEvidenceConnection` primitive which renders the full line instantly
under reduced motion; no component state is gated on an animation
completing; the playback interval still advances discretely at the chosen
rate. `reduced-motion.spec.ts` passes.

## 14. Motion

Operational motion only, using the Phase 1 tokens:

- **Micro (140ms)** — mark hover / selection background and ring, via
  `duration-[var(--motion-micro)]` (reduced-motion clamped).
- **Control (220ms)** — tablist and disclosure toggles (existing transitions).
- **Inspector handoff (300ms)** — inherited from existing motion primitives.
- Citation connectors draw with the existing reveal primitive.

No looping glow, no floating records, no value count-up, no
sympathetic movement of neighbouring records, no future-record reveal, no
liveness pulse. The frontier is an immediate snap.

## 15. Performance

- No `requestAnimationFrame` loop, no canvas, no WebGL, no new dependency.
- Field geometry recomputes only on data / selection / cursor / container
  resize; a single `ResizeObserver` on the scroller measures width only;
  lane assignment and evidence placement are memoised; one auto-scroll
  effect keyed on the frontier position.
- Production build: **PASS** — Turbopack compile 36.4s, TypeScript 64s, 10
  static pages generated. Route set unchanged.
- Production browser: REAL-INC-003 Theater, selected REAL-INC-005 Evidence
  Graph, and `/incidents` each render with one `h1`, no console
  warnings/errors (backend-unavailable 502 noise excluded), no `pageerror`,
  and `scrollWidth === clientWidth`.

## 16. Screenshots

Stored under [`phase2-screenshots/`](./phase2-screenshots/), separate from
Phase 0/1. Captured by `frontend/e2e/phase2-capture.spec.ts` (not part of the
release gate; each capture asserts no document overflow first).

- **1440 desktop, REAL-INC-003**: `tip-terminal`, `story`, `engineering`,
  `initial`, `mid-investigation`, `evidence-rich`, `record-selected`,
  `hypothesis`, `approval`.
- **1440 desktop, Evidence Graph**: `desktop-real-inc-005-evidence-graph-claim`
  (selected `failure_mechanism` claim; V2 grounded / V3 unsupported / policy
  Blocked chain intact).
- **820 tablet, REAL-INC-003**: `active`, `inspector` (selected record),
  `approval`.
- **390 mobile, REAL-INC-003**: `tip`, `initial`, `evidence-rich`,
  `record-selected`, `approval`.

### Refinement passes

1. **Pass A** — first capture exposed: the Evidence index card grid
   dominating the page, a too-short field, the frontier label clipping at the
   right edge, a truncated "Action & verification" lane label, and a genuine
   55px tablet overflow in the approval state. Fixed: collapsed compact
   Evidence index, field minimum height + larger marks, `MIN_SLOT` reduced so
   realistic record counts fit at 1440, frontier label right-alignment and an
   auto-scroll-to-frontier, shortened lane labels, and `min-w-0` /
   contained-`pre` hardening on the boundary and rail.
2. **Pass B** — second capture exposed: a tall Inspector leaving dead space
   beside a short left column, and V2/V3 status badges rendering as ragged
   pills in the narrow desktop column. Fixed: moved the boundary and outcome
   bands into the left column to balance the two columns, made the grounding
   badges wrap as full-width blocks, widened the Inspector, and moved the
   mobile rail last in DOM with `order-first` so a duplicated record summary
   never shadows the desktop-visible copy for a `.first()` locator. Mobile
   confirmed as a true vertical rail (not a shrunk desktop field).

## 17. Tests

Commands run (via `corepack pnpm`, serialized config):

| Check | Result |
| --- | --- |
| `pnpm test` (full Vitest) | **PASS** — 54 files / 422 tests (baseline 53 / 414; +`field-lanes.test.ts`, +2 store tests) |
| `pnpm exec vitest run tests/temporal-integrity.test.tsx` | **PASS** — 1 file / 8 tests |
| `pnpm typecheck` | **PASS** |
| `pnpm lint` | **PASS** — one pre-existing non-blocking `_active` unused-var warning in `components/motion/primitives.tsx` |
| Focused Playwright (`theater`, `evidence-graph`, `reduced-motion`, `responsive`, `homepage`, `lab`) | **PASS** — 49/49 across desktop, tablet, mobile |
| Supplemental Playwright (`architecture-engineering`, `backend-health`, `incidents-corpus`, `investigate`, `live-investigation`) | **PASS** — 32/32 |
| `pnpm build` | **PASS** |
| `git diff --check` | clean (CRLF advisory only) |
| No-repeated-hyphen scan (`tests/no-double-hyphen-scan*.test.ts`) | **PASS** (capture spec + new prose reworded) |

Continuously during development: temporal-integrity, `investigation-theater-store`,
`timeline-panel`, `node-graph-panel`, `approval-panel`, `completion-panel`,
`showcase-reducer`, `event-reducer`, `evidence-graph-view`, `field-lanes`,
plus `theater` / `live-investigation` / `evidence-graph` / `reduced-motion` /
`responsive` Playwright, and forward/reverse cursor scrubbing.

## 18. Protected contracts

Confirmed unchanged:

- backend API schema, SSE transport, `ARGUS_INVESTIGATION_EVENT_V1` /
  `ARGUS_INVESTIGATION_REPLAY_V1` event/replay schemas;
- `IncidentPresentationProjection` meaning and `Maybe<T>` semantics
  (`projection-types.ts` untouched);
- `event-reducer.ts` / `showcase-reducer.ts` / `evidence-graph-projection.ts`
  (untouched) — replay prefix, live historical prefix, snapshot-withheld-at-
  non-tip, terminal-artifact-withheld, and tip-restoration behaviour;
- React Query ownership of remote state; Zustand as local UI controls only
  (the one addition, `selectedRecordId`, holds an id string and is reset by
  `setActiveIncident`, exactly like the existing selection fields);
- URL ownership of `?view=` / `?claim=` (`use-evidence-graph-url-state.ts`
  untouched);
- Evidence Graph persisted-`cites`-edge policy; structural vs semantic
  grounding meaning; approval mutation semantics (`ApprovalPanel` and
  `use-approve-incident.ts` untouched); recovery vs completion distinction;
- route source authorities (`incident-detail-router.tsx` untouched).

`frontend/next.config.ts` gained `devIndicators: false` — a dev-only
setting with no effect on the production build output.

## 19. Documentation artifact

This file: `docs/frontend-revamp/PHASE_2_INVESTIGATION_THEATER.md`.

## 20. Known limitations

1. **Record deep-linking** — `selectedRecordId` is local-only; there is no
   `?record=` URL parameter. Deferred (Phase 3 candidate); not a regression.
2. **Grounding status badge copy** — the Inspector's Reasoning section shows
   the raw V2/V3 status strings (e.g. "valid (ARGUS_CAUSAL_GROUNDING_V2
   applied to V3 fields)"); in the narrow desktop column these wrap as a
   multi-line block. Legible and honest, but the presentation of grounding
   status is Phase 3's remit and was not reworded here.
3. **Sparse showcase outcome** — for a showcase-replay tip, the "Outcome"
   sub-section can render its heading with few or no scalar rows, because
   `CompletionPanel` (unchanged) only surfaces top-level scalar fields of
   `finalState` and the showcase shape nests everything under object keys.
   Pre-existing `CompletionPanel` behaviour.
4. **Field horizontal scroll at very high record counts** — beyond roughly 45
   records at 1440 the field uses its isolated `overflow-x-auto` scroller and
   auto-parks the frontier near the right edge. No document overflow.
5. **Live distributed-backend success path** still requires separately
   configured infrastructure; this gate used the repository's mocked-live
   contract coverage and honest unavailable-state checks (unchanged repo
   condition).

## 21. Phase 3 readiness

**READY.**

- Theater composition is materially transformed (stacked panels → chronological
  field + frontier + persistent inspector + boundary band + playback rail).
- Chronology is legible; the observation frontier semantics are exact (end of
  the as-of prefix, gold at a historical cursor, nothing future rendered).
- The Inspector works and adapts to record / evidence / none with Story vs
  Engineering density.
- Playback works forward, in reverse, and restores tip authority; cursor
  integrity passes (temporal-integrity 8/8, scrub browser specs green).
- Replay and live share one presentation architecture.
- Story / Engineering work.
- Mobile is intentionally designed (dedicated vertical rail).
- Reduced motion is a complete equivalent; keyboard reachability and
  selection are preserved.
- Unavailable state remains truthful; approval semantics remain exact;
  recovery remains distinct.
- Full Vitest, focused + supplemental Playwright, and the production build
  pass; the production console is clean.
- Screenshots received two screenshot-driven refinement passes.
- No backend, event, projection, reducer, URL, or approval contract changed.

The Evidence Graph view is styled consistently and not broken; its
deeper redesign (citation grammar, V2/V3 marks, grounding detail) is Phase 3.
