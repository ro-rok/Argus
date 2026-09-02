# ARGUS Frontend Revamp — Execution Pack

**Decision:** adopt **Causal Cartography**. It is an ARGUS-native visual system in which a deterministic, chronological field makes the *record of an investigation* legible. It does **not** map unproven infrastructure topology, causal distance, confidence elevation, or source trust as space.

This pack completes the existing companion deliverables:

- `FRONTEND_REDESIGN_ARCHAEOLOGY.md` — actual route, state, event, cursor, accessibility, and protected-contract audit.
- `FRONTEND_REDESIGN_REFERENCE_FORENSICS.md` — Kage/MengTo reference study, transfer matrix, renderer boundary, originality and performance guardrails.
- `FRONTEND_REDESIGN_CREATIVE_SYSTEM.md` — chosen design language, wireframes, component evolution map, route application, and behavior contracts.

The three documents are Parts 1–8 of the requested work; this document supplies Parts 9–13. Read all four as one decision record.

## Direction study and selection

The following alternatives were deliberately kept distinct. Scores are /10 in this order: **brand fit, usability, feasibility, originality, storytelling, operational clarity, Theater potential, developer-tool credibility, mobile adaptability, performance risk** (a high final score means lower risk).

### 1. Causal Cartography — **recommended**

**Concept/emotion:** an investigation is a calm, inspectable field of time-indexed records; it gives on-call engineers orientation without claiming omniscience. **Language/type/palette:** near-black mineral surfaces, fine rules, warm white editorial serif-free display type plus exact mono annotations; the existing cyan/violet/emerald/amber/red/gold/gray semantic roles remain authoritative. **Canvas/motion:** DOM/SVG by default, with an optional abstract WebGL field only on homepage; movement is a chapter handoff on narrative pages and a short selection response in the Theater. **Homepage:** scroll chapters turn a sourced disturbance into an evidence-led decision. **Theater:** chronological field + observation frontier + exact rail + persistent inspector. **Evidence:** deterministic SVG citations, separate structural/semantic assessments, provenance ticks. **Modes/mobile/reduced motion:** Story removes annotation density, Engineering exposes IDs/reasons; mobile is a chronological rail with in-flow detail; reduced motion snaps all states. **Performance:** strongest option because WebGL is elective. **Advantages:** directly maps to current projection and historical-cursor model; highly original relative to Kage. **Risk:** requires disciplined labeling to prevent users reading placement as causality. **Scores:** 9, 10, 9, 9, 9, 10, 10, 9, 9, 9.

### 2. Proof Ledger

**Concept/emotion:** a premium forensic casefile makes every assertion earn its source; it creates trust, deliberation, and procedural rigor. **Language/type/palette:** dense editorial tables, margin citations, ruled paper-like grid without paper skeuomorphism; high-contrast text with semantics used only for verdicts. **Canvas/motion:** no canvas; fold/reveal, selection continuity, and line-draw citations. **Homepage:** a sequence of “what can be claimed?” case pages. **Theater:** three-column dossier—timeline, assertion chain, record inspector. **Evidence:** superb claim/evidence/grounding distinction. **Modes/mobile/reduced motion:** Story becomes an annotated guided case; Engineering reveals raw provenance; mobile stacks dossier panes; reduced motion removes only reveal motion. **Performance:** excellent. **Advantages:** safest and clearest operating model. **Risks:** can feel like a sophisticated dashboard/document rather than a signature spatial product; less memorable homepage. **Originality:** not Kage-like, but must avoid generic compliance UI. **Scores:** 8, 10, 10, 7, 6, 10, 8, 10, 9, 10.

### 3. Incident Spectrum

**Concept/emotion:** an incident moves from diffuse signal to sharply bounded knowledge; it feels energetic and investigative. **Language/type/palette:** dark field with measured bands, signal traces, spectral intensity, and kinetic display typography. **Canvas/motion:** a persistent WebGL/SVG field alters density as actual records arrive; homepage camera/scroll moves through uncertainty. **Homepage:** compelling visual journey from alert noise to recovery. **Theater:** live evidence appears as separated signal bands; hypothesis evidence clusters by record class. **Evidence:** citations still need a separate exact SVG plane. **Modes/mobile/reduced motion:** Story can become cinematic; Engineering requires an alternate dense DOM view; mobile must fall back to rails; motion-off uses static bands. **Performance:** medium-to-high risk. **Advantages:** distinct and emotionally immediate. **Risks:** density, proximity, and glow can falsely imply support or causal force; too much effort shifts into renderer engineering. **Originality:** native if abstract, but close to generic “AI field” when undisciplined. **Scores:** 8, 6, 6, 8, 10, 6, 8, 7, 5, 5.

### 4. Editorial Diagnostic Instrument

**Concept/emotion:** the product feels like an elite technical journal crossed with a precision lab instrument: measured, intelligent, unhurried. **Language/type/palette:** asymmetric editorial columns, oversized factual headlines, precise captions, neutral mineral palette with semantic accents. **Canvas/motion:** DOM/SVG only; controlled scroll positioning and typography reveals. **Homepage:** long-form product argument using genuine case-study artifacts. **Theater:** improves hierarchy and reading without changing its fundamental panel model. **Evidence:** source cards and clean diagrams. **Modes/mobile/reduced motion:** Story has larger editorial summaries; Engineering expands details; naturally strong on mobile and motion-off. **Performance:** excellent. **Advantages:** fastest route to a polished, credible product. **Risks:** insufficiently radical for the Theater; spatial investigation concept stays underdeveloped. **Originality:** Kage’s editorial pacing transfers without its world. **Scores:** 8, 9, 10, 7, 8, 9, 7, 10, 10, 10.

### 5. Forensic Command System

**Concept/emotion:** an explicit operational control room foregrounds accountability, containment, and human judgment. **Language/type/palette:** modular consoles, severe mono labels, sparse color, strong approval/recovery boundaries. **Canvas/motion:** DOM/SVG only; direct manipulation, no scroll choreography in operations. **Homepage:** an incident-room walkthrough; **Theater:** strongest for actionability, with checklists, decision gates and recovery comparisons. **Evidence:** highly inspectable trail. **Modes/mobile/reduced motion:** Story simplifies worklists; Engineering is dense; mobile reduces to prioritized stack; no motion reliance. **Performance:** excellent. **Advantages:** ideal for live SRE work and safety. **Risks:** visually familiar, can become a generic SOC/dashboard, and under-communicates AI reasoning nuance. **Originality:** distinct from Kage but needs unusual layout/type to avoid commodity tooling. **Scores:** 8, 10, 10, 6, 6, 10, 9, 10, 8, 10.

**Recommendation:** use Causal Cartography as the governing spatial and truth model; borrow Proof Ledger’s evidence vocabulary, Editorial Diagnostic Instrument’s typography/pacing, and Forensic Command System’s approval boundary. Do not combine Incident Spectrum’s field metaphor into live operations unless a later proof establishes that it improves orientation without implying a relationship.

## 9. Phased implementation roadmap

| Phase | Bounded outcome | Depends on | Can parallelize with |
|---|---|---|---|
| 0 | Capture truth/visual/performance baseline and freeze authority map | None | None |
| 1 | Apply causal-cartography tokens, shell, type, and motion contracts | 0 | 4 planning |
| 2 | Recompose Investigation Theater as field + rail + inspector without state changes | 0, 1 | 4 homepage implementation |
| 3 | Restyle/augment Evidence Graph and grounding detail without changing graph policy | 2 | 5 route work |
| 4 | Build sourced editorial homepage narrative in DOM/SVG | 1 | 2, 3 |
| 5 | Bring incidents, Lab, Architecture, Engineering, and command shell into the system | 1 | 3, 4 |
| 6 | Optional, lazy homepage spatial prototype; ship only after comprehension/performance gate | 4 | 5 |
| 7 | Holistic fix-forward visual, accessibility, truthfulness, and performance QA | 1–6 | None |

**Hard gates:** Phases 2–3 may not alter reducer semantics, event types, API/SSE contracts, artifact authority, URL selection semantics, or approval mutation behavior. Phase 6 is optional; a compelling DOM/SVG experience is the baseline success condition.

## Universal execution contract

Every prompt below is intentionally self-contained. The agent must first inspect the named source files, preserve in-progress user edits, use `pnpm` only, and never report a check it did not run. No backend change is authorized. Never introduce a second investigation state model, interpolate factual values, reveal future artifacts at a historical cursor, or turn a visual relationship into an unsupported claim.

For every visual phase, capture 1440px desktop, 820px tablet, and 390×844 mobile (plus relevant scroll/cursor states); test keyboard flow, `prefers-reduced-motion`, browser console, and both normal/reverse cursor movement. Run the narrowest relevant Vitest tests continuously, then `pnpm lint`, `pnpm typecheck`, `pnpm test`, and the relevant Playwright subset before completion. Final reports must list files changed, preserved contracts, decisions, commands/results, screenshots/visual findings, performance findings, limitations, and the next phase.

## 10. Copy/paste Codex prompt pack

### Phase 0 — baseline and decision record

> Act as a Staff Frontend Engineer, SRE product designer, and frontend QA lead.  
> **Environment:** Codex App, local workspace; do not use a worktree. **Model:** GPT-5.6 Terra. **Reasoning:** high. **Context:** focused; read only named files before expanding.  
> **Objective:** establish a reproducible pre-revamp truth, visual, accessibility, and performance baseline for ARGUS—without changing production behavior.  
> **Why:** every later visual decision must be traceable to the canonical investigation model, not a prettier parallel model.  
> **Must read:** `docs/progress-notes.md` from M10.0 onward, `docs/FRONTEND_REDESIGN_ARCHAEOLOGY.md`, `docs/FRONTEND_REDESIGN_CREATIVE_SYSTEM.md`, `frontend/AGENTS.md`, `frontend/lib/investigation/{event-reducer,showcase-reducer,projection-types,evidence-graph-projection}.ts`, Theater adapters, `frontend/e2e/*theater*`, `frontend/e2e/reduced-motion.spec.ts`.  
> **Reference reading:** Kage's README/PROMPT for craft only; do not copy code, assets, scene/content, or composition.  
> **Contracts:** current selected cursor is authoritative; non-tip live projection omits snapshot data; non-tip showcase projection omits terminal artifacts; live graph lacks claim-level citation data; `Maybe<T>` unavailable reasons are user-visible truth.  
> **Work:** add or update a concise, dated baseline record with route screenshots, initial bundle/build outcome, existing test outcome, source-authority table, and a checklist of visual facts that must never be implied. Do not restyle pages.  
> **Non-goals:** dependencies, WebGL, state refactors, backend edits, performance claims based on estimates.  
> **Performance/accessibility/responsive/testing:** use the Universal execution contract.  
> **Acceptance:** a future implementer can determine source authority and reproduce each visual checkpoint from the record.

### Phase 1 — design system and shell

> Act as a Design Systems Architect and Staff Frontend Engineer for an evidence-grounded SRE product.  
> **Environment:** Codex App / local workspace. **Model:** GPT-5.6 Terra. **Reasoning:** high. **Context:** focused.  
> **Objective:** evolve the existing dark system into Causal Cartography: editorial precision on narrative pages, instrument precision on operational pages.  
> **Why:** this creates one coherent language before route-specific restyles.  
> **Must read:** Phase 0 baseline, `docs/FRONTEND_REDESIGN_CREATIVE_SYSTEM.md` §§12–17, 33–40, `frontend/app/globals.css`, `frontend/lib/design/semantics.ts`, `frontend/lib/motion/*`, typography, status, shell and navigation components/tests.  
> **Reference reading:** Kage’s negative space, active chapter response, and reduced-motion discipline—not its aesthetic.  
> **Contracts:** preserve the seven existing semantic roles and their exact authority; semantic color is never decorative; Story/Engineering remains presentation-only with SSR-safe hydration; current navigation breakpoint remains safe at 820px.  
> **Design:** introduce tokenized field/rail/annotation surfaces, exact type hierarchy, fine-rule layout, calm unavailable treatment, and motion tokens: 120–180ms micro, 180–260ms controls, 220–360ms inspector handoff, 420–700ms homepage only. No gradient, neon, glass-card proliferation, autonomous animation, or generic AI orb.  
> **Implementation:** make small, shared component/token edits; preserve all public interfaces; update visual-regression tests only for intentional change.  
> **Non-goals:** Theater layout replacement, source-of-truth changes, WebGL, new status colors.  
> **Performance:** no idle work or layout animation. **Accessibility:** focus never uses semantic color alone. **Responsive/testing/reporting:** use Universal contract.  
> **Acceptance:** shell and existing routes retain function while visibly sharing a restrained, typographic ARGUS language.

### Phase 2 — Investigation Theater signature workspace

> Act as a Senior UX Architect, creative technologist, accessibility engineer, and Staff React engineer.  
> **Environment:** Codex App / local workspace. **Model:** GPT-5.6 Terra. **Reasoning:** maximum available. **Context:** disciplined; re-read only Theater contracts.  
> **Objective:** transform the Investigation view into a DOM/SVG Causal Cartography workspace: chronology rail/field, observation frontier, exact playback, and an evidence inspector.  
> **Why:** Argus’s differentiator is helping an engineer see an investigation form while preserving operational agency.  
> **Must read:** Phase 0 baseline; Archaeology §§1–8, 11–15; Creative System §§3–11, 18–23, 34–37, 40–41; current Theater, adapters, store, playback/timeline/node/evidence/reasoning/approval/completion panels and their tests.  
> **Reference reading:** Kage’s scene handoff and active-chapter response only; its scroll-led interaction is expressly inappropriate for live operations.  
> **Contracts:** one `IncidentPresentationProjection`; reducer prefix semantics; no snapshot/future artifact at historical cursor; displayed lifecycle comes from projection; exact DOM controls own playback and approval; live SSE connection state remains distinct from lifecycle; `Maybe` reasons remain intact.  
> **Design:** horizontal axis = sequence/time; lanes = record class only; an explicit observation frontier denotes “known through this point,” never cause. Desktop retains rail and inspector; tablet docks inspector; mobile uses a single chronological rail with selected detail in flow. Story reduces annotation density; Engineering adds source/event IDs and reasons without hiding unfavorable evidence. A server-confirmed human-decision band visibly stops visual progression; verified recovery is separate.  
> **Implementation:** compose existing components around the shared projection, favor DOM/SVG, preserve direct click/keyboard/scrub interactions and URL selection. Implement local selection emphasis only; unrelated records never move.  
> **Non-goals:** new reducer/state/cache, force graph, canvas-only content, scroll-driven Theater, fabricated topology/edges/confidence gauges, backend edits.  
> **Performance:** no continuous RAF; exact values settle immediately. **Accessibility:** full keyboard selection, focus ownership and announced selection, text alternative/legend. **Testing/reporting:** use Universal contract, including initial/active/evidence/hypothesis/approval/terminal captures.  
> **Acceptance:** all existing cursor-integrity, approval, replay/live and mobile tests pass; the workspace remains fully usable with motion disabled.

### Phase 3 — Evidence Graph and grounding

> Act as an information-visualization designer and Staff Frontend Engineer specializing in safety-critical AI interfaces.  
> **Environment:** Codex App / local workspace. **Model:** GPT-5.6 Terra. **Reasoning:** high. **Context:** narrow.  
> **Objective:** restyle and augment the existing SVG Evidence Graph as a clear proof ledger without changing its deterministic projection policy.  
> **Why:** citation, structural validity, semantic support, contradiction, and policy status must be readable as different things.  
> **Must read:** Creative System §§6–9, 23, 35; Reference Forensics §§12–18; `frontend/lib/investigation/evidence-graph-*`, `structural-grounding.ts`, graph view/detail, semantic/status primitives and all evidence-graph tests.  
> **Contracts:** use only persisted claim→evidence `cites` edges; semantic V3 is available only when the artifact proves it; live incident claim graph remains unavailable/partial; unavailable is not negative; policy evaluation is current, distinct from historical execution.  
> **Design:** fixed deterministic SVG geometry; labeled citation connectors; separate assessment markers beside claims; calm broken-bracket treatment for contradicted/unsupported; provenance ticks; selected detail chain. Never encode citation as support, distance as causality, or color alone as meaning.  
> **Implementation/non-goals/performance/accessibility/testing:** preserve builder interfaces and source joins; no force layout/WebGL/new API. Retain textual alternatives, focus correspondence and mobile detail order; verify normal and historical cursor state.  
> **Acceptance:** the graph makes unavailable live claim detail explicit and every rendered edge is traceable to the selected source artifact.

### Phase 4 — homepage narrative

> Act as a Product Design Director, editorial interaction designer, and senior Next.js engineer.  
> **Environment:** Codex App / local workspace. **Model:** GPT-5.6 Terra. **Reasoning:** maximum available. **Context:** focused on homepage authorities.  
> **Objective:** rebuild the homepage as a sourced editorial sequence that teaches: disturbance → observations → investigation → claims/grounding → human decision → verified recovery → memory.  
> **Why:** Argus must communicate that it investigates rather than merely shows an incident.  
> **Must read:** Creative System §§24–26, 39–40; existing homepage components and `lib/homepage/*`; asset integrity/homepage/reduced-motion Playwright tests; M10.3/M10.10/M10.11 notes.  
> **Reference reading:** Kage's fixed visual layer, composed chapter handoff, typography, and pacing; no Kage assets/code/temple scenes/camera path/copy.  
> **Contracts:** all visible facts derive from existing accepted showcase/evaluation artifacts; use availability language when absent; no claim before its source in the depicted sequence; homepage does not pretend to be a live operational view.  
> **Design:** editorial chapters, active section rail, structural diagrams and evidence fragments; plenty of negative space; primary CTA enters a real replay. Use DOM/SVG first. Storytelling may simplify density but must retain failures/limitations.  
> **Implementation:** retain server-rendered content and existing lazy section boundaries where useful; update source provenance in content data.  
> **Non-goals:** generic SaaS card funnel, auto-playing decoration, required WebGL, fake KPI claims.  
> **Performance:** no below-fold eager visual runtime; lazy/visibility-gated enhancements. **Accessibility/responsive/testing/reporting:** Universal contract plus several scroll positions.  
> **Acceptance:** a first-time visitor can accurately explain the approval boundary and difference between evidence, claim, and verified recovery.

### Phase 5 — remaining routes

> Act as a Design Systems Architect and Senior Frontend Engineer.  
> **Environment:** Codex App / local workspace. **Model:** GPT-5.6 Terra. **Reasoning:** high. **Context:** route-by-route only.  
> **Objective:** apply Causal Cartography consistently to `/incidents`, `/lab`, `/architecture`, `/engineering`, `/investigate`, navigation, and the internal foundation surface.  
> **Why:** the new identity must amplify existing evidence rather than flatten the product into one dashboard.  
> **Must read:** Archaeology route/component authority maps; Creative System §§27–34, 40–41; each route’s components, data authorities, and E2E tests.  
> **Contracts:** preserve artifact integrity and existing filters/deep links; Lab keeps measured limitations; Architecture stays a model/explainer, not claimed live topology; Engineering remains historical/provenance material; Foundation stays development-only.  
> **Design:** corpus as indexed case files; Lab as an evidence review table/inspection environment; Architecture as a bounded system map; Engineering as an implementation journey. Reuse semantic/annotation language, not a new page-specific palette.  
> **Non-goals:** backend integration changes, new remote data, rewriting validated content, dense decorative graphing.  
> **Performance/accessibility/responsive/testing/reporting:** Universal contract.  
> **Acceptance:** navigation, command palette, all route tests and narrow layouts pass; every route identifies its source authority and any unavailable data honestly.

### Phase 6 — optional spatial enhancement proof

> Act as a WebGL performance engineer, creative technologist, and accessibility-first frontend architect.  
> **Environment:** Codex App / isolated worktree preferred. **Model:** GPT-5.6 Terra. **Reasoning:** maximum available. **Context:** narrowly scoped.  
> **Objective:** prove or reject a lazily loaded homepage-only Causal Field progressive enhancement.  
> **Why:** WebGL is justified only if it improves comprehension beyond the completed DOM/SVG homepage.  
> **Must read:** Reference Forensics §§15–19; Creative System §§25–26, 36–37; Phase 4 implementation/baseline.  
> **Contracts:** projection snapshot in, local camera/view config out; no event/cache ownership; no operational Theater, approval, raw evidence text, or graph authority on canvas.  
> **Design/implementation:** prototype a low-complexity abstract field derived from chronology/record class—not topology. Build a full DOM/SVG equivalent and static fallback first; lazy-load only after interaction. Run an A/B comprehension test or explicit task comparison.  
> **Non-goals:** borrowed scenery/shaders/assets, Three.js in app shell, particles/weather, always-running loop, WebGL on mobile by default.  
> **Performance:** meet preliminary caps: DPR 1.5/1.25/1–1.25; ≤250k/150k/80k triangles; ≤100/60/45 draw calls; ≥55/45/30 median FPS; zero dynamic shadows/idle work; suspend/tear down offscreen/hidden.  
> **Accessibility/responsive/testing/reporting:** WebGL context loss, reduced motion, high zoom, DOM controls and text equivalence are mandatory.  
> **Acceptance:** ship only with measured comprehension benefit and all budgets; otherwise delete/reject the prototype and document why.

## 11. Targeted Claude Code secondary prompts

Use Claude Sonnet 5 (high effort) only as an independent reviewer after Codex Phase 2 and 4: “Review this ARGUS Theater/homepage change against the named archaeology and creative-system documents. Find truthfulness, temporal-prefix, accessibility, responsive, and visual-hierarchy regressions. Do not refactor; provide concrete file/line findings and test additions.”

Use Claude Opus 5 only after a Phase 2 regression that Codex cannot resolve: “Independently diagnose this reducer/projection/cursor rendering failure. Preserve the single projection authority and propose the smallest fix with tests.”

## 12. Final heavyweight Codex QA/fix prompt

> Act as a Staff Frontend Engineer, Creative Director, WebGL Performance Engineer, Accessibility Engineer, and QA Lead. **Environment:** Codex App / local. **Model:** GPT-5.6 Terra. **Reasoning:** maximum available. **Context:** read the four redesign decision-record documents plus changed files only.  
> Audit the finished ARGUS revamp and **fix** every safe, scoped issue found. Verify against actual source authority: no future data at historical cursors; no duplicated state; no fabricated graph edges/topology/causality/confidence; structural grounding, semantic support, citations, contradictions, policy evaluation, human approval, recovery, and unavailable are never conflated. Inspect both replay and live partial states.  
> Perform six passes: structure, composition, motion, polish, performance, visual QA. Use browser screenshots at 1440, 820, and 390×844; capture homepage chapter states and Theater initial/active/evidence/hypothesis/approval/terminal/Evidence Graph states. Test keyboard-only, focus, screen-reader semantics where practical, reduced motion, high zoom, reload-at-depth, reverse scrub, WebGL unavailable/context-loss if present, console errors, and slow-device performance. Run lint, typecheck, unit suite, relevant Playwright suites, and production build. Fix within frontend scope only; do not weaken tests or rewrite historical artifacts. Final report: files changed; findings and fixes; tests/commands/results; screenshots; measured performance; remaining known limitations; scorecard result.

## 13. 100-point success scorecard

| Criterion | Points | Full-credit condition |
|---|---:|---|
| Product clarity | 10 | Visitor understands investigation vs monitoring and its limits |
| Visual originality | 10 | Recognizably ARGUS; no reference-derived world or composition |
| Homepage | 10 | Sourced, chaptered, memorable and comprehensible |
| Investigation Theater | 15 | Fast, direct, cursor-safe operational workspace |
| Evidence comprehension | 10 | Claim/citation/support/contradiction/unavailable are distinct |
| Motion | 5 | Purposeful, state-bound, reduced-motion complete |
| Usability | 10 | Keyboard, selection, inspection, playback and approval remain direct |
| Performance | 10 | Measured budgets pass; no idle visual cost |
| Accessibility | 8 | Semantic DOM/SVG equivalence and responsive focus behavior |
| Responsive design | 5 | 1440/820/390 are designed, not merely shrunk |
| Engineering quality | 4 | Contracts, tests, dependencies, and docs are disciplined |
| Backend truthfulness | 3 | No fabricated/future/merged state or semantic overclaim |

- **<70:** unacceptable—truth, usability, or core responsiveness is compromised.
- **70–79:** functional but not special—correct foundation, weak composition or craft.
- **80–89:** strong—clear, distinctive, robust; a credible premium developer tool.
- **90–94:** exceptional—signature Theater and homepage, proven operational discipline.
- **95+:** portfolio/award quality without sacrificing operational usability or truthfulness.
