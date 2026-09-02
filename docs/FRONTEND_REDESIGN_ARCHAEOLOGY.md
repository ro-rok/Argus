# ARGUS Frontend Redesign Archaeology

**Purpose:** establish the current, source-backed UI architecture and its protected contracts before any visual redesign. This is an archaeology report, not a redesign plan or implementation.

**Evidence order:** current source and executable tests first; `docs/progress-notes.md` next (later M10 entries supersede earlier milestone snapshots); `docs/design-doc.md` and `ROADMAP.md` are historical intent where they disagree. Initial source inspection was completed on 2026-09-01. This living record includes the subsequent frontend-only cursor-integrity resolution; frozen artifacts were not changed.

## 1. Executive architecture summary

ARGUS is a Next.js 16 App Router application with a static, dark product shell and two deliberately separate investigation-history pipelines:

```text
LIVE
FastAPI durable event log -> read-only named SSE -> Next same-origin passthrough
-> EventSource / event-stream guard -> live event reducer -> IncidentPresentationProjection
-> shared Investigation Theater

SHOWCASE REPLAY
hash-anchored showcase package -> byte-for-byte public/showcase copy -> React Query static fetch
-> replay reducer -> IncidentPresentationProjection -> same Investigation Theater
```

`IncidentPresentationProjection` is the authoritative rendering boundary. Story and Engineering modes alter presentation emphasis, not data ownership or facts. React Query owns every remote value; Zustand owns local presentation controls only. `Maybe<T>` is the mandatory explicit unavailable-state protocol, so a missing artifact is rendered with a reason rather than guessed.

The backend is the sole owner of real investigation state. The browser never talks cross-origin: Next Route Handlers proxy JSON and raw SSE to FastAPI because the backend has no CORS middleware. The event stream is a versioned, gap-tolerant durable log; SSE is a read-only projection, never a writer.

The source confirms nearly all of the stated M10 contracts. Two current-source findings need resolution before the revamp treats scrub mode as a forensic “as-of” view:

1. `projectShowcaseWindow()` truncates `timeline_events`, but still reads the complete transcript’s `final_state`, `evaluation_summary`, and `forensic_summary`. Its lifecycle badge is also derived from full `final_state`. A past showcase cursor can therefore expose end-of-run facts.
2. The live body projection correctly withholds the current incident snapshot when scrubbed, but `LiveInvestigationTheater` independently derives its header lifecycle from the full event log and current snapshot. The header can show the live-tip status while panels show historic state.

Those are source-inspection findings, not redesign changes. Existing reducer tests pass, but do not cover those component-level/full-transcript leakage paths.

### Cursor as-of decision (2026-09-01)

A non-tip ARGUS cursor is an as-of presentation boundary: it may render
only investigation information represented in the source history through
that cursor. Current SSE transport connectivity is viewer state and may
remain current, but it must be labelled separately from the historical
investigation lifecycle. A terminal result, outcome, evaluation, forensic
conclusion, approval/recovery outcome, claim, evidence, or semantic
grounding result whose source is not available in that prefix is rendered
as unavailable rather than inferred from the complete record. Each source
keeps its own proof rule: live uses its durable event prefix; showcase uses
its replay prefix and withholds complete-only terminal artifacts until the
replay tip.

### Cursor-integrity resolution note (2026-09-01)

The historical findings above remain the record of the defect. The repair
makes the shared Theater header consume `projection.lifecycleStatus`, so
live historical lifecycle cannot diverge from its body while transport
state remains a separately labelled current connection fact. Showcase
prefix projections now withhold complete-only final/evaluation/forensic
artifacts and use only prefix evidence; the Evidence Graph uses the same
prefix and withholds the unversioned semantic report until the replay tip.
Reducer, component, and desktop browser regression tests enforce the
start/middle/tip, live-scrub, and graph boundaries.

## 2. Route inventory

| Route | Rendering/current owner | Data source and behavior |
|---|---|---|
| `/` | Static homepage, `app/page.tsx` | Static shell plus React Query reads of frozen showcase artifacts; below-hero sections are dynamically imported but SSR-enabled. |
| `/investigate` | Static submission page | `StartInvestigationForm` calls same-origin ingest mutation; health is advisory and unavailable state is honest. |
| `/investigate/[incidentId]` | Dynamic live Theater | `LiveInvestigationTheater`, live incident query + SSE. |
| `/incidents` | Static corpus/live index | `LiveIncidentsSection` uses backend list query; corpus is a static-artifact browser with `?view`. |
| `/incidents/[incidentId]` | Dynamic router | Manifest membership selects frozen showcase Theater; every other id falls through to live Theater. |
| `/lab` | Static entry/technical tabs | No `tab` is the editorial overview. Any `tab` enters `LabShell`, whose invalid/missing technical value resolves to Grounding. |
| `/architecture` | Static | Typed, documentation-derived system map; no runtime backend fetch. |
| `/engineering` | Static | Typed, documentation-derived engineering journey; no runtime backend fetch. |
| `/foundation` | Static build route; dev-only | Component gallery. `notFound()` in production and absent from navigation; preserve the gate. |

Next route handlers, all dynamic, are `/api/health`, `POST /api/argus/alerts/ingest`, `GET /api/argus/incidents`, `GET /api/argus/incidents/[incidentId]`, `POST /api/argus/incidents/[incidentId]/approve`, and `GET /api/argus/incidents/[incidentId]/events`.

## 3. Component ownership map

| Area | Primary components | Owns | Does not own |
|---|---|---|---|
| App shell | `app/layout.tsx`, `components/shell/*` | fonts, dark root, `AppProviders`, skip link, desktop/mobile navigation, command palette shell, page width | incident data or rendering facts |
| UI language | `app/globals.css`, `components/primitives/*`, `components/status/*`, `components/evidence/*` | tokens, typography, reusable loading/error/empty/unavailable states, semantic badges, evidence cards | alternate status meanings or fake fallback values |
| Theater orchestration | `components/theater/{live,showcase}-investigation-theater.tsx`, `investigation-theater.tsx` | source selection, query/hook wiring, shared panels, Story/Engineering emphasis | backend transport semantics or artifact truth |
| Theater panels | timeline controls, node graph, reasoning, evidence, approval, completion | rendering one `IncidentPresentationProjection` and local user controls | independent source-specific models |
| Evidence Graph | `components/theater/evidence-graph/*` | graph layout/SVG, selected claim/evidence interaction, detail/legend | source data; it consumes a projection derived from already-loaded evidence |
| Homepage | `components/homepage/*` + `lib/homepage/*` | product narrative and presentation of accepted artifacts | live operational data |
| Lab | `components/lab/*` + `lib/lab/*` | artifact exploration and explicit unavailability states | production investigation truth |
| Incidents | `components/incidents/*` + `lib/incidents/*` | manifest-backed corpus, live list presentation | a second incident authority |
| Architecture / Engineering | `components/{architecture,engineering}/*` | interactive display of typed documentation constants | live topology discovery or source mutation |

The Theater’s concrete surfaces are: lifecycle/source header; timeline scrub/playback controls; execution graph (live only); reasoning/hypothesis; evidence; approval; completion/outcome; Story/Engineering mode banner/emphasis; and Evidence Graph with claim/evidence detail. Live and replay wrappers share every renderer after projection.

## 4. State ownership map

| Kind | Owner | Current values / contract |
|---|---|---|
| Remote server state | React Query in `lib/hooks/*` | Health (`["health"]`, 60 s), live incident (`["incident", id]`, 4 s while non-terminal), incident list (`["incidents"]`, 15 s), ingest and approval mutations, and static showcase assets (`staleTime: Infinity`). AppProviders sets 30 s default staleness and one retry. |
| Live event transport | `useInvestigationEventStream` | React state holds received events and connection state. It de-duplicates by `event_id`, sorts by sequence, and closes on terminal events. It is not a Zustand cache. |
| Local presentation | `stores/presentation-mode.ts` | Persisted `story` / `engineering` only, key `argus-presentation-mode`; `skipHydration` plus provider-controlled rehydration prevents initial SSR/client mismatch. |
| Local Theater controls | `stores/investigation-theater.ts` | active incident, cursor (`null` = tip), play/speed, selected evidence, expanded panels, surface view, selected claim. `setActiveIncident` resets this UI state; it must never become a copy of remote incident state. |
| URL state | App Router query parameters | Lab `?tab`, corpus `?view`, Evidence Graph `?view` / `?claim`. Invalid claim state is cleared only after real graph availability is known. |
| Per-component ephemeral state | Navigation sheet, command palette, detail/disclosure controls | Safe for interaction-only state; not a place for incident/event truth. |
| Canonical render data | `lib/investigation/projection-types.ts` | `IncidentPresentationProjection` with `Maybe<T>` properties. `available(value)` and `unavailable(reason)` are the only two availability states. |

## 5. Live flow: transport through renderer

1. `POST /alerts/ingest` creates a queued incident; the API routes and `InvestigationService` own progression.
2. The 14-node graph emits one of 15 exact `ARGUS_INVESTIGATION_EVENT_V1` event types through the durable repository. Event ids are stable (`incident:<id>:event:<sequence>`); sequences are increasing but may have permanent gaps.
3. `GET /incidents/{id}/events` is a read-only SSE projection. It formats every payload as a *named* SSE event with `id: <sequence>`, accepts `after_sequence`, and prefers `Last-Event-ID` for resume. It polls the log, heartbeats, and ends after terminal state.
4. `app/api/argus/.../events` forwards the raw response, event-resume header/query, and anti-buffering/cache headers same-origin. JSON proxies forward response status/body without synthesizing success.
5. `event-stream.ts` registers `addEventListener` for each named event type—deliberately not `onmessage`—then rejects malformed or wrong-schema frames. Browser-native EventSource reconnect provides `Last-Event-ID`; the proxy forwards it.
6. `event-reducer.ts` sort/de-duplicates, creates the fixed 14-node view, derives timeline/evidence/hypothesis/approval/final state, and fails closed with `Maybe` when data has not happened.
7. At cursor tip, the reducer may enrich from the current incident DTO. At a historic cursor, `projectLiveWindow()` deliberately removes that snapshot before reduction. The shared Theater renders the projection.

Live limitations to preserve: events instrument node boundaries and the agentic tool loop, not every LLM subcall; recovery baseline and verification tool calls have only bounded node summaries; sequence gaps are valid; current live events do not preserve authoritative claim-level evidence ids.

## 6. Showcase replay flow: artifact through renderer

1. `showcase/` is backend-generated and hash-verified. `frontend/scripts/sync-showcase-assets.mjs` manually makes a byte-for-byte copy to `frontend/public/showcase/`; Next build does not run that sync.
2. `lib/api/showcase.ts` fetches manifest, per-incident summary/replay/evidence/forensic artifacts, comparisons, grounding, retrieval, model validation, and limitations as same-origin static files. React Query caches them forever for the session.
3. `IncidentDetailRouter` uses manifest membership, not a guessed id convention, to choose `ShowcaseInvestigationTheater`.
4. `showcase-reducer.ts` turns the frozen `ARGUS_INVESTIGATION_REPLAY_V1` transcript plus evidence appendix into the same `IncidentPresentationProjection`. It returns `nodes: unavailable(...)` unconditionally, because curated replay phases cannot truthfully reconstruct the 14-node live graph.
5. Evidence Graph receives replay transcript plus evidence appendix and, only for REAL-INC-005, the frozen V3 falsification report. The shared Theater renders it with no backend call.

**Scrub integrity finding:** Timeline prefixing itself is deterministic, but it is incomplete as an as-of projection: `final_state`, evaluation, and forensics remain from the complete transcript. The wrapper also computes the header lifecycle from the complete replay. Treat this as an open contract defect before modifying scrub affordances or copy.

## 7. Approval flow: UI through checkpoint resume

```text
ApprovalPanel (live and unresolved only)
  -> useApproveIncident mutation, no optimistic update
  -> POST same-origin Next proxy
  -> FastAPI approval route / InvestigationService.approve()
  -> atomically claim pending approval (otherwise re-read durable record)
  -> emit approval.resolved once, with decision + has_reason boolean
  -> Command(resume={ decision, reason }) on existing Redis checkpoint/thread id
  -> terminal event or safe failed event
  -> mutation success sets + invalidates incident query; stream/reducer rerender truth
```

Approval is intentionally idempotent: only a `pending_approval` record can be claimed, winners mark it resolving, and concurrent/late callers return the durable record rather than resume twice. The panel prevents a rapid duplicate click, but backend idempotency is the safety boundary. Replay is read-only. Reason text is accepted but not persisted or returned—only `has_reason`; UI must keep disclosing that limitation.

## 8. Evidence Graph semantics

| Scope | Authoritative input | What is rendered | Deliberate constraint |
|---|---|---|---|
| Showcase V2 | replay causal citations + evidence appendix | claim-to-evidence topology | only `cites` edges: original relationship metadata was discarded from replay artifacts. |
| Showcase V3 / REAL-INC-005 | V3 semantic grounding plus falsification report | per-assertion semantic status and safety evaluation | only REAL-INC-005 has the bundled V3 falsification artifact; mismatch fails unavailable, not optimistic. |
| Live | current `IncidentPresentationProjection` | incident-level evidence/status fallback | claim-level data is unavailable because event payloads do not retain authoritative per-assertion evidence ids. |
| Remediation policy | semantic V3 statuses | deterministic policy block | applies to root cause and mechanism, evaluates only semantic `supported` as passing, and is machine-failure red—not human approval gold. |

The graph uses SVG rails and interactive claim/evidence selection. Claim selection is URL-backed and synchronized through the presentation store; evidence selection is local presentation state. Missing evidence targets remain explicit unavailable nodes rather than being dropped or fabricated.

## 9. Homepage, Lab, incidents, architecture, and engineering authorities

| Surface | Authority | Guardrails |
|---|---|---|
| Homepage hero | REAL-INC-003 replay selection in `lib/homepage/hero-data.ts` | Exact expected event ids/order; animation only changes presentation timing. |
| Homepage grounding | REAL-INC-005 replay/evidence/falsification in `grounding-case-study.ts` | Joins the exact event/evidence/mechanism; failure becomes unavailable. |
| Homepage metrics | showcase manifest/summaries/grounding/comparison assets in `metrics.ts` | Computed from accepted data; no invented headline totals. |
| Homepage comparisons | frozen `comparisons/*`, model-validation and grounding artifacts | Model roles, fault coverage, and evolution are derived from artifact fields. |
| Lab | same frozen artifacts via `lib/lab/*` | Five tabs: Grounding, Models, Retrieval, Evaluation, Failure Analysis. Builders use `Maybe`; retrieval avoids inventing MRR or a composite rank. The evaluation tab carries bounded hand-transcribed M7/M7.4 baseline values. |
| Incident corpus | manifest, summaries, replay/evidence/forensic artifacts via `lib/incidents/*` | Manifest is accepted membership; engineering/fault ordering is explicit. |
| Architecture | `lib/architecture/system-map.ts` | Hand-authored typed documentation model, backed by source paths and known limitations—not live discovery. Seven sections, 24 real components, ten flow steps, and future work separately marked. |
| Engineering | `lib/engineering/journey.ts` | Hand-authored typed documentation model of nine stages; contains documented outcomes/evidence only, not hidden reasoning. |

## 10. Visual, responsive, and accessibility dependencies

### Current design system

- `globals.css` defines a dark-only token system: background/surface/border/text/shadow/radius plus seven semantic roles—observation cyan, context violet, supported emerald, insufficient amber, failed red, human gold, unavailable gray.
- `lib/design/semantics.ts` is the canonical mapper. Unknown values resolve to `unavailable`; consumers must not add one-off color/status mappings.
- Typography is Geist / Geist Mono with display, headline, page-title, card-title, and metadata tiers. `PageContainer` has wide (1400 px) and prose (3xl) max widths.
- Tailwind v4 plus Base UI/shadcn-style primitives, Lucide, Motion, cmdk, TanStack Query, and Zustand are already installed. No new package is necessary for a redesign.
- Motion respects the shared hydration-safe reduced-motion hook; no feature should import an alternate reduced-motion implementation.

### Responsive behavior

- Default Tailwind breakpoints include `sm` 640 px and `lg` 1024 px. Top navigation becomes desktop at `lg`; the compact CTA starts at `sm`; mobile navigation is `lg:hidden` / `lg`-inverse. The current `lg` choice was made to avoid the known 820 px tablet overflow.
- Playwright projects are desktop `1440x900`, tablet `820x1180` (touch), mobile `390x844` (mobile/touch), and focused 4K `3840x2160`.
- The 4K suite checks seven primary surfaces, content-width ceiling, overflow, usable navigation, and feature-specific reachability.

### Accessibility inventory

- Global skip link targets the semantic `main#main-content` landmark.
- State primitives use visible text plus semantic roles: loading/unavailable `status`, errors `alert`, navigation current page, interactive graph/tabs `aria-pressed` or tab roles, mobile navigation Sheet semantics.
- Tests cover skip target, landmark, non-color-only state text, safe errors, required unavailable reasons, homepage single-H1 hierarchy, descriptive replay label, interactive pressed state, mobile navigation, reduced motion, and browser console/hydration guards.
- There is no axe dependency or automated full WCAG scan. This is an audit gap, not evidence that accessibility is absent.

## 11. Protected contracts

1. **Projection authority:** every Theater renderer receives `IncidentPresentationProjection`; do not fork Story vs Engineering data paths.
2. **Availability truthfulness:** `Maybe<T>` is exactly available value or unavailable reason. Do not show defaults, estimates, or placeholder precision for absent artifacts.
3. **State boundary:** React Query owns remote state; Zustand remains local presentation-only.
4. **Two histories:** live durable `ARGUS_INVESTIGATION_EVENT_V1` and frozen `ARGUS_INVESTIGATION_REPLAY_V1` remain separate sources/reducers.
5. **Event integrity:** exact schema version check, closed known event vocabulary, stable id de-duplication, sort-by-sequence, and gap tolerance are non-negotiable.
6. **SSE correctness:** named event listeners, browser resume via `Last-Event-ID`, proxy forwarding, raw body passthrough, and no client-side invented events.
7. **Historic cursor correctness:** current expected contract is “as-of” with no future data. The two source findings in this report show it needs repair/clarification before relying on it, not a license to weaken it.
8. **Approval safety:** no optimistic approval state; server-side atomic claim/idempotency and checkpoint resume remain authority.
9. **Semantic status mapping:** unknown values fail closed to unavailable; deterministic policy blocks are not human approval.
10. **Evidence Graph fidelity:** only persisted relations/claim support may render; no inferred live claim graph, no replay node reconstruction, no invented relation types.
11. **Frozen artifact integrity:** showcase and evaluations are source data, not design content. Sync copies are byte-for-byte.
12. **Foundation route:** retain dev-only production `notFound()` gate and unlinked navigation state.

## 12. Contradiction and supersession log

| Earlier statement | Current source / later evidence | Disposition |
|---|---|---|
| ROADMAP M4 and the original design doc describe WebSocket `/ws/incidents/{id}` streaming. | Design doc API addendum, backend `routes/events.py`, proxies, and `event-stream.ts` implement named resumable SSE only. | Superseded before frontend consumption; SSE is authoritative. |
| Design doc lists chat, knowledge-base, evaluation, demo-live, and auth API routes as the frontend product surface. | `app/main.py`/route modules and `lib/architecture/system-map.ts` state only ingest/list/get/approve/events are real. | Aspirational / not implemented; do not design controls for them as current features. |
| M10.1 and `frontend/README.md` say the frontend has no real incident data, replay, SSE, or submission. | M10.2–M10.10 source provides live query/SSE/approval, frozen replay, evidence graph, corpus, Lab, Architecture, Engineering, and actual browser specs. | Historical milestone snapshot; README is stale and misleading as current documentation. |
| M10.2 limitation #21 says live SSE/approval had only mocked browser validation. | M10.10 records real success/failure E2E; source contains `live-real-infra-{success,failure}.spec.ts` (excluded from deterministic CI due credentials). | Superseded as a blanket claim. Keep the narrower deployed-reverse-proxy gap. |
| M10.3 / older frontend history says no real-browser visual or reduced-motion QA. | Current e2e suite includes responsive desktop/tablet/mobile, reduced-motion, console guard, and current shared reduced-motion hook. | Historical snapshot, superseded. |
| M10.10 says “4K viewport rendering was not automated-tested; no 4K Playwright project exists.” | `playwright.config.ts` defines `4k`; `e2e/responsive-4k.spec.ts` exists and passed serially in this review. | Directly contradicted by current source and runtime verification. |
| M10.2 calls shared cursor prefix reduction “no future-state leakage.” | `showcase-reducer.ts` retains complete transcript final/evaluation/forensic state after timeline truncation; both wrappers compute header lifecycle from complete history. | Current-source contradiction / open correctness defect, not superseded history. |

## 13. Safe redesign targets

These are appropriate visual/composition targets **provided the protected interfaces and tests remain true**:

- `frontend/app/globals.css` and `frontend/components/ui/*` styling primitives.
- Page composition: `frontend/app/page.tsx`, `app/investigate/page.tsx`, `app/incidents/page.tsx`, `app/lab/page.tsx`, `app/architecture/page.tsx`, `app/engineering/page.tsx`, and page-level layout around dynamic Theater routes.
- Shell presentation: `frontend/components/shell/{app-shell,top-navigation,mobile-navigation,command-palette,page-container}.tsx`; retain providers, skip link, route labels, and Foundation exclusion.
- Presentation layers in `frontend/components/{homepage,lab,incidents,architecture,engineering}/*`.
- Theater visual layout and information hierarchy in `frontend/components/theater/*`, including Evidence Graph visuals, only while continuing to consume the existing projection and preserving status/unavailability/approval behavior.
- Visual variants of `components/primitives`, `components/status`, and `components/evidence`; retain semantic mapping and visible availability reasons.

## 14. Files and areas not to change for a visual revamp

Do not change these unless a separately approved behavior/contract task requires it:

- `frontend/lib/investigation/{projection-types,event-types,event-reducer,showcase-reducer,event-stream,evidence-graph-projection}.ts`.
- `frontend/lib/api/*`, `frontend/lib/hooks/{use-incident,use-incidents,use-investigation-event-stream,use-approve-incident,use-showcase-incident,use-showcase-comparisons}.ts`, `frontend/lib/env/*`, `frontend/stores/*`, and `frontend/lib/design/semantics.ts`.
- `frontend/app/api/**` proxy routes and `frontend/app/foundation/page.tsx` production gate.
- `backend/app/domain/events.py`, `backend/app/agent/investigation/{event_payloads,graph}.py`, `backend/app/services/investigation.py`, `backend/app/api/routes/{events,incidents,alerts}.py`, repositories/checkpoint code, and approval tests.
- `showcase/**`, `frontend/public/showcase/**`, `backend/evaluations/**`, their manifests/frozen reports, and `frontend/scripts/sync-showcase-assets.mjs`. Regenerate/sync through approved artifact procedures only; never hand-edit them for copy or layout convenience.
- Contract tests: reducer, event stream, API proxy, approval, artifact integrity, semantics, and real-infra E2E. UI selector updates are possible only after preserving their behavioral assertions.

## 15. Technical risks and redesign opportunities

### Risks to resolve or consciously carry

1. **P1 data-integrity:** scrub leakage in replay final/evaluation/forensic data and current-live header status, detailed above.
2. **P1 deployment verification:** source and M10.10 validate local real infrastructure, but not SSE through a deployed reverse proxy. Do not imply production proof.
3. **P2 artifact drift:** showcase sync is manual and not part of `next build`; the public copy can lag the canonical package.
4. **P2 browser-test stability:** the 4K graph case timed out in one parallel run but passed serially. Treat 4K QA as present but concurrency-sensitive until CI trend data says otherwise.
5. **P2 accessibility coverage:** semantic/test architecture is good; automated full-page accessibility scanning is absent.
6. **P3 content/data distinction:** Architecture and Engineering pages are carefully sourced typed documentation constants, not runtime telemetry. Redesign must not visually imply real-time observability.
7. **P3 payload scale:** long evidence rendering was reviewed historically but not stress-tested at scale.

### Opportunities after contract sign-off

- Improve the shared Theater’s hierarchy without changing either reducer or truth model.
- Make source/provenance and `Maybe` unavailable reasons more legible; they are a differentiator, not empty-state clutter.
- Use the Evidence Graph’s verified-vs-unavailable distinctions as a core information architecture element, not a decorative diagram.
- Reframe Lab, Architecture, and Engineering as separate evidence-led product narratives while preserving their static/frozen authority labels.
- Modernize navigation, density, responsive composition, and motion while continuing to honor reduced motion and the existing 820 px/4K constraints.

## 16. Current verification and performance baseline

### Commands actually run in this review

| Command | Result |
|---|---|
| `pnpm typecheck` | Did not start: pnpm requested removal of an inconsistent modules directory but refused in non-TTY mode. No purge/install was performed. |
| `node_modules/.bin/tsc --noEmit` | Passed after the subsequent Next dev run regenerated malformed pre-existing ignored `.next/dev/types` output. The direct command is the package script’s underlying typecheck. |
| `node_modules/.bin/eslint .` | Passed with no output (0 errors / warnings). |
| `node_modules/.bin/vitest run` against event reducer, showcase reducer, event stream, hook, Evidence Graph projection, presentation mode, and approval panel | Passed: 7 files, 113 tests. |
| `node_modules/.bin/playwright test e2e/homepage.spec.ts --project=desktop` | Passed: 1 browser smoke. |
| `node_modules/.bin/playwright test e2e/responsive-4k.spec.ts --project=4k` | First parallel run: 6 passed, 1 timed out in `page.evaluate` while the REAL-INC-005 graph test read geometry; no visual expectation failed. |
| Same 4K graph test with `--workers=1` | Passed: 1/1. This distinguishes a parallel/dev-server timing event from a reproduced layout defect. |
| `node_modules/.bin/next build` | Passed. Turbopack compile 63 s; TypeScript 65 s; 10 static pages generated with 7 workers. Build route output matches the inventory above. |

### Performance baseline

The build just run is the current build proof; its standard output did not include parsed JS byte sizes. The most recent documented measurement is M10.10 and is historical, not re-measured here: approximately 900 KB client JS across 29 chunks, largest about 228 KB raw shared framework/vendor chunk; Lighthouse mobile-simulated performance 21–58, accessibility 94–100, best practices/SEO 100 for the sampled routes. No optimization work was done in this phase.

The current test configuration excludes `live-real-infra-*.spec.ts` by design, because it requires real FastAPI/ARQ/Atlas/Redis/Groq/OpenAI. It was not run in this review.

## 17. Unresolved questions for the redesign decision record

1. Does a timeline cursor promise a complete “as-of” forensic state, including header, completion, evaluation, and graph detail? Current prose says yes; current source does not fully achieve it.
2. Should source identity (live vs frozen replay) remain a subtle badge or become more prominent when data fidelity differs—without suggesting replay is fabricated?
3. Is the M7/M7.4 hand-transcribed evaluation baseline in Lab acceptable as a maintained presentation authority, or should a later task make it an explicit verified artifact?
4. What is the deployment platform/proxy configuration to use for a genuine SSE buffering/resume test after visual work?
5. Is an automated axe-class scan desired in Phase 1, or should existing semantic/component/browser coverage remain the acceptance boundary?

## 18. Recommended Phase 1 inputs

- Product hierarchy decisions for home, Theater, Lab, corpus, Architecture, and Engineering—not new backend feature requirements.
- A signed decision on the historic cursor contract and scope for fixing the confirmed leakage before visual work relies on it.
- Brand direction: density, editorial vs operational posture, type/image/motion direction, and desired source/provenance prominence.
- Accessibility target (at minimum retain current roles/keyboard/reduced-motion behavior; decide whether automated auditing is required).
- Responsive acceptance screenshots or design constraints for 390 px, 820 px, 1440 px, and 3840 px.
- A deployment test owner/environment for the deferred real reverse-proxy SSE check.

## Source index

Primary evidence: `docs/progress-notes.md` (M10.0–M10.10), `docs/design-doc.md`, `ROADMAP.md`, `docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md`; `frontend/app/*`, `frontend/components/{shell,status,evidence,primitives,theater}/*`, `frontend/lib/{api,hooks,investigation,homepage,lab,incidents,architecture,engineering}/*`, `frontend/stores/*`, `frontend/e2e/*`, `frontend/playwright.config.ts`, and focused Vitest suites; `backend/app/domain/events.py`, `backend/app/agent/investigation/{event_payloads,graph}.py`, `backend/app/services/investigation.py`, and FastAPI event/incident/alert routes.
