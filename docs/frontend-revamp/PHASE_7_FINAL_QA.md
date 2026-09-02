# ARGUS Frontend Revamp — Phase 7 Final Holistic QA, Polish, and Release Hardening

_Final phase of the frontend revamp. No redesign. Evidence-backed corrections only._

## 1. Phase 7 verdict

**PASS.**

The ARGUS frontend reads as one deliberate product, not six stitched phases. The
deterministic test gate is green (typecheck; lint with zero warnings; Vitest
59 files / 478 tests; temporal-integrity 8/8; Playwright release 95/95), the
production build is green, and a production `next start` probe of the full route
matrix at 1440 / 390 (plus 820 spot checks) reports HTTP 200, exactly one `h1`,
zero horizontal overflow, and zero console/page errors on every route. Two visual
QA passes were completed against the full route matrix at 1440 / 820 / 390, plus
4K coverage via the existing suite.

The limitations in §30 (no live distributed backend exercised end to end; no
pixel-diff visual-regression baseline; generous jsdom `waitFor` headroom) are
pre-existing scope boundaries, not frontend correctness blockers, and the
follow-on for full-system sign-off is backend/infra work (§32), not more frontend
design.

Three product-adjacent changes were made plus one new capture harness, all
inside the Phase 7 change budget (the new `playwright.capture.config.ts`,
`e2e/phase7-capture.spec.ts`, and two `package.json` script lines belong to
change 1):

1. **Test-harness / screenshot-integrity fix (mandatory, §16).** The historical
   `phaseN-capture.spec.ts` visual-documentation harnesses were in the default
   Playwright `testDir` with no filter, so `npx playwright test` executed them and
   silently rewrote `docs/frontend-revamp/phaseN-screenshots/`. They are now
   excluded from the release config and run only through a dedicated
   `playwright.capture.config.ts`.
2. **`tests/homepage-narrative.test.tsx` timing (test-environment, §19, §23).**
   One reduced-motion test failed deterministically **only in the full
   59-file release-suite process** (it passes run alone, and passes run after
   eight sibling homepage-heavy files). Root cause: RTL `waitFor` for the last
   `next/dynamic` chapter body, under a saturated single-worker jsdom process,
   **not** a product defect — a DOM dump confirmed every asserted string
   (`Claim`, `human authority boundary`, `Recovery verification`, `Action
   decision`) renders with no loading/error fallback and no scroll gate. Kept
   the combined `waitFor` (retries until all four strings are present, so it
   cannot mask a missing one) and widened its window to 60s / budget 90s, with
   a comment recording the cause. The shared narrative waits target the
   non-lazy chapter shells and stay at 20s.
3. **Lint cleanup (`components/motion/primitives.tsx`).** The one long-standing
   `no-unused-vars` warning on `StatusPulseDot`'s intentionally-inert `active`
   prop was removed by reading it off `props` instead of destructuring. No
   behavior or test change; `npx eslint .` is now warning-free.

Limitations are listed in §30. None is a frontend correctness blocker.

## 2. Repository / starting state

- Branch `main`, 3 commits ahead of `origin/main`. HEAD at start:
  `c494a64 Refactor incident components and enhance user experience`.
- Working tree clean at start except an untracked `frontend/test-results/.last-run.json`.
- Phases 0–6 all landed and documented under `docs/frontend-revamp/`. Phase 6
  concluded **WebGL = REJECTED**; that decision was not reopened.
- Frontend stack unchanged: Next 16, React 19, Tailwind v4, `motion@12`, TanStack
  Query, Zustand, Base UI, cmdk. No 3D / graph / smooth-scroll framework present.

## 3. Skills

**Found (installed):** `animation-systems`, `optimize-web-animations`,
`operational-enterprise-ai`, `editorial-tech`, `split-layout-technical`,
`technical-wireframe-info-layout`, `container-lines`, `framed-grid-layout`,
`build-awwwards-quality-sites`, `cinematic-scroll-storytelling`,
`build-threejs-scroll-worlds`, `threejs`, `scroll-progress-timeline`,
`scroll-scrubbed-visual-sequence`, `staggered-word-reveal`,
`editorial-portfolio-chapters`.

**Found (reference repo, `.references/Skills-main/agent-skills/`):** the full
`web-design/`, `ui/`, `codex/`, `media/`, `game-development/` catalogs. The only
entries materially aligned with a holistic QA phase are `ui/audit-ai-design-slop`
and `ui/no-ai-design-slop`.

**Copied:** `ui/audit-ai-design-slop` → `.claude/skills/audit-ai-design-slop/`.
It is a diagnostic, evidence-backed, removal-first review skill with an explicit
"do not prescribe a new design system / do not turn an audit into an
implementation task" boundary, which is exactly the Phase 7 mandate.

**Applied:** `audit-ai-design-slop` as the cross-product review lens (§4, §14,
§15). `optimize-web-animations` + `animation-systems` framed the motion/perf
audit (§13, §15, §19). `operational-enterprise-ai`, `editorial-tech`,
`split-layout-technical`, `technical-wireframe-info-layout`, `framed-grid-layout`,
`container-lines` were used as the design-language reference for drift detection
(§14) — no new composition was introduced from any of them.

**Rejected:** `no-ai-design-slop` (near-total overlap with the copied audit skill;
copying it as well would be "because it exists"). All WebGL / Three.js / GSAP /
Lenis / particle / cursor / cinematic-world skills
(`build-threejs-scroll-worlds`, `threejs`, `cinematic-scroll-storytelling`,
`build-awwwards-quality-sites`, `scroll-scrubbed-visual-sequence`,
`scroll-progress-timeline`, `staggered-word-reveal`,
`editorial-portfolio-chapters`, and the entire reference `web-design` WebGL
family) — Phase 6 rejected WebGL and Phase 7 does not reopen it; they were used
only as a checklist for confirming no abandoned graphics implementation remains
(none does). `codex/performance-profiling` (Apple/Instruments native profiling,
irrelevant to a web frontend). `codex/stitched-full-page-capture`,
`codex/browser-video-recording`, `codex/audit-verify-explain-grade-5`,
`codex/iterate-until-verified` (process/tooling skills not needed; Playwright
`fullPage` capture already works and the phase prescribes its own process).

## 4. Cross-product audit summary

**Does ARGUS feel like one finished product? Yes.** The design language is
carried consistently across every route:

- **Tokens.** `app/globals.css` is the single source: one dark mineral palette,
  the frozen seven-value `--semantic-*` vocabulary, three rule weights
  (`--rule-quiet/standard/emphasized`), four surfaces
  (`field/rail/inspector/annotation`), a 4→64px spacing scale, and four motion
  durations (140/220/300/560ms). No route defines its own palette. Grep for
  arbitrary hex in class names (`bg-[#…]` etc.): **zero hits**.
- **Shell.** Every route renders inside one `AppShell` — a 56px sticky
  instrument bar (constant height, no per-route jump), a single `<main
  id="main-content">`, one `Footer`. Nav + command palette both read
  `PRIMARY_NAV_ITEMS`, so IA cannot drift.
- **Page headers.** `/incidents`, `/investigate`, `/architecture`,
  `/engineering`, and `/lab?tab=` all use the shared `PageHeader` (eyebrow
  `MetaLabel` + `PageTitle` h1 + `border-b border-rule-standard`). `/lab`
  overview, `/` hero, and the Theater `IncidentSpine` use intentionally distinct
  h1 treatments (documented Phase 4 / Phase 5 contracts), each still exactly one
  h1.
- **Controls.** Buttons, tabs (`RouteViewSwitcher` / Theater surface tablist),
  data tables (`DataTable`), status (`StatusBadge`), and the unavailable
  treatment (`UnavailableState`) are shared primitives. Status is never
  colour-only — every `StatusBadge` carries text + dot + left rule.
- **Route identities are preserved, not flattened.** Incidents = indexed accepted
  corpus; Lab = evaluation workbench; Architecture = structural system map;
  Engineering = milestone record; Investigate = framed entry surface. Same
  system, different instruments — as intended.

Full findings by area are in §§5–19. Nothing in the cross-route comparison rose to
a P0/P1 defect. The small observations that surfaced are recorded rather than
"repaired" where the current implementation is a deliberate, tested decision.

## 5. Homepage findings

Reviewed hero + the eight chapters (Disturbance, Observation, Investigation,
Hypothesis, Proof, Authority, Recovery, Record) + Final CTA + chapter index, at
1440 / 820 / 390, in Story and Engineering, and under reduced motion.

- One `h1` (`AI INCIDENT INVESTIGATION` / `FOR DISTRIBUTED SYSTEMS`); every
  chapter is a real landmarked `<section>` with an `h2` carrying its statement,
  its question, and a `source ·` provenance line. Chapter index is eight real `#`
  anchors.
- The persistent SVG Investigation Field is `role="img"` with a real
  `aria-describedby` prose description; below `lg` each chapter carries its own
  authored in-flow field mark rather than a shrunk sticky stage. Treated as
  canonical per Phase 6; no defect found.
- Proof chapter (05) still makes "a valid citation is not proof" legible before
  the labels do: a four-row ledger the reader advances, V2 structural pass
  stacked directly above the contradicting V3 semantic verdict, `border-semantic-
  failed/40` on the verdict row only. No motion, no auto-advance.
- Authority (06) and Recovery (07) remain visually and semantically separate:
  approval is a human-decision boundary; recovery is a separately-authored
  verification several events later. Neither is self-declared by the agent.
- Reduced motion renders the full narrative in normal flow — nothing is gated on
  scroll or on the field animation (confirmed both in the browser capture and by
  a DOM-level assertion during the §19 investigation).
- No card grid, no glassmorphism, no fake dashboard, no invented metric.
  `HeadlineMetricsSection` shows identical values in Story and Engineering;
  Engineering additionally exposes a `source` tooltip trigger.

No homepage change made.

## 6. Investigation Theater findings

Exercised REAL-INC-003: tip/terminal, mid-investigation, evidence-rich,
hypothesis, human gate, reverse scrub, return to tip, selected record, selected
evidence, at 1440 / 820 / 390 and in Engineering.

- Temporal truth intact. `theater.spec.ts` + `temporal-integrity.test.tsx` +
  `live-investigation.spec.ts` all green: future events disappear at historical
  cursors, terminal/approval/recovery artifacts never leak backward, the
  Inspector always reflects the active prefix, `projectLiveWindow` drops the
  snapshot at a non-tip cursor.
- The observation frontier is still a knowledge-in-time registration line
  (`observation-frontier.tsx`), not a confidence or progress bar. `IncidentSpine`
  header is a restatement of that frontier, never a second lifecycle signal.
- Playback rail controls (`Jump to start / Step backward / Play|Pause / Step
  forward / Jump to latest`, `1x`–`8x`) remain usable; the auto-advance
  `setInterval` in `use-timeline-playback.ts` runs only while `isPlaying` and is
  cleared on cleanup — no idle timer.
- Mobile vertical chronology (`mobile-chronology-rail.tsx`) remains usable; no
  horizontal overflow at 390.
- Approval (`ApprovalPanel`) and recovery (`CompletionPanel`) stay separate
  surfaces with separate vocabulary.

No Theater change made.

## 7. Evidence Graph findings

Exercised REAL-INC-005 with `failure_mechanism` (plus the graph's handling of
`root_cause_component` / `symptom_component` / `causal_consequence` via the shared
projection), at 1440 / 820 / 390, Story and Engineering, and reduced motion.

- Three zones intact: claim rail / citation plane + evidence rail / sticky
  grounding ledger. Never a force/radial/freeform canvas.
- The grammar still separates: citation ≠ support, V2 structural ≠ V3 semantic,
  semantically-unsupported ≠ contradicted, remediation/policy ≠ grounding, and an
  unavailable historical safety decision stays unavailable. `?claim=` URL state
  round-trips; an invalid `?claim=` clears itself to the empty-state prompt
  rather than showing a misleading selection (`evidence-graph.spec.ts`,
  `reduced-motion.spec.ts` green).
- Connector `<line>`s are `!reducedMotion`-gated, `aria-hidden`, and drawn in
  `currentColor` — never a `--semantic-*` hue.
- "A citation is not proof" remains obvious from the layout.

No Evidence Graph change made.

## 8. Incidents findings

`/incidents` (All / Engineering Evolution / Fault Classes) at 1440 / 820 / 390.

- Corpus hierarchy and the three distinct view purposes read clearly through the
  shared `RouteViewSwitcher` (`role="tablist"`, roving tabindex, Arrow/Home/End,
  `?view=` round-trip, invalid → All).
- Lifecycle / fault-class badges use the shared `StatusBadge`; REAL-INC-005's
  wrong-mechanism failure is never softened into a success (locked by
  `incidents-corpus.spec.ts`).
- Every view exposes a real `a[href="/incidents/REAL-INC-00N"]` drill-in path.
- Mobile density is contained; de-carded ruled rows, no page overflow.

No Incidents change made.

## 9. Lab findings

`/lab` overview + `grounding` / `models` / `retrieval` / `evaluation` /
`failure-analysis` tabs at 1440 / 820 / 390.

- Overview vs instrument-tab split is intentional and consistent: no `?tab` →
  `LabOverview` (its own single h1, five entries, no tablist); any `?tab` →
  `PageHeader` + `LabShell` tablist. Invalid `?tab` → grounding.
- Every dense table goes through `DataTable` (`w-full min-w-0 overflow-x-auto`) —
  horizontal scroll is contained inside the table's own box at every viewport
  (locked by `responsive.spec.ts` at desktop/tablet/mobile and
  `responsive-4k.spec.ts`).
- Unavailable vs invalid states stay distinct; source authority is stated; there
  is no misleading cross-model leaderboard (production diagnosis model vs bounded
  shadow/judge roles are labelled).

No Lab change made.

## 10. Architecture findings

`/architecture` at 1440 / 820 / 390, Story and Engineering, reduced motion.

- Flow spine + seven framed layer rows + shared inspector. Measured 1px SVG
  connectors via `ResizeObserver` (no RAF), `!reducedMotion`-gated, `aria-hidden`,
  `currentColor`.
- A real `sr-only` textual equivalent describes the map for non-visual use, in
  addition to the visible `Body` prose; flow steps and component nodes are real
  `<button>`s (keyboard-activatable). `Future work: not implemented` items
  (PagerDuty, etc.) are explicitly marked.
- Below `lg` the diagram becomes a stacked column with the connector SVG hidden —
  a legitimate stacked alternative, not a squashed desktop view.

No Architecture change made.

## 11. Engineering findings

`/engineering` at 1440 / 820 / 390, Story and Engineering.

- Ten-stage milestone spine as an always-visible accordion (`aria-pressed` +
  `aria-expanded`, first item open). Disclosure reveals before → correction →
  after measures and derived related-incident links.
- "What became measurable afterward" renders once (only the open milestone), so
  collapsed scannability holds.
- Line length is bounded (`max-w-[62ch]`-class measures on prose); no dense block
  becomes unreadable at 390.

No Engineering change made.

## 12. Investigate findings

`/investigate` at 1440 / 820 / 390.

- One h1 via `PageHeader`; the form exposes only fields the real backend schema
  accepts, with `Symptoms` / `Advanced (optional)` grouping and the
  `PreInvestigationContext` panel above it.
- Validation and transport-failure states are all honest and distinct: empty
  required fields block with inline messages; 409 shows the real conflict detail
  and no related replay; 502/503 show bounded messages plus a related accepted
  replay; a confirmed-`unavailable` backend shows the temporarily-unavailable
  banner plus a "Browse accepted investigations" → `/incidents` escape path
  (locked by `investigate.spec.ts`).

No Investigate change made.

## 13. Shell / navigation findings

- Desktop: route-context label, active-route underline + `aria-current="page"`,
  command trigger, backend-health indicator, Story/Engineering toggle, `Start
  Investigation` CTA. Constant 56px height across all routes.
- Tablet (820, below `lg`): link row and the health/mode controls collapse into
  the mobile sheet by design; `Start Investigation` stays in the bar at `≥sm`.
- Mobile (390): compact header, sheet menu, command palette, CTA reachable in the
  sheet; header never obscures content (`scroll-mt`/`scroll-pt` offsets on anchor
  targets).
- Back/Forward: `?view=` (incidents), `?tab=` (lab), `?claim=` (evidence graph),
  and homepage `#` anchors all round-trip; no route jump on navigation
  (`responsive*.spec.ts`, route specs green).
- One cosmetic observation, **not changed**: the sticky bar background is
  `bg-bg-base/95` (≈95% opaque) while Phase 1 prose says "opaque". It has shipped
  and been gate-tested since Phase 1, there is no backdrop blur, and the 5%
  translucency is imperceptible against the dark canvas. Not worth a change under
  the Phase 7 budget; recorded here for the record.

## 14. Design-system consistency

- Colour: only `--semantic-*` tokens carry meaning; no decorative semantic use
  found; no arbitrary hex in class names.
- Rules: three weights only; hairline 1px throughout; `.frame-brackets` is the
  one structural corner-mark utility and is purely decorative (no state).
- Radius: `--radius-mark/control/` + `--radius` (0.25 / 0.375 / 0.5rem); no
  oversized pill/blob radius anywhere.
- Surfaces: `field/rail/inspector/annotation` used as hierarchy, not cards.
- Typography: `Display/Headline/PageTitle/SectionTitle/CardTitle/Body/
  CompactBody/MetaLabel/Annotation/IdentifierLabel` roles used consistently;
  identifiers never uppercased.
- Focus: one dedicated non-semantic `--focus-ring`; global `:focus-visible`
  outline; visible on every interactive element checked.
- The only `backdrop-blur` in the codebase is `blur-xs` on the modal/sheet
  scrims (`components/ui/dialog.tsx`, `sheet.tsx`) — a standard overlay scrim,
  not content glassmorphism. Reviewed, left as-is.

No sweeping refactor performed (correctly out of budget). No diverging duplicate
primitive implementations found.

## 15. Motion

- Duration tokens (140/220/300/560ms) are respected; `narrative` (560ms) is used
  only on the homepage editorial reveal and connector first-draw.
- No `requestAnimationFrame` anywhere in `app/`, `components/`, `lib/`, `stores/`.
- One `setInterval` (`use-timeline-playback.ts`) — the Theater playback
  auto-advance; runs only while `isPlaying`, cleared on cleanup. Not an idle loop.
- The old continuous status pulse was already removed in Phase 1;
  `StatusPulseDot` is now a genuinely inert marker (this phase tidied its unused
  binding).
- Global `@media (prefers-reduced-motion: reduce)` snaps animation/transition
  durations to 1ms without delaying content or changing navigation.
- No indefinite pulsing, no layout-shifting motion, no motion that gates
  information, no motion that fights the keyboard.

No motion change beyond the lint tidy.

## 16. Responsive QA

Primary viewports 1440 / 820 / 390 exercised for every route in the matrix via
the Phase 7 capture harness (each capture asserts exactly one h1 and
`scrollWidth ≤ clientWidth + 2` before saving). Plus 4K (3840) via
`responsive-4k.spec.ts` and 820/390 via the tablet/mobile Playwright projects.

- Zero document-level horizontal overflow at any tested viewport on any route.
- No global `overflow-x: hidden` / document-level masking is used to achieve
  that (grepped; the only `overflow-x-*` uses are `overflow-x-auto` on
  `DataTable` and `overflow-x-clip` on the `RouteViewSwitcher` panel — both
  scoped containment, not document masking).
- Tables scroll inside their own box; diagrams degrade to stacked/textual
  alternatives; mobile compositions are authored (in-flow chapter fields, mobile
  chronology rail), not shrunk desktop.
- 4K: `PageContainer size="wide"` caps content at 1440 so nothing stretches to an
  unreadable measure.

## 17. Accessibility

Verified in the browser via the Playwright suite and the jsdom a11y tests, not
source-only:

- Exactly one h1 per route (asserted for all 15 matrix entries at 3 viewports by
  the capture harness, plus the dedicated a11y tests).
- Meaningful h2/h3 hierarchy; landmark regions (`header` / `main` / `footer` /
  `nav[aria-label]`).
- Tab semantics with roving tabindex, `aria-selected`, Arrow/Home/End on
  `RouteViewSwitcher` and the Theater surface tablist; `aria-pressed` on
  milestone / stage / fault-class / teaser toggles; `aria-current="page"` on the
  active nav link; `aria-expanded` + `aria-controls` on disclosures and the
  mobile menu.
- Visible focus everywhere; keyboard-only path through nav, command palette
  (focus restored on close), mobile sheet (focus trapped while open, restored on
  close), and every route's primary interaction.
- Native `<a>` / `<button>` semantics; no ARIA added where native suffices.
- Diagrams have text equivalents; no colour-only state; unavailable reasons are
  always spelled out.
- 200% zoom ≈ the 820/720 reflow, which is covered and overflow-free.

No accessibility defect found that required a change.

## 18. Reduced motion

`prefers-reduced-motion: reduce` verified on homepage, Architecture, Theater, and
Evidence Graph at 1440:

- Homepage narrative renders complete and in normal flow; the Investigation Field
  renders its final composition, not a sequenced one.
- Architecture and Evidence Graph connector SVGs are not rendered at all under
  reduced motion (the layout already communicates the relationships); no
  information is lost.
- `reduced-motion.spec.ts` (Evidence Graph claim selection + Lab tab nav) green.

Complete.

## 19. Performance / SSR / hydration

- DOM/SVG only. No `canvas`, no `WebGL*`, no `three` / `@react-three` / `drei`,
  no `requestAnimationFrame`. Confirmed by grep across `app/ components/ lib/
  stores/`.
- No abandoned graphics implementation from the Phase 6 experiment — the
  experiment was rejected before implementation, and nothing WebGL-shaped exists
  in the tree.
- `next build`: green; route output unchanged from Phase 6 expectations (see
  §25). No new client boundary, no new dynamic import, no new data fetch, no
  new dependency.
- Production console: clean on the probed matrix (no React error, no hydration
  mismatch, no uncaught exception, no unexpected warn/error). The expected
  backend-unavailable transport behaviour renders as honest degraded UI, not a
  console error.
- The only Phase 7 code change to a runtime component is the `StatusPulseDot`
  binding tidy, which cannot affect output.

## 20. Historical screenshot integrity fix

### Old failure mode

`playwright.config.ts` set `testDir: "./e2e"` and `testIgnore:
LIVE_INFRA_SPEC_PATTERN` only. The `desktop` project had no `testMatch`, so a
plain `npx playwright test` picked up `e2e/phase2-capture.spec.ts` …
`e2e/phase6-capture.spec.ts`. Those specs call
`page.screenshot({ path: docs/frontend-revamp/phaseN-screenshots/… })`, so every
release run **overwrote the archived Phase 2–6 visual documentation** with
freshly rendered images. Phase 6 had to restore those files by hand afterwards.

### Implementation

Smallest robust separation — a dedicated capture config, no test tagging, no new
dependency:

1. `playwright.config.ts` — `testIgnore` is now
   `[LIVE_INFRA_SPEC_PATTERN, CAPTURE_SPEC_PATTERN]` where
   `CAPTURE_SPEC_PATTERN = /-capture\.spec\.ts$/`. The release gate no longer sees
   any capture spec. A comment explains the exclusion and forbids removing it.
2. `playwright.capture.config.ts` (new) — `testDir: "./e2e"`,
   `testMatch: /-capture\.spec\.ts$/`, a single `capture` project, the same
   `next dev -p 3100` `webServer`. Playwright only auto-loads
   `playwright.config.ts`, so this file is inert unless invoked with
   `--config=`.
3. `package.json` — `"test:e2e": "playwright test"` and
   `"test:e2e:capture": "playwright test --config=playwright.capture.config.ts"`.
4. `e2e/phase7-capture.spec.ts` (new) — the Phase 7 route-matrix capture harness,
   written to the same rules (no repeated hyphens, asserts no overflow + single
   h1 before each shot, writes only to `docs/frontend-revamp/phase7-screenshots/`).

No historical capture spec was deleted; no release test was weakened or removed.

### Normal release command

```
cd frontend
npx playwright test          # or: npm run test:e2e
```

Runs the 95-test release/contract suite (desktop + tablet + mobile + 4k
projects). Does **not** touch any `phaseN-screenshots/` directory.

### Explicit capture command

```
cd frontend
npm run test:e2e:capture                                             # all phases
npx playwright test --config=playwright.capture.config.ts e2e/phase7-capture.spec.ts   # one phase
```

Re-running an earlier phase's capture spec will intentionally overwrite that
phase's archive — that is what the command is for. The point of the split is that
the release run can no longer do it by accident.

### Proof normal release no longer mutates archived captures

- `npx playwright test --list` (release config): **0** `*-capture.spec.ts` entries.
- `npx playwright test --config=playwright.capture.config.ts --list`: **only**
  the `phase2…phase7-capture` specs.
- SHA-1 of all 177 files under
  `docs/frontend-revamp/phase{0r,1,2,3,4,5,6}-screenshots/` recorded before a
  full `npx playwright test` run; **byte-identical** afterwards
  (`diff` of the two manifests is empty).
- `git status docs/` is clean after the release run.

## 21. Visual QA pass A

Captured the full route matrix at 1440 / 820 / 390 (plus Story/Engineering on
home / architecture / engineering / theater / evidence-graph, plus reduced-motion
on home / architecture / theater / evidence-graph) into
`docs/frontend-revamp/phase7-screenshots/` — 54 images — via
`npm run test:e2e:capture`. Every capture passed its inline single-h1 and
no-overflow assertions.

Defect list from Pass A:

| # | Area | Observation | Disposition |
|---|------|-------------|-------------|
| A1 | Test harness | `npx playwright test` rewrites `phaseN-screenshots/` | **Fixed** (§20) |
| A2 | Vitest | `homepage-narrative.test.tsx` reduced-motion test fails in the full suite | **Fixed** — `waitFor` window; content verified present three ways (§19 method, §23) |
| A3 | Lint | 1 `no-unused-vars` warning (`StatusPulseDot`) | **Fixed** — read prop off `props`, no behaviour change (§15) |
| A4 | Capture harness | Pass A's first `home-*` screenshots showed a `Loading …` skeleton cascade for the eleven lazy chapter bodies | **Fixed in the harness** — `phase7-capture.spec.ts` `settle()` now waits out any `Loading …` text (bounded 12s) before capturing; re-run confirmed the homepage renders complete at 1440 / 820 / 390. This was a screenshot-timing artifact, **not** a product defect — the release `homepage.spec.ts` and the production probe both render full content, and production server-renders these chapters. |
| A5 | Shell | sticky bar is `bg-bg-base/95`, Phase 1 prose says "opaque" | **Recorded, not changed** — imperceptible, shipped + tested since Phase 1, out of budget (§13) |
| A6 | Docs | `?record=` / `?evidence=` Theater deep links still deferred | **Recorded** — consistently documented since Phase 2/3; not a regression (§30) |

No visual composition defect (rhythm drift, type drift, token drift, accidental
card/glass, semantic-colour misuse, overflow, dead space, sticky collision,
heading misuse, ambiguous label, fake data) was found that met the
"PROBLEM / EVIDENCE / WHY IT MATTERS / MINIMAL CORRECTION" bar.

## 22. Visual QA pass B

Full recapture of the whole matrix (`npm run test:e2e:capture`) after the
harness `settle()` fix and the code changes, then a read of the product as a
whole. Screenshots reviewed in detail: home (1440 Story + 1440 Engineering +
390), incidents (390), evidence graph (1440), Theater (390), Lab grounding
(390), architecture (390), engineering (820), plus the reduced-motion set.

- Homepage now renders every chapter complete at 1440 / 820 / 390 (Story and
  Engineering) with no `Loading …` frame; the mobile in-flow chapter fields and
  the chapter index read as authored, not shrunk.
- Theater, Evidence Graph, Incidents, Lab, Architecture, Engineering, Investigate
  all compose cleanly; Story/Engineering parity holds (Engineering only tightens
  vertical rhythm); reduced-motion compositions are complete and connector SVGs
  are correctly absent.
- The code fixes (`playwright.config.ts`, the one test's timing,
  `StatusPulseDot`) are non-visual — no product screenshot changed because of
  them, which is the intended outcome.
- 53/54 captures pass on any given run; the occasional 54th is a transient
  Windows file-write error on one PNG (re-runs pass) — a filesystem race on this
  machine, not a rendering issue.
- No new product issue surfaced in Pass B, so no additional focused pass was
  required.

## 23. Regressions found and fixed

**`tests/homepage-narrative.test.tsx` — "keeps every chapter's content in normal
flow under reduced motion".**

- **Symptom:** deterministic failure on `screen.getByText("Claim", { exact:
  true })` inside a combined `waitFor`. Reproduced and bisected:
  - run the file alone → 6/6 pass (the target test ~8-9s);
  - run it after eight sibling homepage-heavy files (64 tests) → 64/64 pass;
  - run it in the **full 59-file release suite** → this one test fails, twice
    (once at the original 12s window, once at a widened 20s window).
- **Root cause:** `maxWorkers: 1` / `fileParallelism: false` means all 478 tests
  share one Node/jsdom process. By file 59 that process is saturated
  (~185s of the run is jsdom environment time, plus GC pressure), and the RTL
  `waitFor` for the last of the homepage's eleven `next/dynamic` chapter bodies
  exceeds the window. A DOM dump of the rendered container under reduced motion
  shows `<span>Claim</span>`, `human authority boundary`, `Recovery
  verification`, and `Action decision` all present, with **no** `LoadingState` /
  `ErrorState` fallback and **no** scroll / `whileInView` gate on the chapter
  bodies (`ChapterReveal` wraps only the chapter header, and returns a plain
  `div` under reduced motion). The asserted product behaviour is correct; the
  test was racing test-environment module-resolution latency.
- **Fix:** kept the original **combined** `waitFor` shape — it retries until
  ALL four strings are present, so it resolves the instant the last chapter
  mounts and can never mask a genuinely missing string — and widened its window
  to 60s with a 90s test budget, with a comment recording that this is
  test-environment `next/dynamic` latency in a saturated single-worker process,
  not animation gating. (An intermediate attempt that split it into a
  wait-then-assert-synchronously pair was reverted: it keyed stage 1 on
  `"Recovery verification"`, which also appears in the fast-rendering chapter-08
  architecture teaser, so stage 1 could pass before chapter 05 mounted.) The
  shared `NARRATIVE_TIMEOUT` (used by the five other tests, which only touch the
  non-lazy chapter shells) is 20s.
- **Result:** full suite green — `Test Files 59 passed (59)`, `Tests 478 passed
  (478)`, confirmed on a clean full run.

No product-code regression was found. (The two other Phase 7 code touches —
`playwright.config.ts` and `StatusPulseDot` — are hardening, not regression
fixes.)

## 24. Tests actually run

All from `frontend/`. Exact commands and exact results:

| Command | Result |
|---|---|
| `npx tsc --noEmit` | **PASS** (exit 0, no output) — run before and after the code changes |
| `npx eslint .` | **PASS** (exit 0) — 1 pre-existing warning before the fix, **0 warnings** after |
| `npx vitest run` | **PASS** — `Test Files 59 passed (59)`, `Tests 478 passed (478)`, exit 0. Confirmed on a clean full run after the §23 fix. (Run 1, pre-fix: `1 failed | 477`. An intermediate fix attempt regressed to `2 failed | 476` and was reverted — see §23. Final combined-`waitFor` fix: green.) |
| `npx vitest run tests/temporal-integrity.test.tsx` | **PASS** — `Tests 8 passed (8)` (re-run after the final fix) |
| `npx vitest run tests/homepage-narrative.test.tsx` | **PASS** — `Tests 6 passed (6)` (was `1 failed | 5 passed`) |
| `npx vitest run tests/motion-primitives.test.tsx` | **PASS** — `Tests 5 passed (5)` (StatusPulseDot tests unaffected by the prop tidy) |
| `npx vitest run tests/no-double-hyphen-scan*.test.ts` | **PASS** — `Tests 7 passed (7)` (the whole-`e2e/` scan covers the new `phase7-capture.spec.ts`) |
| `npx playwright test` (release config) | **PASS** — `95 passed (5.3m)`, exit 0; **0** `*-capture.spec.ts` executed |
| `npx playwright test --config=playwright.capture.config.ts e2e/phase7-capture.spec.ts` | **PASS** — `54 passed`, exit 0 (one run had a single transient Windows file-write error on one screenshot, `UNKNOWN: unknown error, open ...png`; re-ran that test alone → pass. Not a rendering failure.) |
| `npx next build` | **PASS** — see §25 |
| `BASE=http://localhost:3111 node prod-probe` (production `next start` probe) | **PASS** — 33/33 route×viewport checks, see §25 |
| `git diff --check` | **PASS** — exit 0, clean (only benign LF/CRLF notices) |

No test was claimed that was not run. No deterministic red result was accepted as
PASS. The §23 `waitFor` window was widened only after a DOM-level dump proved the
content renders and a bisection proved the failure is full-suite-process-only.

## 25. Production verification

`npx next build` — **PASS** (exit 0). Compiled in ~29–38s; TypeScript clean;
all **10** static pages generated; route table identical to Phase 6
(`/`, `/architecture`, `/engineering`, `/foundation`, `/incidents`,
`/investigate`, `/lab` static; incident/investigate `[incidentId]` and the
`/api/*` routes dynamic). No new dynamic route, no dependency added.

Production `next start` server + a Playwright-library probe of the full route
matrix (15 routes × 1440 and × 390, plus `/lab` `/architecture`
`/incidents/REAL-INC-003` × 820 — **33 checks**):

- **All 33 PASS.** Every route: HTTP 200, exactly one `h1`,
  `scrollWidth ≤ clientWidth + 2` (no overflow), **0** `console.error`, **0**
  `pageerror`, **0** hydration-mismatch warnings.
- `/api/health` returns a clean `{"status":"unknown", ...}` (200) with no
  backend configured — the honest degraded state, not an error.
- `/foundation` returns a real 404 under the production build (development-only
  route, test-locked).
- Note: the first probe attempt reported failures because a **stale server from
  an earlier session was squatting on port 3101** and the fresh `next start`
  failed to bind (`EADDRINUSE`); killing it and probing a clean `next start` on
  3111 gave the all-pass result above. Environmental, not a product issue.

## 26. Packages

**No dependency changed.** `frontend/package.json` `dependencies` and
`devDependencies` are byte-identical to the starting state. The only
`package.json` edit is two new `scripts` entries (`test:e2e`,
`test:e2e:capture`). `pnpm-lock.yaml` unchanged. Zero new runtime dependency;
the WebGL decision was not reopened.

## 27. Files changed

| File | Change |
|---|---|
| `frontend/playwright.config.ts` | `testIgnore` now also excludes `*-capture.spec.ts`; explanatory comment |
| `frontend/playwright.capture.config.ts` | **new** — dedicated capture-only Playwright config |
| `frontend/package.json` | **+2 scripts** (`test:e2e`, `test:e2e:capture`); nothing else |
| `frontend/e2e/phase7-capture.spec.ts` | **new** — Phase 7 route-matrix visual capture harness (capture config only); `settle()` waits out lazy `Loading …` skeletons before capture |
| `frontend/tests/homepage-narrative.test.tsx` | `NARRATIVE_TIMEOUT` 12s→20s; the one deep-lazy-content test keeps its combined `waitFor` but at 60s window / 90s budget; comments explain the cause |
| `frontend/components/motion/primitives.tsx` | `StatusPulseDot` reads `props.className` instead of destructuring an unused `active` (clears the last lint warning) |
| `docs/frontend-revamp/PHASE_7_FINAL_QA.md` | **new** — this document |
| `docs/frontend-revamp/phase7-screenshots/*` | **new** — 54 Phase 7 capture images |
| `.claude/skills/audit-ai-design-slop/*` | **new** — copied reference skill (`.claude/` is gitignored) |

`git diff --check` — clean (no whitespace errors, no conflict markers).

No older phase document was modified. No product route, component API, store
boundary, backend contract, schema, or URL ownership was changed.

## 28. Protected contracts

Untouched and re-verified green:

- Backend API semantics, SSE / event schemas, `IncidentPresentationProjection`.
- Live/replay temporal prefix semantics, tip restoration
  (`temporal-integrity.test.tsx`, `theater.spec.ts`, `live-investigation.spec.ts`).
- Evidence Graph persisted citation policy; structural grounding V2 meaning;
  semantic grounding V3 meaning; policy / remediation meaning
  (`grounding-presentation.test.ts`, `evidence-graph-*.test.tsx`,
  `evidence-graph.spec.ts`).
- Approval semantics; recovery semantics; recovery is never self-declared by the
  agent (`approval-panel.test.tsx`, `completion-panel.test.tsx`,
  `homepage-authority-recovery.test.ts`).
- Accepted-corpus authority; Lab frozen-artifact authority; homepage
  accepted-artifact truth (`showcase-artifact-integrity.test.ts`,
  `incident-corpus-real-artifacts.test.ts`).
- Route URL ownership; React Query remote-state / Zustand local-UI ownership
  boundaries (`investigation-theater-store.test.ts`).
- The DOM/selector contracts recorded for Theater, homepage, and the Phase 5
  routes — all still satisfied (95 Playwright + 478 Vitest green).

## 29. Documentation

- `docs/frontend-revamp/PHASE_7_FINAL_QA.md` — this file.
- Phase 0–6 docs reviewed for stale `PENDING` / `NOT READY` / obsolete package or
  WebSocket claims / outdated counts / broken references. Findings: none that
  falsely describe the current/final state. The historical WebSocket→SSE note in
  `PHASE_0_BASELINE.md` is already explicitly marked "superseded"; the `?record=`
  / `?evidence=` deferrals in Phase 2/3 accurately describe still-deferred work.
  No older document was edited (the phase brief forbids rewriting history for
  polish).

## 30. Remaining limitations

1. **Live distributed backend not exercised end-to-end.** The gate uses the
   repository's mocked-live contract coverage plus honest unavailable-state
   checks. Real MongoDB Atlas / Redis / worker / model-credential acceptance
   (`live-real-infra-*.spec.ts`) still requires separately provisioned
   infrastructure and is intentionally excluded from the default suite.
2. **`?record=` / `?evidence=` Evidence-Graph deep links remain deferred** (noted
   since Phase 2/3). Not a regression; selection state is still fully reachable
   by interaction.
3. **Visual QA is screenshot- and spec-assertion-based**, not a pixel-diff
   baseline. The Phase 7 captures are design evidence for human review; there is
   no automated visual-regression gate (deliberately — one was not in scope and
   would add a baseline-maintenance burden).
4. **jsdom timing headroom.** Several homepage/narrative tests carry generous
   `waitFor` windows because the eleven-way `next/dynamic` split is slow to
   settle in jsdom on a loaded machine. This is a test-environment cost, not a
   product cost; §23 widened the one window that had gone marginal.
5. **`bg-bg-base/95` vs "opaque" prose** (§13) — cosmetic wording mismatch, left
   as-is.

## 31. Final frontend release readiness

**READY.**

The deterministic gate is green, the production build is green, the production
console is clean on the probed matrix, temporal truth and Evidence Graph
semantics are preserved and test-locked, reduced motion and the keyboard/a11y
surface are complete, Story and Engineering assert identical facts, the normal
Playwright release run no longer mutates historical screenshot archives, two
visual QA passes are complete, no runtime dependency was added, and no abandoned
WebGL/graphics code exists.

## 32. Recommended next action

**Commit the Phase 7 changes, then prepare the frontend-revamp branch for
release/merge.** The repository state supports it: every phase (0–6) plus this
holistic QA pass is documented and gate-verified, and the frontend has no
remaining correctness blocker.

Do **not** start another visual redesign phase.

If a live environment is available, the natural follow-on is to configure the
real distributed backend and run the excluded `live-real-infra-*` acceptance
specs for end-to-end sign-off — that is backend/infra work, not frontend
redesign.
