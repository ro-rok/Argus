# ARGUS Frontend Revamp — Phase 0 Baseline

## 1. Baseline identity

- Captured: 2026-09-01, Asia/Kolkata (source audit); browser/runtime capture was blocked as described in Sections 7–14.
- Commit: `7dc5796a58ed3da08d9ee131e9131230289b2865` (`main`).
- Working tree: **dirty before this audit**. Pre-existing modified files: `.gitignore`, `docs/progress-notes.md`, `frontend/components/theater/{investigation-theater,live-investigation-theater,showcase-investigation-theater}.tsx`, `frontend/e2e/{live-investigation,theater}.spec.ts`, and `frontend/lib/investigation/showcase-reducer.ts`. Pre-existing untracked files: the four frontend-revamp decision documents and `frontend/tests/temporal-integrity.test.tsx`.
- Phase 0 addition: this file only.
- Runtime/package manager: pnpm (`frontend/pnpm-lock.yaml`); `packageManager` is not pinned in `frontend/package.json`. Node version could not be measured because the local pnpm/node runtime stopped producing a usable command result after dependency-tree recreation.
- Major frontend runtime: Next `16.2.10`, React/React DOM `19.2.4`, TypeScript 5, Tailwind 4, TanStack React Query 5.101.2, Zustand 5.0.14, Motion 12.42.2, Base UI 1.6.0, Playwright 1.61.1, Vitest 4.1.10.

## 2. Authority map

Every surface has its own explicit authority; `IncidentPresentationProjection` is authoritative only for the Investigation Theater.

| Surface/fact | Actual authority and adapter/builder | Canonical presentation | Cursor-scoped / unavailable behavior |
| --- | --- | --- | --- |
| Live incident snapshot | backend `IncidentRecordDTO`; `useIncident()` / `lib/api/investigations.ts` | `projectFromEvents()` only at the live tip | Snapshot is intentionally omitted from a historical window; fields become `Maybe.unavailable` with a reason. |
| Live event stream | durable `ARGUS_INVESTIGATION_EVENT_V1`, same-origin SSE proxy; `openInvestigationEventStream()` / `useInvestigationEventStream()` | `projectLiveWindow()` → `IncidentPresentationProjection` | Yes. Sort/dedupe then prefix `0..cursor`; `null` cursor is tip. |
| Showcase history | hash-verified `ARGUS_INVESTIGATION_REPLAY_V1` assets; `useShowcaseIncident()` | `selectShowcaseReplayWindow()` + `projectFromReplayTranscript()` | Yes. Prefix windows use timeline evidence only; appendix/terminal artifacts are tip-only. |
| Historical cursor | Zustand `useInvestigationTheaterStore.cursorIndex` | reducer input, never incident truth | `null` = tip; non-null = as-of prefix. |
| Lifecycle / timeline / node execution | source events and tip snapshot only; live reducer / showcase reducer | Theater projection | Lifecycle derives from prefix events when historical. Nodes are intentionally unavailable for replay. |
| Evidence | live `evidence.recorded` events and associated tool events; replay timeline / tip appendix | `projection.evidence` | Yes. Replay appendix is filtered to observed IDs before tip. |
| Hypothesis / confidence / approval / action / recovery / final state | reducer derives from source events; tip snapshot may add currently persisted data | `Maybe<T>` fields in projection | Yes. Missing/unknown is a visible reason, not false/zero/empty. Terminal/snapshot-only content is withheld before tip. |
| Approval mutation | `useApproveIncident()` → same-origin `/api/argus/incidents/[id]/approve` → backend | server-confirmed snapshot/event refresh | Not optimistic; mutation controls only for live, pending approval. Reason text is not exposed by backend contract. |
| Evidence Graph | `buildEvidenceGraphFromLiveProjection()` or `buildEvidenceGraphFromReplay()` | `EvidenceGraphProjection` | Derived from the same selected prefix; REAL-INC-005 falsification is tip-only. |
| Structural / semantic grounding and remediation policy | persisted/derivable replay grounding artifacts; `evidence-graph-projection.ts`, `structural-grounding.ts` | graph grounding results and safety decision | No proximity inference. Missing semantic artifact remains unavailable. |
| Backend transport status | EventSource callbacks in `event-stream.ts` | `EventStreamConnectionState` label | Viewer transport state only; never lifecycle. |
| Homepage | `lib/homepage/*` data builders | homepage sections | Not Theater projection; static artifact/builders, with dynamic below-fold imports in `app/page.tsx`. |
| Lab | Lab types/builders and route components | Lab route | Independent authority. |
| Incident corpus | showcase corpus assets and incidents builders | `/incidents` views | Independent showcase/corpus authority; URL `?view=` selects view. |
| Architecture / Engineering | route-specific source/content components | respective route | Independent route artifacts. |

## 3. Current architecture and ownership

- **Remote/server state:** React Query hooks own incident snapshots, showcase assets, comparisons, and approval invalidation/re-read. SSE events are component hook state, not Query cache state.
- **Canonical Theater presentation:** pure `event-reducer.ts` and `showcase-reducer.ts` feed the one `IncidentPresentationProjection`; `evidence-graph-projection.ts` derives graph data from that selected projection/replay window.
- **Zustand UI state:** `investigation-theater.ts` owns active incident identity, cursor, play/pause, speed, selected evidence, open panels, active Theater view, and selected graph claim. `presentation-mode.ts` persists Story/Engineering mode after hydration.
- **URL state:** `useEvidenceGraphUrlState()` synchronizes graph view/claim (`?view=evidence-graph&claim=…`); `useIncidentsView()` owns `/incidents?view=`. Route segment owns incident identity.
- **Component-local state:** transient component interactions, form inputs, mutation pending/error rendering, and EventSource connection/event accumulation.
- **Never duplicate in canvas/WebGL:** source events, replay transcript, selected prefix, incident snapshot, `IncidentPresentationProjection`, graph relations/grounding results, approval/recovery/final status, and any lifecycle/confidence/evidence interpretation. A future renderer may consume them only.

## 4. Route inventory

| Route | Purpose / source authority | Current primary composition | Responsive / current limitation | Revamp priority |
| --- | --- | --- | --- | --- |
| `/` | Homepage artifact builders | shell + hero/capabilities/metrics/case-study/theater preview/CTA sections | responsive sections; below-fold dynamic sections | High |
| `/investigate` | live-start form / backend proxy | `StartInvestigationForm` | live backend required | High |
| `/investigate/[incidentId]` | live snapshot + durable SSE prefix | `LiveInvestigationTheater` → shared Theater | one-column below `lg`, timeline scroll | Highest |
| `/incidents` | accepted showcase/corpus artifacts | incident corpus shell/views | URL view selection | High |
| `/incidents/[incidentId]` | replay assets or live detail router | `IncidentDetailRouter` | shared Theater behavior where applicable | Highest |
| `/lab` | lab builders/types | Lab shell | tab/route-specific responsive behavior | Medium |
| `/architecture` | architecture content artifacts | Architecture route | content route | Medium |
| `/engineering` | engineering/history artifacts | Engineering route | content route | Medium |
| `/foundation` | development-only design-system surface | foundation components | production-gated | Low / preserve |

## 5. Protected truth contracts

1. Projection fields are source-derived or `Maybe.unavailable(reason)`; no component may invent evidence, causality, trust, confidence, or remediation outcome.
2. Historical cursor is an as-of prefix. `projectLiveWindow()` removes the current snapshot before reducing a non-tip prefix. `selectShowcaseReplayWindow()` removes future timeline records and terminal artifacts before tip.
3. Lifecycle is reducer/source truth. EventSource `connecting/open/closed/error` is displayed only as `Connection: …`.
4. Evidence Graph relationships represent persisted/derivable relationships; spatial proximity is not support, causality, confidence, or trust.
5. Approval is a server-confirmed checkpoint resume; no optimistic success state. Recovery verification is distinct from proposal, decision, execution, confidence, and terminal lifecycle.
6. Unavailability has semantic value and a user-visible reason. It must not degrade to false, zero, empty evidence, or an unexplained unknown.

## 6. Contradictions resolved

- Older WebSocket descriptions are superseded by the actual resumable SSE path (`event-stream.ts`, proxy routes, backend event endpoint) and M10.0 onward progress notes.
- The M10.1 statement that no real incident data flowed through the frontend is historical only; current live adapter, snapshot hooks, and SSE source supersede it.
- Older historical-cursor assumptions are superseded by M10.11 and current `projectLiveWindow()` / `selectShowcaseReplayWindow()` prefix behavior.
- Earlier milestone notes that render complete replay artifacts at a historical point are superseded by current showcase reducer/window source: editorial summary, final state, evaluation, forensic summary, untimestamped appendix, and REAL-INC-005 falsification are tip-gated.
- `IncidentPresentationProjection` is not global frontend truth. Homepage, Lab, corpus, Architecture, and Engineering retain their own documented authorities.

## 7. Visual baseline and screenshot manifest

### Phase 0R runtime recovery

- **Root cause:** the original `ERR_PNPM_ABORTED_REMOVE_MODULES_DIR_NO_TTY` was pnpm refusing to replace a generated `frontend/node_modules` tree in a non-TTY session. The current regenerated `.modules.yaml` records `pnpm@11.19.0`, isolated linker layout version 5, and the v11 store. The actionable remaining install failure was distinct: pnpm 11 treats the repository's pre-existing `ignoredBuiltDependencies` (`sharp`, `unrs-resolver`) as fatal unless lifecycle scripts are explicitly disabled.
- **Runtime used:** `C:\Program Files\nodejs\node.exe` v22.14.0; Codex fallback pnpm shim v11.19.0, launched by its bundled Node v24.19.0; Corepack v0.31.0. No repository Node, Volta, Corepack, `.npmrc`, or package-manager version pin is present.
- **Repair:** retained the coherent ignored `frontend/node_modules` tree; no source or lockfile deletion was needed. `pnpm install --frozen-lockfile --ignore-scripts` completed in 2.1 s. This exactly respects the checked-in policy that those two builds are ignored. Plain `pnpm install --frozen-lockfile` remains expected to exit 1 with `ERR_PNPM_IGNORED_BUILDS` under pnpm 11.
- **Integrity:** `pnpm exec next --version` returned Next.js 16.2.10 and repeated `pnpm --version` returned 11.19.0. `pnpm-lock.yaml` and application source were unchanged by Phase 0R.

Captured 2026-09-02 in the local in-app browser. The requested browser viewport was set to 1440×1000, 820×1000, and 390×844; `clientWidth` can be 15 px narrower where a traditional vertical scrollbar is present. All listed screenshots are tip views unless a cursor state is stated.

| Surface / source type | Route, incident, state / mode | 1440 | 820 | 390×844 |
| --- | --- | --- | --- | --- |
| Homepage / static builder | `/`; initial, Story default | `phase0r-screenshots/home-desktop-1440.png` | `phase0r-screenshots/home-tablet-820.png` | `phase0r-screenshots/home-mobile-390x844.png` |
| Investigate / local form, backend unavailable | `/investigate`; initial | `phase0r-screenshots/investigate-desktop-1440.png` | `phase0r-screenshots/investigate-tablet-820.png` | `phase0r-screenshots/investigate-mobile-390x844.png` |
| Incident corpus / accepted corpus | `/incidents`; All Incidents | `phase0r-screenshots/incidents-desktop-1440.png` | `phase0r-screenshots/incidents-tablet-820.png` | `phase0r-screenshots/incidents-mobile-390x844.png` |
| Theater / replay | `/incidents/REAL-INC-003`; tip terminal replay, Investigation tab, Story default | `phase0r-screenshots/theater-real-inc-003-desktop-1440.png` | `phase0r-screenshots/theater-real-inc-003-tablet-820.png` | `phase0r-screenshots/theater-real-inc-003-mobile-390x844.png` |
| Evidence Graph / replay | `/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism`; tip, selected claim | `phase0r-screenshots/evidence-graph-real-inc-005-desktop-1440.png` | `phase0r-screenshots/evidence-graph-real-inc-005-tablet-820.png` | `phase0r-screenshots/evidence-graph-real-inc-005-mobile-390x844.png` |
| Lab / local builders | `/lab`; overview | `phase0r-screenshots/lab-desktop-1440.png` | `phase0r-screenshots/lab-tablet-820.png` | `phase0r-screenshots/lab-mobile-390x844.png` |
| Architecture / route content | `/architecture`; initial | `phase0r-screenshots/architecture-desktop-1440.png` | `phase0r-screenshots/architecture-tablet-820.png` | `phase0r-screenshots/architecture-mobile-390x844.png` |
| Engineering / route content | `/engineering`; initial | `phase0r-screenshots/engineering-desktop-1440.png` | `phase0r-screenshots/engineering-tablet-820.png` | `phase0r-screenshots/engineering-mobile-390x844.png` |
| Theater historical / replay | `/incidents/REAL-INC-001`; first timeline event, terminal artifacts withheld | `phase0r-screenshots/theater-real-inc-001-historical-start-desktop-1440.png` | not captured | not captured |
| Graph historical / replay | `/incidents/REAL-INC-005`; event 14, pre-claim Evidence Graph | `phase0r-screenshots/evidence-graph-real-inc-005-historical-event-14-desktop-1440.png` | not captured | not captured |

No live incident was fabricated. Current local backend requests report unavailable/502 as expected when the backend is not configured. The responsive Browser surface did not expose the desktop Story/Engineering switch as visible despite a 1440 CSS width; it is present in the DOM as a labelled `role="switch"`, but no visual mode toggle capture is claimed.

## 8. Responsive baseline

Measured against the primary routes above:

| Viewport | Result |
| --- | --- |
| 1440 | No document horizontal overflow on all eight captured routes. `clientWidth` was 1425 on vertically scrollable pages and 1440 on pages without a scrollbar; every `scrollWidth` equalled `clientWidth`. |
| 820 | No document horizontal overflow on all eight captured routes. `clientWidth` was 805 with a scrollbar and 820 otherwise; every `scrollWidth` equalled `clientWidth`. |
| 390×844 | In-app Browser measurements reported document widths 380–409 against 375 client px (the visible viewport is 390 px with a 15 px scrollbar). The main overflow source is the header's hidden mobile menu trigger at right=409. The repository Playwright 390×844 suite is the more portable control: 28/30 pass; the two failures are Lab overview and Lab grounding, both at `scrollWidth=409`, `clientWidth=390` (19 px overflow). |

The Theater timeline, long IDs, Evidence Graph, and route headings were reachable at all captured widths. The current mobile header/control overflow and the two Lab failures are baseline defects. No modal/popover or live approval dialog was available without configured backend state; touch target and live approval behavior remain limited to existing test coverage.

### Phase 0F correction — 2026-09-02

- **Prior failure:** `/lab` overview and `/lab?tab=grounding` reported `scrollWidth=409`, `clientWidth=390` at 390×844 (19 px document overflow).
- **Actual cause:** `ResolveStatusBadge` applied an inline `display: inline-flex` style to the wrapper around `BackendHealthBadge`. That inline style overrode the header's `hidden lg:inline-flex` responsive class, keeping the desktop-only badge in the mobile header and pushing the mobile menu trigger to `right=409.39`.
- **Fix:** removed the inline display style so the supplied responsive display class controls the Motion wrapper. This preserves the badge animation while allowing it to be hidden below `lg`.

| Viewport | `/lab` overview | `/lab?tab=grounding` | Result |
| --- | --- | --- | --- |
| 1440×900 | `1440 / 1440` | `1440 / 1440` | Pass |
| 820×1000 | `820 / 820` | `820 / 820` | Pass |
| 390×844 | `390 / 390` | `390 / 390` | Pass; menu trigger right edge `374` and desktop health badge is `display: none`. |

## 9. Accessibility baseline

Empirical browser findings:

- All eight primary routes rendered exactly one `h1`; the Theater exposed header/navigation/main/footer landmarks, labelled tablist/tabpanels, status labels, buttons, and a visible `:focus-visible` target after keyboard focus.
- The Evidence Graph replay exposes selected claim controls and visible SVG connector lines. The focused Theater/graph browser tests passed.
- The presentation control is a labelled `role="switch"` with `aria-checked`; the in-app browser visibility anomaly prevented a direct toggle capture.
- The ArrowRight key on the currently selected Theater Investigation tab kept focus and selection on that tab; roving-arrow behavior is not established by this pass. The existing click-based tab interaction passed.
- Reduced-motion Lab keyboard interaction fails (Section 10). Dialog/popover and live approval semantics were not empirically available without a configured backend.

## 10. Reduced-motion baseline

`pnpm exec playwright test e2e/theater.spec.ts e2e/reduced-motion.spec.ts --reporter=line` ran under Playwright's `reducedMotion: "reduce"` configuration where applicable: 4 passed, 1 failed. The REAL-INC-005 selected claim, structural/semantic grounding text, and connector line remained visible with reduced motion. Lab's Models tab did not become selected after click (`aria-selected` remained `false`, expected URL did not change). Homepage/status/approval route-transition motion and live approval remain unmeasured because no live approval fixture was available.

### Phase 0F verification — 2026-09-02

The historical Models-tab failure could not be reproduced from the current source after a fresh server boot. Under both normal motion and `prefers-reduced-motion: reduce`, the event/state trace is identical: clicking **Models** invokes `setTab("models")`, `router.replace` sets `/lab?tab=models`, `useSearchParams` derives `tab="models"`, `aria-selected` becomes `true`, and the Models panel renders. The existing `router.replace` contract deliberately does not add a browser-history entry; forward navigation returns to Models, while back does not restore Grounding. No Lab navigation implementation change was warranted; the focused reduced-motion Playwright test passes.

## 11. Historical-cursor baseline

Empirical replay verification passed for the covered fixtures:

- Selecting the first REAL-INC-001 timeline record changed the display to the historical prefix and rendered the explicit unavailable text: “Terminal outcome, evaluation, and forensic conclusions are only recorded as complete-replay artifacts and are unavailable at this historical cursor.” Evidence count was 0; the approval section said the replay has no approval-or-escalation phase.
- REAL-INC-005 at event 14, then Evidence Graph, rendered “No claim-level causal hypothesis was recorded for REAL-INC-005”; the tip graph restored the selected `failure_mechanism` claim in the passing Playwright test.
- `e2e/theater.spec.ts` passed its completed-replay historical/tip restoration and future-claim tests. The full Vitest run includes the pre-existing temporal integrity tests and passed 413 tests.
- Direct playback button stepping was not stable in the in-app Browser after a Jump-to-start interaction: the UI returned to the tip before a subsequent Step forward. This was not reproduced as a Playwright failure because the authoritative tests select timeline list records instead. It is recorded as a browser-harness observation, not a reducer-semantic regression.

The current untracked `tests/temporal-integrity.test.tsx` and modified Theater/E2E/reducer files were pre-existing workspace changes and were not edited by Phase 0R.

## 12. Test/build baseline

| Command | Result |
| --- | --- |
| `pnpm install --frozen-lockfile --ignore-scripts` | **PASS**, 2.1 s; lockfile up to date, no resolution changes. |
| `pnpm exec next --version` | **PASS**, Next.js 16.2.10. |
| `pnpm typecheck` | **PASS**, exit 0. |
| `pnpm lint` | **PASS**, exit 0. |
| `pnpm test` | **PASS**, 53 files / 413 tests; 192.05 s. |
| `pnpm exec playwright test e2e/theater.spec.ts e2e/reduced-motion.spec.ts --reporter=line` | **FAIL**, 4 passed / 1 failed in 1.0 m: reduced-motion Lab Models tab stays `aria-selected=false`. |
| `pnpm exec playwright test e2e/responsive.spec.ts --reporter=line` | **FAIL**, 28 passed / 2 failed in 2.2 m: mobile Lab overview and grounding page overflow 19 px. |
| `pnpm build` | **PASS**, compiled 38.5 s, TypeScript 46 s, generated 10 static pages in 2.5 s. |

The initial manual `pnpm dev` booted successfully in 15.3 s. A first Playwright invocation failed only because that manual server held Next's shared `.next` dev lock; stopping that server allowed Playwright to start its configured port-3100 server normally. This is a harness ordering constraint, not a source change.

### Phase 0F validation — 2026-09-02

| Command | Result |
| --- | --- |
| `pnpm exec vitest run tests/motion-primitives.test.tsx` | **PASS**, 1 file / 5 tests. |
| `pnpm exec playwright test e2e/responsive.spec.ts --project=mobile --grep "Lab overview|grounding tab"` | **PASS**, 2/2. |
| `pnpm exec playwright test e2e/reduced-motion.spec.ts --project=desktop --grep "Lab navigation"` | **PASS**, 1/1. |
| `pnpm typecheck` | **PASS**. |
| `pnpm lint` | **PASS**. |
| `pnpm test` | **FAIL**, 50/53 files and 411/414 tests passed; unrelated failures: `homepage-a11y`, `command-palette`, and `start-investigation-form`. |
| `pnpm exec playwright test e2e/theater.spec.ts e2e/reduced-motion.spec.ts --reporter=line` | **FAIL**, 2/5 passed; the Lab reduced-motion navigation check passed, while protected Theater/Evidence Graph routes timed out or rendered no content. |
| `pnpm build` | **PASS**, compiled in 24.3 s; TypeScript in 44 s; all 10 static pages generated. |

## 13. Performance baseline

Measured values, with `pnpm start` production server and the local in-app browser at 1440×1000:

| Measurement | Observed value |
| --- | --- |
| Production build | 38.5 s compile; 46 s TypeScript; 10 static pages generated in 2.5 s. |
| Browser navigation `/` | 1.14 s to load-state plus 250 ms settle. |
| Browser navigation `/incidents/REAL-INC-003` | 1.68 s to load-state plus 250 ms settle; two SVG lines present. |
| Browser navigation selected REAL-INC-005 Evidence Graph | 0.94 s to load-state plus 250 ms settle; three SVG lines present. |
| Idle animation / RAF | No continuous RAF measurement is claimed; no canvas/WebGL runtime was observed. |

The in-app Browser read-only evaluation surface does not expose the Navigation Timing or Long Tasks APIs, so transfer bytes, hydration timings, layout-shift metrics, and trace-level scrub/selection latency are not claimed. These are usable pre-revamp comparison values, not budgets or Lighthouse scores.

## 14. Browser-console baseline

Production-browser console inspection across `/`, `/investigate`, `/incidents`, REAL-INC-003 Theater, selected REAL-INC-005 Evidence Graph, `/lab`, `/architecture`, and `/engineering` returned **no warning or error entries**. No hydration errors, React warnings, missing assets, uncaught exceptions, or unhandled promises were observed. Development-server requests to `/api/argus/incidents` returned expected 502s when no backend was configured; they were reflected in the honest backend-unavailable UI and did not produce console errors.

## 15. Known pre-existing issues and limitations

- The in-app Browser reports a hidden desktop presentation switch and unstable playback button stepping after Jump-to-start; Playwright's historical list-selection coverage passes, but this Browser-specific behavior warrants follow-up before relying on it for mode/playback visual QA.
- Live distributed backend behavior and approval controls require configured services. No live incident was fabricated; replay fixtures covered terminal and historical behavior.
- The workspace retains pre-existing uncommitted M10.11-related implementation and test changes. They were not modified by Phase 0R.
- Current full-suite readiness is blocked by unrelated `homepage-a11y`, `command-palette`, and `start-investigation-form` Vitest failures, plus Theater/Evidence Graph Playwright route-render failures. Phase 0F did not modify those surfaces.

## 16. Phase 1 readiness

**READY.** Phase 0G established that the remaining unit and browser failures were local test-runner resource-concurrency failures, not application, artifact, projection, or accessibility defects. The serialized release gate below is green without weakening assertions, changing timeouts, or changing protected Theater semantics.

## Phase 0G release-gate stabilization

- **Vitest root causes:** `Homepage accessibility > gives every interactive stage/fault-class/architecture button an accessible pressed state`, the Command Palette first-open/shortcut tests, and StartInvestigationForm submission/error-path tests all pass alone. Under the unconstrained default worker count they time out or observe incomplete DOM state; the same stressed run also intermittently affects Foundation and grounding tests. The Foundation timeout can leave an abandoned dynamic-import continuation that pollutes the next test's DOM. These are test-runner resource/isolation failures, not homepage accessibility, palette interaction, form, backend, router, or mutation regressions.
- **Vitest fix:** `frontend/vitest.config.ts` now serializes test files with `fileParallelism: false` and `maxWorkers: 1`. This contains browser-global mocks/dynamic imports and preserves every assertion and timeout.
- **Theater/Evidence Graph root cause:** concurrent Playwright workers on the local Next development server starved cold route compilation. Traces showed empty DOMs (no `h1`, timeline items, or claim buttons), while the exact same real replay routes and deep links passed serially. Production asset requests were all HTTP 200, JSON-valid, manifest-listed, and their package hashes remain covered by the passing artifact-integrity unit tests. This is a browser-harness timing/resource issue, not an application, asset, projection, reducer, URL-state, or selector bug.
- **Theater/Evidence Graph fix:** `frontend/playwright.config.ts` now uses `fullyParallel: false` and `workers: 1`. No test timeout was raised and no Theater, Evidence Graph, reducer, fixture, or source-authority rule changed.

| Release check | Result |
| --- | --- |
| `pnpm test` | **PASS** — 53 files / 414 tests, 191.27 s. |
| Temporal integrity | **PASS** — `tests/temporal-integrity.test.tsx`, 1 file / 8 tests; also included in the 414-test unit result. Exact-prefix, tip-only artifact, reverse-scrub, and unavailable-before-source contracts unchanged. |
| Focused Playwright (`theater`, `evidence-graph`, `reduced-motion`, `responsive`, `homepage`, `lab`) | **PASS** — 49/49 across desktop, tablet, and mobile. |
| `pnpm typecheck` | **PASS**. |
| `pnpm lint` | **PASS**. |
| `pnpm build` | **PASS** — compile 13.9 s; TypeScript 24.9 s; 10 static pages. |

Production-browser verification at `localhost:3101` found one `h1` on Homepage and Lab, a populated REAL-INC-003 timeline (30 items) with the Evidence Graph tab, and a REAL-INC-005 selected `failure mechanism` graph with three connector lines. No browser warnings or errors were recorded for Homepage, Lab, Theater, or Evidence Graph. At 1440, 820, and 390 px, Lab, Theater, and Evidence Graph each measured `scrollWidth === clientWidth` (1425/1425, 805/805, and 375/375 respectively, accounting for the browser scrollbar).
