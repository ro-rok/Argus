# Phase 3 — Evidence Graph + Grounding Refinement

> Governing rule: **a citation is not proof.** claim → cited evidence → citation
> relationship → structural grounding (V2) → semantic support (V3) →
> contradiction / unsupported → remediation / policy safety — each kept
> visually and semantically distinct, none inventing causality, trust,
> confidence, or support.

---

## 1. Verdict

**PASS WITH LIMITATIONS.**

Phase 3 recomposes the Evidence Graph into a three-zone **proof ledger** and
introduces one shared grounding-presentation adapter that the Evidence Graph
detail and the Investigation Theater Inspector both consume. No projection,
reducer, policy, backend, SSE, URL-ownership, or approval semantics changed.
Full serial gate green (typecheck, lint, 55 vitest files / 442 tests, 99
Playwright, production build). Two screenshot-driven refinement passes ran.

Limitations are the deferrals carried from Phase 2, not defects — see §20.

---

## 2. Skills used

### `.claude/skills/` before Phase 3

Empty — the directory did not exist. `.claude/` is covered by the repo
`.gitignore`, so skills copied in are local tooling only (never committed).

### MengTo reference located

`/.references/Skills-main/agent-skills/web-design/` (127 skills). The other
`.references/*` repos (`kage`, `sketchbook`, `sylva`, `threeui`, `towers`) were
not relevant.

### Copied into `.claude/skills/`

| Skill | Source | Why |
|---|---|---|
| `technical-wireframe-info-layout` | `…/web-design/technical-wireframe-info-layout` | connector annotations, sparse info labels, "emphasis from line weight & placement, not colour", "don't overload with labels/lines until the diagram is noisy" |
| `operational-enterprise-ai` | `…/web-design/operational-enterprise-ai` | approvals / auditability / exceptions / rollback as a stable data model with text-equivalents for diagrams; "confirm the visitor can state what requires approval and how rollback works"; 160–220ms control motion; settled state immediately under reduced motion |
| `animation-systems` | `…/web-design/animation-systems` | duration/easing defaults; "if an animation doesn't serve hierarchy/feedback/continuity, delete it"; reduced-motion = instant state |
| `split-layout-technical` | `…/web-design/split-layout-technical` | hairline framing, mono metadata rails, one panel denser than the other, "stack panels vertically on smaller screens without losing the sense of separate zones" |

### Applied

- **technical-wireframe-info-layout** → the citation plane's connector grammar:
  1px lines, available vs dashed-unavailable only, no thickness/length/colour
  carrying a verdict; annotation restraint (one meaning-sentence per zone, not a
  field of tags). **Rejected** its central "exploded 3D / WebGL / canvas
  centrepiece" recommendation — Phase 3 forbids WebGL/canvas.
- **operational-enterprise-ai** → the grounding ledger's row model
  (claim → cites → structural → semantic → contradiction/support → policy), each
  row with its own explicit unavailable state; the remediation policy modelled
  as a *separate decision gate* with a standing "not a grounding result" note.
  **Rejected** all landing-page chrome (hero, metric interludes, testimonials,
  FAQ, CTA).
- **animation-systems** → confirmed Phase 1's 140/220/300 ms tokens; the
  Evidence Graph connector first-reveal moved off `narrative` (560 ms) to
  `control` (220 ms). ARGUS motion tokens outrank the skill's looser numbers.
- **split-layout-technical** → the desktop 3-zone grid (240 / 1fr / 380) and
  the "stack, don't shrink" tablet/mobile treatment. **Rejected** its
  "immersive / atmospheric panel" framing.

### Rejected candidates

`product-proof-saas` (landing-page conversion skill — "interface as evidence"
principle noted, skill not applied); `container-lines`, `number-details`,
`nested-container-frames`, `light-mode-paper-technical`, `editorial-tech`
(redundant with the shipped Phase 1 Causal Cartography design system, which is
authoritative); every `threejs / webgl / globe / particle / shader /
scroll-world / cinematic-*` skill (explicitly out of scope).

---

## 3. Before → after

| | Before (Phase 2 end) | After (Phase 3) |
|---|---|---|
| **Graph layout** | one column: claim wrap-row → evidence wrap-row → detail stacked below; connectors claim-chip→evidence-chip | 3-zone `lg` grid — **claim rail** (left) · **citation plane + deduped evidence rail** (centre, claim-anchored SVG connectors) · **sticky grounding ledger** (right). Single-column stack below `lg` that reads as the mobile proof stepper. |
| **Grounding vocabulary** | raw enum / long `grounding_status` strings rendered inline; Engineering-only detail | one pure adapter `lib/investigation/grounding-presentation.ts` → `{ headline, role, statement, …source fields }` or exact `GroundingUnavailable`. Underlying enums/contracts untouched. |
| **Detail surface** | 5 flat sections | 6-step numbered ledger: `01 Claim → 02 Cites → 03 Structural V2 → 04 Semantic V3 → 05 Contradiction / support → 06 Remediation policy` |
| **Citation meaning** | thin connector, meaning implicit | connector + anchor card ("cites N records") + ledger sentence: *"A persisted claim→evidence reference … not a judgement that the evidence supports the claim."* |
| **Theater Inspector** | `V2: valid (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)` — a long implementation string that wrapped in the narrow inspector | `Structural grounding · V2` → **Structurally valid**; raw string kept as an Engineering-mode identifier line. Shares the Evidence Graph vocabulary via `describeAggregateStructuralStatus`. |
| **Connector motion** | 560 ms `narrative` first reveal | 220 ms `control` first reveal; `micro` on re-selection; final geometry immediately under reduced motion |

---

## 4. Evidence Graph architecture

**Source / projection authority — unchanged.**
`lib/investigation/evidence-graph-projection.ts` still owns every fact:
`buildEvidenceGraphFromReplay` / `buildEvidenceGraphFromLiveProjection` →
`Maybe<EvidenceGraphProjection>`. Edges are `relationship: "cites"` only (the
backend `supports/contradicts/context` literal is dropped by `build_replay.py`
before it reaches the bundled artifacts). V3 semantic data exists for
REAL-INC-005 only. Live incidents are `claimLevelDataAvailable: false`.

**Presentation.**
`EvidenceGraphView` keeps its three branches (unavailable graph / no claim-level
data / graph). The graph branch renders `ProofLedgerWorkspace`:

```
lg grid  [ minmax(200,240) | minmax(0,1fr) | minmax(320,380) ]

 CLAIM RAIL            CITATION PLANE + EVIDENCE RAIL         GROUNDING LEDGER
 ┌───────────┐         ┌─────────────────────────────┐       ┌──────────────┐
 │ ⟦⟧ claim  │         │  ┌ selected-claim anchor ┐   │       │ 01 Claim     │
 │ [V2][V3]  │         │  └───────────┬───────────┘   │       │ 02 Cites     │
 │ ⟦⟧ claim  │  ···>   │       cites  · · · ·         │  ···> │ 03 Structural│
 │ ⟦⟧ claim  │         │  Evidence (n)   [ev][ev]     │       │ 04 Semantic  │
 └───────────┘         │  SVG line layer = aria-hidden │       │ 05 Contra/sup│
                       └─────────────────────────────┘       │ 06 Policy    │
                                                             └──────────────┘
 < lg : the three zones stack in this exact order (claim → plane → ledger),
        which is the mobile proof-stepper reading order.
```

Connectors are measured-ref SVG (`getBoundingClientRect` in `useLayoutEffect`,
recomputed only on selected-claim / graph-data / viewport change) — the Phase 2
architecture, not a force / radial / freeform canvas. Lines are drawn only for
the **selected claim's own persisted `cites` edges** — never inferred from
proximity, service name, lane, or similarity.

---

## 5. Citation grammar

| Element | Exact meaning | Explicitly NOT |
|---|---|---|
| 1px connector, `stroke-semantic-context/60` | this claim cites this evidence record | support, causality, confidence, recency, strength |
| 1px **dashed** connector, `stroke-semantic-unavailable/55` | the claim cites an `evidence_id` that is not in the incident's evidence appendix (the citation is real; its target is missing) | a failed or contradicted citation |
| anchor card "cites N records" | count of persisted `cites` edges for the selected claim | a score |
| ledger step 02 sentence | *"A persisted claim→evidence reference: this claim cited this evidence. It is not a judgement that the evidence supports the claim."* | — |
| claim button `sr-only` "Cites: <ids>" | textual equivalent of the connectors for assistive tech | — |

No connector attribute (length, angle, thickness, colour, endpoint position)
encodes any verdict. `strokeWidth` is a constant `1`.

---

## 6. Structural grounding / V2

`describeStructural(Maybe<StructuralGroundingResult>)`:

| `statusValue` (from the single shared `deriveStructuralGroundingStatusValue`) | headline | role (→ `StatusBadge` colour) | statement (verbatim from `STRUCTURAL_GROUNDING_STATUS_LABELS`) |
|---|---|---|---|
| `supported` | **Valid** | `supported` (emerald) | "Structurally grounded" |
| `failed` | **Invalid** | `failed` (red) | "Structurally invalid" |
| `unavailable` (unrecognised encoding) | **Not assessable** | `unavailable` (grey) | "Structural grounding not assessable" |
| `Maybe` unavailable | — | — | `GroundingUnavailable` with the **exact** reason → `UnavailableState` |

Ledger section header text and `aria-label` remain
`Structural grounding · ARGUS_CAUSAL_GROUNDING_V2`. Engineering mode adds the
verbatim `rawStatus` string as an identifier line. The bracket glyph `⟦ ⟧` on
each claim-rail chip marks "the V2 structural contract was evaluated"; the
outcome is always in the text headline, never in the glyph.

---

## 7. Semantic grounding / V3

`describeSemantic(Maybe<SemanticGroundingResult>)` — the backend
`SemanticSupportStatus` literal is passed through, never renamed or collapsed
into the V2 vocabulary:

| `status` | headline (= canonical `STATUS_LABELS`) | `supportKind` | role | statement |
|---|---|---|---|---|
| `supported` | Supported | `supported` | `supported` | "The cited evidence semantically supports this claim." |
| `unsupported` | Unsupported | `unsupported` | `failed` | "The cited evidence does not establish this claim. This is not a finding that the claim is false." |
| `contradicted` | Contradicted | `contradicted` | `failed` | "The cited evidence challenges this claim." |
| `insufficient_evidence` | Insufficient evidence | `insufficient` | `insufficient` | "There is not enough evidence to assess semantic support either way." |
| `not_assessable` | Not assessable | `not_assessable` | `unavailable` | "Semantic support could not be assessed for this claim." |
| `Maybe` unavailable | — | — | — | `GroundingUnavailable` with the exact reason |

Ledger header / `aria-label` remain
`Semantic grounding · ARGUS_CAUSAL_GROUNDING_V3`. The V3 assessment renders as a
distinct badge + statement block, visually unlike the citation connector and
unlike the V2 bracket. Engineering mode adds `validatorProvenance` and
`reasonCodes`. The judge's own explanation (`judgeReason`) shows in both modes
when present.

---

## 8. Contradiction / unsupported / unavailable

A dedicated ledger step **05 Contradiction / support** states the factual
status in words, derived only from an available V3 verdict:

| `supportKind` | line |
|---|---|
| `supported` | "Not contradicted. The cited evidence supports this claim." |
| `unsupported` | "Not contradicted, but not established either — the cited evidence does not support this claim." |
| `contradicted` | "Contradicted — the cited evidence challenges this claim." |
| `insufficient` | "Undetermined — there is not enough evidence to support or contradict this claim." |
| V3 unavailable | `UnavailableState` with the exact reason |

- **Unsupported ≠ contradicted**: different `supportKind`, different statement,
  different step-05 line. They share the red colour token but colour never
  separates them — the sentence does.
- **Unavailable ≠ failure / zero / unsupported**: every unavailable path renders
  Phase 1's `UnavailableState` with the verbatim projection reason
  (e.g. *"Semantic grounding was not captured for this historical artifact."*),
  never a red badge, never an empty section.
- The graph is **not** flooded red on a contradiction — the contradiction stays
  inspectable in the ledger; the `evidence-graph-policy-block-color` regression
  (a policy block must carry the `failed` role, never the gold `human` role)
  still passes.

---

## 9. Policy / safety

`describeCurrentPolicy` / `describeHistoricalDecision` — a **separate decision
gate**, not another grounding score:

- Rendered as ledger step **06 Remediation safety gate**, only for the
  gating fields (`root_cause_component`, `failure_mechanism`).
- Carries a standing note: *"The remediation policy is a separate decision gate.
  It can consume the grounding verdicts above, but it is not itself a structural
  or semantic grounding result."*
- **Historical safety decision** and **Current policy evaluation** stay
  distinct `Maybe`s. For REAL-INC-001…005 the historical decision is always
  `unavailable` (V3 was never live in the remediation loop) — shown with its
  exact reason.
- A deterministic block → headline **Blocked**, role `failed` (red).
  Not blocked → **Not blocked**, role `supported` (emerald). Never the gold
  `human` role — a machine policy decision is not an approval boundary.
- The `current policy evaluation` mirrors the backend
  `semantic_grounding_remediation_block_reason` (`nodes.py:510–538`)
  deterministically; the reason string is passed through verbatim.

---

## 10. Selection + deep links

- `?view=evidence-graph&claim=<field>` ownership unchanged —
  `use-evidence-graph-url-state.ts` still hydrates URL→store once per incident,
  then store→URL. `selectClaim` / `selectEvidence` / `selectRecord` remain pure
  id-only Zustand UI state.
- Stale-claim self-heal unchanged: `EvidenceGraphView` clears a
  `selectedClaimField` that names no real claim; the URL hook then strips
  `?claim=`.
- Selection precedence (inherited from Phase 2, not changed): when a claim is
  selected, the ledger shows that claim's chain; the reverse "Cited by" view
  appears when an evidence node is selected with **no** claim active. Clicking
  an evidence node while a claim is active only highlights the connector and the
  citing-claim chips — it does not replace the claim ledger.
- Historical cursor: at a replay prefix, future claims / evidence / edges /
  tip-only falsification are absent; unavailable stays unavailable; a stale
  selected claim self-heals. Graph layout is recomputed per cursor, never
  persisted across one.
- **`?record=` / `?evidence=` deep links: deliberately NOT added.** They would
  create ambiguous selection ownership against the local-only `selectedRecordId`
  and are not required to make Evidence Graph ↔ Theater navigation work.
  Deferred, as in Phase 2.

---

## 11. Theater Inspector integration

`ReasoningPanel` now takes `isEngineering` and renders the aggregate hypothesis
grounding through `describeAggregateStructuralStatus`, which handles both
shapes that reach it — the verbatim showcase `grounding_status` string and the
live short tokens (`ok`, `grounding_invalid`, `generation_failed`,
`skipped_disabled`, `skipped_no_v3_hypothesis`) — producing the same
`{ headline, role }` vocabulary as the Evidence Graph ledger:

```
Structural grounding · V2        Structural grounding · V3 fields
[ Structurally valid ]           [ Structurally valid ]
valid (ARGUS_CAUSAL_GROUNDING…)  valid (ARGUS_CAUSAL_GROUNDING…)   ← Engineering only
```

Phase 2's `[&_[role=status]]` full-width/wrap workaround in
`theater-inspector.tsx` is now redundant (the headline is short) but is retained
defensively. No Phase 2 Inspector layout was recomposed.

---

## 12. Story vs Engineering

| | Story | Engineering |
|---|---|---|
| Structural V2 | headline + statement | + verbatim `rawStatus` |
| Semantic V3 | headline + statement + judge reason | + `validatorProvenance` + `reasonCodes` |
| Claim | field + value | + `sourceEventId`, contract version, `uncertainty` |
| Cites | evidence cards | + tool args / retrieved-context detail |
| Policy | headline + reason + note | + `policyName` |
| Inspector grounding | headline | + raw status string |

Both modes render the **identical verdict** — Engineering only adds detail, it
never hides or softens a result. (Locked by
`evidence-graph-view.test.tsx` "Story and Engineering render the identical
Unsupported verdict".)

---

## 13. Desktop / tablet / mobile

| Width | Treatment |
|---|---|
| **1440** | 3-zone grid `240 / 1fr / 380`; ledger `lg:sticky lg:top-4`. |
| **820** | zones stack: claim rail → citation plane → ledger. Evidence rail wraps (`flex-wrap`, no horizontal scroll). Ledger evidence cards `grid-cols-1`. |
| **390 × 844** | same stack; the ledger's `01…06` sequence IS the mobile proof stepper (claim → cites → structural → semantic → contradiction → policy). No horizontal rail anywhere; the claim rail is vertical; the evidence rail wraps. Long Engineering identifier strings use `break-words`. |

No dedicated `EvidenceProofStepper` component was needed — the stacked ledger
already delivers the required mobile hierarchy without horizontal panning.

*(Screenshots — §17.)*

---

## 14. Accessibility

- Claim rail: `<ul aria-label="Causal claims">` → `<button aria-pressed>`;
  accessible name carries field + value + V2/V3 headlines + `sr-only`
  "Cites: <ids>".
- Evidence rail: `<ul aria-label="Cited evidence">` → `<button aria-pressed>`.
- SVG connector layer is `aria-hidden="true"` — every relationship it draws is
  also stated in text (anchor "cites N records", ledger "Cites (n)" + meaning
  sentence, `sr-only` per claim, `EvidenceDetailPanel` "Cited by (n)").
- Ledger: one `<section aria-label=…>` per step; `<h4>` headings; DOM reading
  order = proof order.
- No color-only verdict anywhere — every badge has a text label, every verdict
  a full sentence, every gap an `UnavailableState` with words.
- 200 % zoom → single-column stack, no horizontal scroll.

---

## 15. Reduced motion

`DrawEvidenceConnection` sets `initial={shouldReduceMotion ? "visible" :
"hidden"}` via the hydration-safe `useReducedMotionSafe()` — the connector's
final geometry renders immediately, the draw transition is simply skipped. No
other Evidence Graph motion. (Locked by `evidence-graph-view.test.tsx` "respects
reduced motion" + `e2e/reduced-motion.spec.ts`.)

---

## 16. Performance

No WebGL, no canvas, no force simulation, no continuous RAF. SVG connector
geometry recomputes only on `selectedClaimField` / `graph.claims.length` /
`graph.evidence.length` / viewport-resize change — the measured-ref architecture
from Phase 2. The connector first-reveal is a single 220 ms `pathLength`
transition; re-selection is `micro`.

---

## 17. Screenshots

Captured by `e2e/phase3-capture.spec.ts` into
`docs/frontend-revamp/phase3-screenshots/` (every capture first asserts
`scrollWidth <= clientWidth`). Phase 2 screenshots under `phase2-screenshots/`
are untouched.

| File | What it shows |
|---|---|
| `desktop-1440-evidence-graph-default.png` | 3-zone workspace, no claim selected — empty-prompt ledger |
| `desktop-1440-claim-failure-mechanism-structural-valid-semantic-unsupported-policy-blocked.png` | the canonical REAL-INC-005 case: V2 **Valid** · V3 **Unsupported** · policy **Blocked**, in one ledger |
| `desktop-1440-claim-root-cause-component-semantic-insufficient.png` | V3 **Insufficient evidence** — distinct from unsupported/contradicted |
| `desktop-1440-evidence-selected-cited-by.png` | evidence node selected → "Cited by" reverse view |
| `desktop-1440-claim-failure-mechanism-engineering.png` | Engineering mode — same verdicts + raw `rawStatus` / `validatorProvenance` |
| `desktop-1440-evidence-graph-historical-cursor.png` | Investigation view scrubbed back, Evidence Graph reads the honest "no claim-level causal hypothesis recorded … at this point" unavailable state |
| `desktop-1440-theater-inspector-grounding-story.png` / `-engineering.png` | Theater Inspector Reasoning panel — `Structural grounding · V2 → Structurally valid` (was the long raw string) |
| `tablet-820-claim-failure-mechanism-grounding-detail-policy.png` / `-root-cause-component-insufficient.png` | 820 stack: claims → citation plane → full ledger, no horizontal scroll |
| `mobile-390-evidence-graph-claim-selection.png` | 390 — claim rail + citation plane, no horizontal rail |
| `mobile-390-claim-failure-mechanism-full-proof-stepper.png` | 390 — the stacked ledger IS the proof stepper: claim → cites → structural → semantic → contradiction → policy |
| `mobile-390-evidence-selected.png` | 390 — evidence selected |

### Refinement pass A → B

- **Pass A** exposed one defect: on desktop the centre citation-plane box
  stretched to the grounding ledger's full height (grid `align-items: stretch`),
  leaving a large empty bordered area. Tablet/mobile (single-column) and the
  Inspector were clean.
- **Fix**: `lg:items-start` on the workspace grid so each zone sizes to its own
  content.
- **Pass B** re-capture: the plane now wraps its anchor card + evidence rail;
  no empty box; all viewports still overflow-free.

---

## 18. Tests

| Check | Command | Result |
|---|---|---|
| Typecheck | `pnpm typecheck` (`tsc --noEmit`) | **PASS** |
| Lint | `pnpm lint` (`eslint`) | **PASS** — 0 errors, 1 pre-existing non-blocking warning (`components/motion/primitives.tsx:146 '_active'`) |
| Unit — full | `pnpm test` (`vitest run`) | **55 files / 442 tests PASS** (baseline 54 / 422 + `grounding-presentation.test.ts` = 1 file / 20 tests) |
| Temporal integrity | (in the full run) | **8 / 8 PASS** |
| Playwright — release set | `playwright test evidence-graph reduced-motion responsive theater homepage lab` | **49 / 49 PASS** (2.7m; desktop + tablet + mobile) |
| Playwright — supplemental | `playwright test architecture-engineering backend-health incidents-corpus investigate live-investigation phase2-capture responsive-4k` | **50 / 50 PASS** (3.5m) |
| Production build | `pnpm build` | **PASS** (compiled 42s, typecheck 69s, 10/10 static pages, no warnings) |
| Whitespace | `git diff --check` | **clean** (only informational LF→CRLF notices) |
| Post-gate re-verify | `vitest` evidence-graph + adapter (4 files) after the `lg:items-start` refinement | **36 / 36 PASS** |
| Post-gate re-verify | `playwright` evidence-graph + reduced-motion + theater (7) | **7 / 7 PASS** |
| Screenshot capture | `playwright test e2e/phase3-capture.spec.ts --project=desktop` | **6 / 6 tests PASS** — 11 PNGs, each overflow-checked |

New tests: `tests/grounding-presentation.test.ts` (adapter — citation ≠ support,
V2 ≠ V3, unsupported ≠ contradicted, unavailable exact, policy block = `failed`
never `human`, aggregate-status normalisation).

Tests touched (existing assertions preserved, only new DOM accommodated):
`evidence-graph-view.test.tsx`, `evidence-graph-policy-block-color.test.tsx`,
`evidence-graph-invalid-claim.test.tsx`.

---

## 19. Protected contracts — confirmed unchanged

backend API schema · SSE contract · replay / event schemas ·
`IncidentPresentationProjection` · live/replay prefix semantics · Evidence Graph
persisted `cites`-edge policy · structural-grounding semantics ·
semantic-grounding semantics · policy / remediation semantics ·
`?view=` / `?claim=` URL ownership · React Query ownership · Zustand ownership
boundaries · approval behaviour · recovery behaviour.

No file under `lib/investigation/evidence-graph-projection.ts`,
`*-reducer.ts`, `projection-types.ts`, or any backend path was modified.

---

## 20. Remaining limitations

- Live incidents still cannot show a claim-level graph — the live event stream
  carries no per-assertion `evidence_id` join. The honest unavailable state is
  unchanged from Phase 2.
- V3 semantic data remains REAL-INC-005-only; every other incident's semantic
  ledger step is an exact `unavailable`.
- `?record=` / `?evidence=` deep links deferred (§10).
- The Phase 2 `[&_[role=status]]` inspector wrap-hack is now redundant but left
  in place.

---

## 21. Phase 4 readiness

**READY.**

| Criterion | Status |
|---|---|
| citation visually distinct from support | ✅ connector + meaning sentence vs. V3 badge/statement block |
| V2 distinct from V3 | ✅ separate ledger steps, separate contracts, bracket glyph vs. assessment badge |
| contradiction distinct from unsupported | ✅ separate `supportKind`, separate statements, separate step-05 line |
| unavailable remains exact | ✅ every gap → `UnavailableState` with the verbatim projection reason |
| policy distinct from grounding | ✅ separate step with a standing "not a grounding result" note |
| claim/evidence navigation + `?claim=` deep links | ✅ unchanged, self-heal intact (e2e green) |
| historical cursor truthful | ✅ `temporal-integrity` 8/8 + `theater.spec` future-claim guard green |
| Inspector shares improved vocabulary | ✅ `describeAggregateStructuralStatus` |
| desktop / tablet / mobile intentionally designed | ✅ 3-zone → stacked proof stepper |
| reduced motion complete | ✅ final geometry immediate; connector off `narrative` |
| keyboard accessibility passes | ✅ `aria-pressed` rails, text-equivalent graph, no colour-only verdict |
| full Vitest / Playwright / build | ✅ 442 / 99 / PASS |
| production console clean | ✅ e2e console guards clean across the runs |
| two screenshot refinement passes | ✅ Pass A found the plane-stretch defect, Pass B fixed + re-reviewed |
| no graph policy / reducer / projection / backend / approval semantics changed | ✅ diff is 6 presentation files + 1 new adapter + 1 new test |
