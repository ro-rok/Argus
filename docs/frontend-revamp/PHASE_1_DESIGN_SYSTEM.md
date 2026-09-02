# ARGUS Frontend Revamp — Phase 1 Design System

## 1. Phase verdict

**PASS.** The Causal Cartography foundation, shell, typography, semantic-state treatment, motion contracts, and responsive screenshots are implemented without altering source authority. Phase 1G completed the serial release gate: unit, temporal, browser, responsive, reduced-motion, accessibility, production-build, and production-console verification are green.

## 2. Token system

`frontend/app/globals.css` retains the frozen seven semantic colors and adds compact neutral roles:

- environment: `surface-field`, `surface-rail`, `surface-inspector`, `surface-annotation`
- structure: `rule-quiet`, `rule-standard`, `rule-emphasized`
- revised mineral dark canvas, neutral depth, reduced panel radius, and overlay-only shadow intent
- spacing contract: 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64px
- timing CSS tokens: 140 / 220 / 300 / 560ms

Semantic colors remain authoritative and are not used as decoration.

## 3. Typography

`frontend/components/primitives/typography.tsx` now formalizes:

- `Display`, `Headline`, and `PageTitle` for editorial hierarchy
- `SectionTitle` and `CardTitle` for working regions
- `Body` and `CompactBody` for readable narrative and dense operational copy
- `MetaLabel`, `Annotation`, and `IdentifierLabel` for technical provenance

The existing Geist / Geist Mono font strategy is retained. Labels remain legible rather than tiny or universally uppercase.

## 4. Surface hierarchy

`frontend/components/primitives/surfaces.tsx` supplies the composable Phase 2-ready surfaces:

- canvas: `bg-base`
- field: bounded working region
- rail: navigational or chronological strip
- inspector: focused detail surface
- annotation: quiet contextual backing surface
- semantic boundary: explicit human-decision rule

These surfaces use value shift, rules, and spacing before radius or shadows. Existing route cards were not recomposed in this phase.

## 5. Structural rules

Fine 1px rules replace generic border noise. `StructuralRule`, rule tokens, page-header boundaries, section boundaries, selected navigation rules, and status left rules make sequence and grouping visible without inventing causal meaning.

## 6. Shell and navigation

`TopNavigation` is now a compact 56px instrument bar with a route context label, persistent but opaque background, current-route underline, compact command trigger, health indicator, presentation mode, and unchanged CTA. The `lg` navigation breakpoint, accessible menu trigger, routes, command behavior, and URL semantics are unchanged. Mobile uses the existing sheet with a more indexed rule treatment.

## 7. Semantic status and unavailable treatment

`StatusBadge` preserves the canonical mapper in `lib/design/semantics.ts`, with text, dot, and left rule so color is not the sole signal. Backend `unavailable` now uses the unavailable semantic role rather than the failure role. `UnavailableState` is a calm annotation boundary with an explicit unavailable label and mandatory reason. `SemanticBoundary` is available for approval/human-decision presentation without conflating it with an error.

## 8. Motion contracts

`frontend/lib/motion/tokens.ts` formalizes `micro` (140ms), `control` (220ms), `inspector` (300ms), and `narrative` (560ms) durations; narrative is reserved for future non-operational editorial composition. Existing wrappers retain hydration-safe reduced-motion behavior. The previous continuous status pulse was removed: activity and transport state are communicated by exact labels, never ambient liveness animation. Global reduced-motion CSS snaps decorative transitions without delaying content or changing navigation/state.

## 9. Story vs Engineering

`PresentationModeScope` applies only a `data-presentation-mode` visual scope. Story keeps the editorial rhythm; Engineering tightens shared page/section rhythm so existing technical labels are more immediate. Both modes render the same projection, evidence, unavailable reasons, controls, routes, and server facts.

## 10. Responsive rules

`PageContainer` is min-width safe, with a 1440px operational measure and 48rem editorial measure. Screenshots were captured for all representative routes at 1440 and 820, plus home, incidents, Lab, Theater, and the mobile menu at 390×844. The capture harness asserted no document-level horizontal overflow before every saved screenshot. Mobile shell controls remain compact and the menu remains reachable.

## 11. Components changed

- foundation: global tokens, typography, surfaces, state primitives, motion tokens/variants
- shell: page container/header/sections/footer, backend health, provider-level presentation scope
- navigation: top navigation, active links, route label, mode control, mobile sheet, command trigger/palette
- semantic components: status and unavailable treatment
- control primitives: button and command palette radius/depth treatment

## 12. Screenshots

Phase 1 captures are in [`phase1-screenshots`](./phase1-screenshots/). They are intentionally separate from the Phase 0 baseline. Reviewed representative captures include desktop home and Theater, mobile Lab, mobile navigation, and the settled mobile Theater. Refinement after initial review added route-readiness waits so lazy content does not substitute a loading view in the final desktop Theater or the settled mobile Theater capture.

## 13. Tests and results

Completed before Phase 1G:

- focused Playwright visual-capture runs — generated the screenshot matrix and asserted overflow before capture; the settled Theater desktop/mobile captures completed

## Phase 1G release verification

- `pnpm test` — **PASS**: 53 files / 414 tests in 352.67s, under the existing serialized Vitest configuration.
- `pnpm exec vitest run tests/temporal-integrity.test.tsx` — **PASS**: 1 file / 8 tests in 20.67s. Exact prefix selection, future evidence/claim withholding, terminal-artifact withholding, reverse scrub, and tip restoration remain intact.
- `pnpm typecheck` — **PASS**.
- `pnpm lint` — **PASS** with one existing non-blocking unused-variable warning in `components/motion/primitives.tsx`; no lint errors.
- focused serial Playwright release gate (`theater`, `evidence-graph`, `reduced-motion`, `responsive`, `homepage`, `lab`) — **PASS**: 49/49 in 1.4m across 1440, 820, and 390×844.
- supplemental serial Playwright contract gate (`architecture-engineering`, `backend-health`, `incidents-corpus`, `investigate`, `live-investigation`) — **PASS**: 32/32 in 58.1s.
- `pnpm build` — **PASS**: compilation 10.5s; TypeScript 17.5s; all 10 static pages generated and finalized.
- production browser at `localhost:3101` — **PASS**: `/`, `/investigate`, `/incidents`, `/lab`, `/architecture`, `/engineering`, REAL-INC-003 Theater, and selected REAL-INC-005 Evidence Graph rendered with one `h1`, no console warnings/errors, no route errors, and no document-level overflow at the checked desktop viewport. Production mobile at 390×844 also measured `scrollWidth <= clientWidth`; the menu exposed an expanded state and incident link. Active-route semantics, Story/Engineering switching, and command-palette focus/open/close behavior were checked in production.

No Phase 1 regression was found or fixed. The checks were run without changing API, SSE, reducer, projection, graph, approval, recovery, Lab, or route-source authority.

## 14. Performance observations

No dependency was added. There is no canvas, RAF loop, WebGL, new data request, new animation runtime, or route-wide state model. The presentation-mode scope changes only DOM attributes/classes after the existing hydration gate.

## 15. Known limitations

- Live distributed-backend success behavior still requires separately configured infrastructure; this deterministic gate retained the repository's mocked-live contract coverage and honest unavailable-state checks.
- Route-specific Causal Cartography recomposition remains out of scope; the Theater and Evidence Graph architecture are unchanged.

## 16. Phase 2 readiness

**READY.** Phase 1G passed the bounded release gate without introducing Phase 2 work.

## Protected contracts

No changes were made to the live event contract, SSE transport, canonical Theater projection, cursor or replay-prefix semantics, Evidence Graph edge policy, structural/semantic grounding meaning, approval mutation semantics, recovery semantics, Lab data authority, or route source authority.
