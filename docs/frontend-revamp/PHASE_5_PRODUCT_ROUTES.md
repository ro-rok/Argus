# ARGUS Frontend Revamp — Phase 5: Remaining Product Routes

## 1. Verdict

**PASS.** The four remaining major product routes (`/incidents`, `/lab`, `/architecture`,
`/engineering`) and the `/investigate` entry surface now carry the Causal Cartography
language at the Phase 1–4 quality bar, while each keeps an information architecture matched
to its own job: Incidents is an **indexed corpus**, Lab is an **evaluation workbench**,
Architecture is a **layered system map**, Engineering is a **scannable engineering record**,
and Investigate is a **framed entry surface**. Zero new runtime dependencies. No protected
contract changed. The full serialized release gate is green.

The one genuine structural redesign was `/architecture`: it went from a list of
button‑cards to a real DOM/SVG system map (flow spine + seven framed layers + shared
inspector + measured 1px connectors). Everything else was de‑carding, hierarchy, shared
primitives, and one real latent bug fixed (a 390px overflow class and a hydration‑race
`console.error` on the incident‑corpus loading boundary, both pre‑existing).

---

## 2. Skills

### Inspected (already installed, `.claude/skills/`)
`animation-systems`, `operational-enterprise-ai`, `split-layout-technical`,
`technical-wireframe-info-layout`, `editorial-tech`, `container-lines`, plus the Phase 4
cinematic set (`build-awwwards-quality-sites`, `cinematic-scroll-storytelling`,
`scroll-scrubbed-visual-sequence`, `scroll-progress-timeline`, `editorial-portfolio-chapters`,
`staggered-word-reveal`).

### Copied (1)
`framed-grid-layout` → `.claude/skills/framed-grid-layout/` (complete folder incl. `demo/`),
from `.references/Skills-main/agent-skills/web-design/framed-grid-layout`. Reason: L‑shaped
corner brackets, 1px guide borders, strict grid alignment, zero shadow — a non‑decorative
"measured surface" device. `.claude/` is git‑ignored, so this is a local tool only and is
never committed.

### Applied
| Skill | Where | Contribution |
|---|---|---|
| `operational-enterprise-ai` | Incidents, Lab, Investigate | solution/record data model, full state matrix (loading / unavailable / partial), "boundary before conversion", data legibility ahead of atmosphere, 160–220ms control motion |
| `technical-wireframe-info-layout` | Architecture | annotated system view: floating labels + routed connectors + sparse callouts, **DOM/SVG only** (its WebGL recommendation was explicitly rejected) |
| `split-layout-technical` | Architecture, Lab | diagram / detail two‑panel with inset framing, mono metadata rails, one dense panel + one visual |
| `editorial-tech` | Engineering | milestone spine, mono counters, fine rules, restrained accent |
| `animation-systems` | all | micro / selection / tab‑handoff timings; settle immediately under reduced motion |
| `framed-grid-layout` | Architecture layer rows, `frame-brackets` utility | corner brackets + hairline framing |
| `container-lines` | (already used in `globals.css` for the homepage) | not extended to operational routes |

### Rejected
- All Phase 4 cinematic skills — Phase 5 forbids cinematic scroll / chapter choreography on
  operational routes.
- All WebGL / Three.js reference skills — Phase 5 bans WebGL and new runtime packages.
- `number-details` — trivial `01/02/03` markers already hand‑rolled in the flow/spine rails.
- `nested-container-frames` — promotes container‑in‑container cards, the exact anti‑pattern
  Phase 5 calls out.
- `product-proof-saas`, `agency-grid-layout-minimal`, `corner-diagonals` — marketing‑page /
  sci‑fi‑chrome direction; conflicts with the established `--radius` system and operational tone.

---

## 3. Cross-route design strategy

**One system, different instruments.** The remaining product was unified without flattening
route purpose by sharing *structure and grammar*, never a page template:

1. **`RouteViewSwitcher`** (`components/primitives/route-view-switcher.tsx`) — one accessible
   roving‑tabindex tab/view switcher, replacing the two hand‑rolled tablists in
   `IncidentsCorpusShell` and `LabShell`. Underline "instrument" tab style; identical `id`
   shapes (`${prefix}-tab-${id}` / `${prefix}-panel-${id}`) so every existing selector still
   resolves. Routes whose primary interaction is *spatial selection* (the Architecture map,
   the Engineering spine) deliberately do **not** use it.
2. **Token normalization** — operational surfaces migrated off ad‑hoc
   `border-border-subtle` / `bg-surface` cards onto the Phase 1 `rule-quiet/standard/emphasized`
   + `surface-field/rail/inspector/annotation` vocabulary. The dead `border-border-default`
   class (no token) was removed from Architecture and Engineering.
3. **De‑carding** — `rounded-lg border … bg-surface p-4` nesting replaced by rule + spacing +
   surface‑value hierarchy: `divide-y` ruled record rows, `border-l-2 border-rule-*` bounded
   detail blocks, hairline measurements.
4. **Shared primitives** — one `StatMeasure` (hairline "value on a rule", `md`/`sm`) replaced
   3–4 local stat‑tile impls; one `DataTable` + `Th` (with a mandatory `overflow-x-auto` +
   `min-w-0` wrapper) replaced ~8 hand‑written table shells.
5. **Selection colour discipline** — selection uses `--focus-ring` / `surface-selected` /
   a left rule, **never** a semantic hue. This fixed two Visual‑Law‑4 violations
   (`semantic-observation` cyan used for "selected" in Architecture and Engineering).
6. **Corner brackets** (`.frame-brackets` in `globals.css`, adapted from `framed-grid-layout`)
   — used sparingly as the "measured surface" cue on the Architecture layer rows.
7. **Motion** — `control` (220ms) tab handoffs, `inspector` (300ms) detail swaps,
   `micro` hover. No narrative/scroll motion on operational routes.
8. **Cross‑route links** — added only where a 1:1 relationship exists (see §10).

---

## 4. `/incidents` — the ARGUS corpus explorer

**Purpose.** What incidents exist, which fault classes are represented, how each diagnosis
held up, and where to drill in. Source authority unchanged: `showcase/manifest.json`'s
`incident_ids` (the five accepted REAL‑INC‑00x) + each `summary.json` + the two cross‑incident
comparison artifacts + the two accepted falsification reports, all `Maybe`‑gated
(`lib/incidents/corpus.ts`, `use-incident-corpus.ts`).

**Before → after.**
- *Before:* `PageHeader` ("Investigation gallery") **plus** a co‑equal `LiveIncidentsSection`
  header **plus** each view's own `Display` h2 — three competing headers. `AllIncidentsView`
  rendered `<article>` cards with a **nested** `rounded-lg border bg-surface p-4` engineering
  box (card‑in‑card). Old token vocabulary. Bespoke tablist duplicated from Lab. A loud red
  `ErrorState` slab when the (unrelated) live feed could not reach the backend.
- *After:* one `PageHeader` ("Accepted investigation corpus") → a standing
  **`IncidentsCorpusOverview`** (accepted count · fault‑class count · provenance note, all
  hairline `StatMeasure`s derived from the same corpus results the list uses) with the live
  feed folded in as a clearly subordinate, calm `UnavailableState` region → the shared
  `RouteViewSwitcher`. All three views rebuilt as **ruled indexed records** (`<ol>` +
  `divide-y divide-rule-standard`): `NN` index · `REAL-INC-00N` · title · lifecycle + fault
  class badges · generation · a `<dl>` "what ARGUS concluded / semantically supported?" ·
  Engineering‑mode detail in a `border-l-2` bounded block (never a nested card) ·
  "Open investigation →" deep link.

**Final composition.** Corpus header → view switcher (`All Incidents` / `Engineering Evolution`
/ `Fault Classes`, `?view=` URL state, invalid → All) → per‑view `Display` intro + ruled
record list + de‑carded `EngineeringTakeaway`. Engineering Evolution and the failure‑chain
step use a numbered spine with a 1px connector.

**Responsive.** 1440: records span the measure with a two‑column `<dl>`; paragraph text
capped at `max-w-3xl`. 820: `<dl>` still two columns, badges wrap. 390: everything stacks to a
single‑column record list, tab rail wraps to two lines; `scrollWidth ≤ clientWidth`.

---

## 5. `/lab` — a controlled evaluation workbench

**Purpose.** Inspect *what is being compared, on which accepted artifact, which system produced
what, factual vs evaluation, what changed, what is unavailable*. Source authority unchanged:
frozen accepted showcase artifacts only, every figure `Maybe`‑gated
(`lib/lab/{grounding,models,retrieval,evaluation,failure-analysis}.ts`).

**Before → after.**
- *Before:* `LabOverview` (no‑`?tab` entry) and `LabShell` (five dense tabs) read as two
  different visual languages, and the `PageHeader` appeared only in shell mode. Nearly every
  table was wrapped in `rounded-lg border border-border-subtle bg-surface p-4`. `StatTile` /
  table‑head markup was re‑declared per tab. A **pre‑existing latent 390px document overflow**
  (a flex‑column child not shrinking around a `min-width` table).
- *After:* both modes now open with a `PageHeader`‑style header ("ARGUS Lab" eyebrow, title,
  a provenance caption stating "frozen, accepted; unavailable shown honestly"). `LabShell`
  uses the shared `RouteViewSwitcher` with a rail note ("Frozen accepted artifacts · unavailable
  shown honestly"). Every table is now `<DataTable minWidth={…} head={…}>` — one component that
  bakes in the `overflow-x-auto` + `min-w-0` wrapper, `border-collapse`, and the mono‑uppercase
  head — so the responsive contract can't be forgotten one table at a time. Card wrappers
  around tables replaced with `border-l-2 border-rule-standard pl-4` bounded blocks. All local
  stat tiles → `StatMeasure` (`sm`). The evaluation tab's ~14 mini‑cards → a hairline
  measurement sheet. `EngineeringTakeaway` de‑carded to a left‑rule note.
- *Not changed:* `?tab=` ids + invalid→grounding fallback; the "absent vs invalid" distinction
  in `LabEntry`; the overview's five questions + link targets; the one‑h1 / five‑h2 overview
  heading structure; the no‑leaderboard rule; the `EvidenceGraphView` reuse inside the
  Grounding and Failure Analysis tabs.

**Final composition.** Header → tab rail (`RouteViewSwitcher`) → per‑tab: `CardTitle`/`MetaLabel`
section markers, hairline `StatMeasure` grids, `DataTable` comparisons, `border-l-2` bounded
detail, `SourceAuthority` (Engineering mode), `EngineeringTakeaway`.

**Responsive.** The 390 overflow is fixed at two levels: `DataTable`'s wrapper is
`w-full min-w-0 overflow-x-auto`, and the `RouteViewSwitcher` panel is
`min-w-0 overflow-x-clip` (a scoped panel boundary — internal tables still scroll within their
own wrapper; this is not document‑level overflow hiding). Verified `scrollWidth ≤ clientWidth`
at 390 / 820 / 1440 on every tab.

---

## 6. `/architecture` — a system map

**Purpose.** Explain how an alert becomes an evidence‑grounded hypothesis and a human
decision, in the real system. Source authority unchanged: the hand‑authored typed constant
`lib/architecture/system-map.ts` (23 components, 7 sections, 10 flow steps, 5 future‑work
items) — every node cites a real repo path or accepted runtime artifact; only three tools are
real; PagerDuty / Slack / WebSockets / CPU telemetry / auth appear only under future work.

**System‑map model.** Three registered panels in `split-layout-technical` order:
1. **Flow spine** — the ten ordered `ARCHITECTURE_FLOW` steps as a numbered rail with a
   continuous 1px left guide. This is the honest data flow; it reads top‑to‑bottom with no
   interaction. Selecting a step selects its primary component.
2. **Layer map** — the seven architectural layers (`ARCHITECTURE_SECTIONS`: entry &
   orchestration → investigation graph → evidence & retrieval → persistence & delivery →
   human control → grounding & safety → memory) as framed rows with `.frame-brackets`, each
   holding its real component nodes.
3. **Inspector** — one shared `InspectorSurface` for the selected component: story summary
   always; "In the investigation flow" (which numbered steps touch it); and in Engineering
   mode responsibility / implementation path / runtime role / data owned / contract /
   known limitation / evidence paths.

**Semantics.** Selecting a flow step or a component draws **measured** 1px dashed connectors
from the active step to the component nodes that back it (desktop `lg` only, computed once per
selection/resize via one `ResizeObserver`, no animation‑frame loop, `aria-hidden`, fully
removable). Connectors use `currentColor` on a `text-text-secondary` SVG — **not** a semantic
hue. Selection state is `border-l text-primary` + `surface-selected`, never a semantic colour.
A visually‑hidden paragraph plus the real `<ol>` flow spine and `<section>` layer headings are
the textual equivalent of the diagram. No force graph, no animated data flow, no WebGL.
The `FutureWork` block was de‑carded from dashed boxes to a ruled two‑column list; its
"Not implemented" tag now uses the neutral unavailable role text, not a `StatusBadge`.

**Responsive.** 1440: `flow spine | layer map | inspector`, inspector sticky. 820: same three
regions stack; connectors hidden. 390: pure vertical stack (spine → layers → inspector →
future work); relationships conveyed by the ordered spine + the inspector's flow list.
`scrollWidth ≤ clientWidth` at all three.

---

## 7. `/engineering` — the ARGUS engineering record

**Purpose.** How ARGUS evolved: which milestone, what problem, what failure, what decision,
what correction, what became measurable, what remains limited. Source authority unchanged:
the hand‑authored typed constant `lib/engineering/journey.ts` (ten stages M1–M10) from
`docs/progress-notes.md`, `ROADMAP.md`, and the limitations doc.

**Engineering‑record model.** All ten milestones live on one always‑visible vertical spine
(numbered circles + 1px connector). Each is a disclosure (`aria-pressed` + `aria-expanded`,
first open by default) that expands *in place* — not a tab switch to a separate panel — into
its full record: **Problem → Failure observed → Decision → Correction**, then a
**"What became measurable afterward"** grid of `StatMeasure`s with honest before/after
(`previousValue` struck through; **no** "supported" green on neutral topology facts or on a low
baseline / a miss), then a **"Related accepted incidents"** line that links to the Theater
**only for accepted REAL‑INC‑00x ids the milestone's own text or evidence already names**
(derived, never invented), then in Engineering mode the evidence file paths. Collapsed
milestones show the milestone tag, title, and a two‑line problem preview.

**Hierarchy.** One `h1` (the `PageHeader`), the spine as an `<ol>`, milestone titles as
buttons, the expanded record content capped at `max-w-3xl` for a readable measure. A single
footer link points to the system map ("every milestone maps to components you can inspect").

**Responsive.** The spine is single‑column at every width; the outcome grid is
`sm:grid-cols-2` → single column on mobile; long paths use `break-all`.
`scrollWidth ≤ clientWidth` at 1440 / 820 / 390.

---

## 8. `/investigate`

**Changed — light touch only.** The Phase 2 Investigation Theater at `/investigate/[incidentId]`
was **not touched**. The pre‑investigation entry surface got:
- a standing **`PreInvestigationContext`** panel above the form: "What starting requires"
  (service + alert text required; extra detail optional) and "What happens next" (the real
  fixed graph's six user‑visible phases as a numbered list), then a `StructuralRule`, then a
  standing pointer to the accepted corpus.
- the advisory "backend confirmed unavailable" banner restyled from a rounded card to a
  `border-l-2` left‑rule note.

**Not changed:** the request schema and submitted fields, validation, the 409 / 502 / 503
honest‑copy split, the related‑replay eligibility rules, the redirect to
`/investigate/{incidentId}`, and every e2e‑locked string (placeholders, `Symptoms`,
`Advanced (optional)`, `Start investigation`, the two "required" messages, the "Browse
accepted investigations" link → `/incidents`).

---

## 9. Story vs Engineering

Presentation mode remains an inherited *visual density* scope only — same projection, same
facts, same routes, same unavailable reasons in both modes.

- **Story:** clearer explanatory labels, more breathing room, provenance density reduced.
  Architecture and Engineering inspectors show only the plain summary; Lab hides
  `SourceAuthority` and judge reasons.
- **Engineering:** exact ids, source artifact paths, contract/version details, tighter
  spacing (`.argus-section` / `.argus-page-header` / `.argus-chapter` padding via
  `data-presentation-mode="engineering"`). Architecture reveals implementation path / contract
  / evidence; Engineering reveals evidence file paths; Lab reveals every `SourceAuthority`
  footer and validator provenance.

Truth invariant: verified by `e2e/architecture-engineering.spec.ts` ("Engineering mode reveals
implementation paths that Story mode does not") and by an in‑session check that the Engineering
journey reveals `notebooks/01_prototype_agent.ipynb` (and the M8 milestone's forensic report
path) only after the mode toggle, with the related‑incident links present regardless of mode.

---

## 10. Cross-route navigation

Added, materially orienting only:
- **Engineering milestone → accepted incident(s):** a "Related accepted incidents" line on any
  milestone whose own record names a REAL‑INC‑00x id (M8/M9 link REAL‑INC‑001/002/003/005).
- **Engineering → Architecture:** one footer link ("every milestone maps to components you can
  inspect in the system map").
- **Lab evaluation → Lab grounding:** the existing "See the full V2‑vs‑V3 breakdown in
  Grounding →" link is retained.
- **Incidents record → Theater:** the existing per‑record "Open investigation →" deep link is
  retained on every view.
- **Investigate → Incidents:** the standing "Browse the accepted investigation corpus" pointer
  in `PreInvestigationContext`, plus the existing on‑error related‑replay link.

Not added: Lab‑tab‑to‑Theater deep links (the tabs are cross‑incident, not 1:1), Architecture
node → arbitrary route jumps (kept to the inspector), and any homepage/Theater/Evidence‑Graph
change.

---

## 11. Shared primitives

**Added**
- `components/primitives/route-view-switcher.tsx` — accessible tab/view switcher (Incidents, Lab).
- `components/primitives/stat-measure.tsx` — hairline measurement, `md`/`sm`, `tone`,
  `previousValue`.
- `components/primitives/data-table.tsx` — `DataTable` + `Th`; bakes in the
  `overflow-x-auto` + `min-w-0` responsive wrapper and the mono head row.
- `components/incidents/incidents-corpus-overview.tsx` — the standing corpus header.
- `components/theater/pre-investigation-context.tsx` — the `/investigate` entry context.
- `lib/hooks/use-has-mounted.ts` — `useSyncExternalStore`‑based hydration gate (matches
  `useReducedMotionSafe`'s pattern), used to hold the incident‑corpus views on their loading
  state until hydration commits.
- `.frame-brackets` utility in `app/globals.css` — L‑shaped corner brackets as background
  layers.

**Evolved**
- `components/motion/primitives.tsx` — `FadeInNewData` gained an optional `id` passthrough
  (so a disclosure trigger's `aria-controls` can point at the revealed region).
- `components/lab/engineering-takeaway.tsx`, `components/lab/source-authority.tsx` — de‑carded
  / token‑normalized.

**Reused unchanged**
- `PageHeader`, `PageContainer`, `StructuralRule`, `FieldSurface`/`RailSurface`/`InspectorSurface`
  intent, typography primitives, `StatusBadge`, `UnavailableState`, `LifecycleBadge`,
  `EvidenceGraphView` (Phase 3), `usePresentationMode`, `useReducedMotionSafe`.

---

## 12. Packages

**Zero new runtime dependencies.** `package.json` is unchanged. No Three.js / R3F / Drei /
GSAP / Lenis / D3 / graph library / table framework. The Architecture map is plain React +
inline SVG + one `ResizeObserver`. No new dev dependency either.

---

## 13. Responsive verification

`document.documentElement.scrollWidth ≤ clientWidth` (2px sub‑pixel tolerance) asserted before
every Phase 5 screenshot **and** by `e2e/responsive.spec.ts` (desktop 1440 / tablet 820 /
mobile 390 projects):

| Route / view | 1440 | 820 | 390 |
|---|---|---|---|
| `/incidents` All | ✅ | ✅ | ✅ |
| `/incidents` Engineering Evolution | ✅ | — | ✅ |
| `/incidents` Fault Classes | ✅ | ✅ | ✅ |
| `/lab` overview | ✅ | ✅ | ✅ |
| `/lab` grounding (widest tables) | ✅ | ✅ | ✅ (was 431→now ≤392) |
| `/lab` models / retrieval / evaluation / failure‑analysis | ✅ | ✅ | ✅ |
| `/architecture` | ✅ | ✅ | ✅ |
| `/engineering` | ✅ | ✅ | ✅ |
| `/investigate` | ✅ | ✅ | ✅ |

No route merely shrinks its desktop layout: Incidents/Engineering become single‑column record
lists, the Architecture map becomes a vertical stack with connectors dropped, Lab tables
scroll inside their own containers.

---

## 14. Accessibility

- **One `h1`** per route (Incidents/Architecture/Engineering/Investigate via `PageHeader`;
  Lab overview keeps its single `Display as="h1"` + five `h2` section headings per the
  existing contract).
- **Keyboard / semantics:** `RouteViewSwitcher` is full WAI‑ARIA tabs (roving tabindex,
  Arrow/Home/End, `aria-selected`, `aria-controls`/`aria-labelledby`, one rendered
  `role="tabpanel"`). Architecture flow steps and component nodes are native `<button>` with
  `aria-pressed`. Engineering milestones are native `<button>` with `aria-pressed` +
  `aria-expanded` + `aria-controls`. Every deep link is a real `<a>`.
- **Diagram equivalents:** the Architecture SVG connector layer is `aria-hidden`; the flow is
  a real ordered `<ol>` of labelled buttons, each layer a `<section>` with a heading, plus a
  visually‑hidden summary paragraph.
- **Non‑colour status:** `StatusBadge` keeps dot + text + left rule; selection uses rule +
  surface value, not colour alone; "Not implemented" is a text tag.
- **Focus visibility:** every interactive element carries `focus-visible:ring-2
  focus-visible:ring-focus-ring`.
- **200% zoom / mobile order:** capped prose measures and single‑column mobile reflow keep
  content readable; verified in the 390 captures.
- `tests/accessibility.test.tsx` and `tests/homepage-a11y.test.tsx` remain green.

---

## 15. Reduced motion

Every route is fully functional under `prefers-reduced-motion: reduce`:
- `RouteViewSwitcher`'s `SlideWorkspaceChange` collapses to an instant swap.
- `FadeInNewData` (Engineering disclosure, Architecture inspector, Lab overview) renders the
  settled state immediately.
- The Architecture measured connectors are **not drawn** under reduced motion
  (`!reducedMotion && connectors.length > 0`); the relationship remains available from the
  inspector's "In the investigation flow" list and the flow spine — no state, selection, or
  diagram relationship depends on animation.
- Captured at `desktop-1440-reduced-motion-{architecture,engineering,incidents-all,lab-grounding}.png`.

---

## 16. Visual QA

**Screenshot inventory** — `docs/frontend-revamp/phase5-screenshots/` (34 files), generated
by `frontend/e2e/phase5-capture.spec.ts` (documentation/QA only; asserts overflow, then
`fullPage` capture; waits for showcase data to resolve before measuring):

- **1440:** `incidents-all`, `incidents-engineering-evolution`, `incidents-fault-classes`,
  `lab-overview`, `lab-grounding`, `lab-models`, `lab-retrieval`, `lab-evaluation`,
  `lab-failure-analysis`, `architecture`, `architecture-engineering-mode`, `engineering`,
  `engineering-milestone-open`, `investigate`, plus four `reduced-motion-*`.
- **820:** `incidents-all`, `incidents-fault-classes`, `lab-overview`, `lab-models`,
  `lab-grounding`, `architecture`, `engineering`, `investigate`.
- **390:** the same eight.

**Refinement pass A** (screenshots → fixes):
- Engineering expanded record ran full‑width (~1400px line length) → capped at `max-w-3xl`.
- Incidents live‑investigations feed rendered a loud red `ErrorState` on backend‑unreachable
  → switched to the calm `UnavailableState` role (aligns with the Phase 1 "backend unavailable
  ≠ failure" law).
- Architecture measured connectors were painted behind the opaque layer rows → raised to
  `z-20`, dashed, `currentColor` (no semantic hue, no `--` literal); cluttered inline
  per‑node step numbers removed (the inspector's flow list carries that).
- `lab-evaluation` "24scored" (a JSX whitespace artifact) → template literal.
- Discovered and fixed a **pre‑existing latent 390px document overflow** on the Lab tables
  (flex‑column child not shrinking around a `min-width` table): `DataTable` wrapper gained
  `w-full min-w-0`; the `RouteViewSwitcher` panel gained `min-w-0 overflow-x-clip`.

**Refinement pass B** (re‑capture → fixes):
- Discovered a **pre‑existing dev‑mode hydration `console.error`** on the incident‑corpus
  loading boundary (a warm HTTP cache lets `fetch(force-cache)` resolve mid‑hydration, so the
  client's first paint showed loaded content while the server sent the spinner). Fixed with
  the `useHasMounted` gate on `AllIncidentsView` / `EngineeringEvolutionView` /
  `FaultClassesView` / `IncidentsCorpusOverview` — server and first client paint now always
  render the loading state. Re‑verified: `e2e/incidents-corpus.spec.ts` (console‑guarded) and a
  five‑navigation repeated‑load probe show no hydration error; the only remaining console
  entries are the expected `502` from the no‑backend live feed, which `incidents-corpus.spec.ts`
  itself mocks away.
- Engineering‑mode screenshot was capturing Story mode (zustand persists the mode across
  navigations, so a blind switch click toggled it back) → the capture harness now asserts
  `[data-presentation-mode="engineering"]` and re‑clicks until true.
- `engineering-evolution` / `all-incidents` / `fault-classes` step and subtitle prose capped
  at `max-w-3xl` for a consistent readable measure.

Two screenshot‑driven refinement passes complete.

---

## 17. Refinement pass A

See §16 → "Refinement pass A". Net: line‑length caps, calm unavailable state, connector
visibility + colour discipline, one copy bug, and the 390px overflow class fixed at the
`DataTable` / `RouteViewSwitcher` chokepoints.

---

## 18. Refinement pass B

See §16 → "Refinement pass B". Net: the pre‑existing hydration‑race `console.error` eliminated
with a `useSyncExternalStore` mount gate; capture‑harness mode toggle made idempotent;
remaining prose measures capped.

---

## 19. Tests

Run from `frontend/` with the established serialized configuration
(`vitest.config.ts`: `fileParallelism:false`, `maxWorkers:1`; `playwright.config.ts`:
`fullyParallel:false`, `workers:1`). No test was weakened; parallelism was not restored.

| Gate | Command | Result |
|---|---|---|
| Typecheck | `npx tsc --noEmit` | **PASS** |
| Lint | `npx eslint .` | **PASS** — 0 errors, 1 pre‑existing warning (`_active` unused in `motion/primitives.tsx`, unchanged since Phase 1) |
| Unit | `npx vitest run` | **PASS** — 59 files / 478 tests / 219.96s (same count as Phase 4; no unit test added or removed) |
| Temporal integrity | `npx vitest run tests/temporal-integrity.test.tsx` | **PASS** — 1 file / 8 tests |
| Playwright (full suite, all projects) | `npx playwright test` | **PASS** — 115 passed / 9.9m (desktop + tablet + mobile + 4k; incl. `phase5-capture`, `phase4-capture`, `phase3-capture`, `phase2-capture`, and every contract spec) |
| Production build | `npx next build` | **PASS** — compiled 21.1s, TypeScript 32.2s, 10/10 static pages generated (`/incidents`, `/lab`, `/architecture`, `/engineering`, `/investigate` all prerendered `○ Static`) |
| `git diff --check` | | **PASS** (exit 0) — only informational LF→CRLF notices |

Focused per‑route runs during development (all green): `e2e/incidents-corpus.spec.ts` 8/8,
`e2e/lab.spec.ts` 11/11, `e2e/architecture-engineering.spec.ts` 3/3, `e2e/investigate.spec.ts`
6/6, `e2e/responsive.spec.ts` 30/30 (desktop/tablet/mobile), `e2e/phase5-capture.spec.ts` 5/5,
plus focused unit batches for the touched primitives, Lab, incidents, motion, and a11y.

---

## 20. Build / console / performance

- **Build:** PASS — Next 16.2.10 (Turbopack), compile 21.1s, TypeScript 32.2s, 10/10 static
  pages. `/`, `/incidents`, `/lab`, `/architecture`, `/engineering`, `/investigate` prerender
  as static.
- **Production console:** PASS — `next start` on :3101, 15 routes probed
  (`/`, `/incidents` + both non‑default views, `/lab` + all five tabs, `/architecture`,
  `/engineering`, `/investigate`, the accepted Theater route `REAL-INC-003`, the accepted
  Evidence Graph route `REAL-INC-005?view=evidence-graph&claim=failure_mechanism`). Every
  route: exactly one `h1`; no `console.error`/`console.warn`; no `pageerror`; **no hydration
  mismatch**; `scrollWidth ≤ clientWidth` at 1440 **and** 390. The only tolerated console
  entries are the `502` from the no‑backend live feed / proxy (documented expected transport
  noise, mocked away in `incidents-corpus.spec.ts`).
- **Performance:** no dependency added; no canvas / WebGL / idle `requestAnimationFrame` /
  continuous animation / force simulation. The Architecture connectors recompute only on
  selection change and via one `ResizeObserver` on one container (disconnected on unmount).
  The `frame-brackets` device is pure CSS background layers. SSR/prerendering behaviour is
  preserved (the `useHasMounted` gate keeps SSR output = first client paint).

---

## 21. Documentation

This file: `docs/frontend-revamp/PHASE_5_PRODUCT_ROUTES.md`.
Screenshots: `docs/frontend-revamp/phase5-screenshots/` (34 files).
Capture spec: `frontend/e2e/phase5-capture.spec.ts`.

---

## 22. Protected contracts

**Explicitly unchanged.** No change was made to: backend API contracts, SSE / event
contracts, `IncidentPresentationProjection`, live vs replay prefix semantics, the Evidence
Graph persisted citation policy, V2 / V3 meaning, policy / remediation meaning, approval
semantics, recovery semantics, URL ownership, Lab source authority, accepted‑corpus truth, or
homepage chapter source authority. Every route redesign adapted to the existing contract;
product truth was not bent to fit a layout. The homepage, Investigation Theater, Evidence
Graph, global source truth, Causal Field, and proof ledger were not redesigned — only the
shared primitives they consume gained additive, backward‑compatible changes (`FadeInNewData`
optional `id`; `LiveIncidentsSection` failure state moved from the failure role to the
unavailable role).

---

## 23. Remaining limitations

1. **Architecture inspector, Story mode, desktop:** with the inspector `lg:sticky` and its
   Story‑mode content short, the right column shows whitespace beside the tall layer stack on
   a full‑page capture. This is the correct behaviour of a sticky inspector during scroll;
   it is only visually prominent in a static full‑page screenshot.
2. **Incident‑corpus loading boundary:** the `useHasMounted` gate was applied to the three
   `/incidents` corpus views (where the hydration race actually manifested as a dev "issue").
   The Lab tab components use the same `if (isLoading) return <LoadingState/>` pattern and
   share the same theoretical race; no Lab hydration error was observed in dev or in the
   console‑guarded specs, so they were left unchanged. If a production console check ever
   flags a Lab tab, the same one‑line gate applies.
3. **`--` in accepted source data:** some `summary.json` subtitles contain a literal ` -- `
   (e.g. "First real chaos investigation -- a schema‑ambiguous field…"). This is accepted
   artifact content and is rendered verbatim; it was not edited (source authority).
4. **`/investigate` prose measure:** the page keeps `PageContainer size="prose"`, so the
   `PreInvestigationContext` two‑column grid is comfortable but not wide; a split layout was
   deliberately not adopted to keep the change light.
5. **Live infrastructure:** the deterministic gate retains the mocked‑live contract coverage;
   real distributed‑backend success still requires separately configured infrastructure.

---

## 24. Phase 6 readiness

**READY.**

- All four remaining major routes materially match the Phase 1–4 quality bar, and each keeps
  its own information architecture: Incidents is a corpus explorer, Lab is an evaluation
  workbench, Architecture is a system map, Engineering is an engineering record.
- Mobile / tablet / desktop are intentionally designed, not shrunk.
- Story / Engineering truth invariants preserved.
- Accessibility green; reduced motion green; no document overflow at 390 / 820 / 1440 / 3840.
- Two visual refinement passes complete.
- Unit tests green (478/478); temporal integrity green (8/8); full Playwright suite green
  (115/115); production build green; production console clean across 15 routes.
- No protected contract changed; no new runtime package was required.

Phase 6 (optional WebGL / spatial homepage proof) may begin. Phase 5 has finished the DOM/SVG
product.
