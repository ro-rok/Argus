# ARGUS Reference Forensics

**Scope.** Phase 1 research only. This report changes no frontend, backend, showcase artifact, dependency, token, route, or test. It is a decision layer for a later Creative System Specification.

**Authority and method.** Current source and tests were inspected before design documents. The relevant current implementation is `frontend/lib/investigation/projection-types.ts`, `event-reducer.ts`, `showcase-reducer.ts`, and the Theater wrappers. The latest applicable M10 notes and `docs/FRONTEND_REDESIGN_ARCHAEOLOGY.md` were then used as corroborating context. Five local reference archives were inspected read-only under `.references/`; each is an exported archive without its `.git` directory, so a source commit cannot truthfully be recovered. “Study-only” means technique may be described but source, imagery, copy, geometry, and signature composition must not be reused.

## 1. Executive conclusion

ARGUS should adopt **Causal Cartography** as an information-space system, not as a literal topology map and not as a decorative graph. Its strongest design opportunity is a calm, inspectable field that lets a person see what is known at a selected historical cursor, what kind of relationship has actually been persisted, what remains unavailable, and where a human decision boundary sits. The field must derive its geometry from the canonical `IncidentPresentationProjection` and the existing authoritative evidence-graph projection; it must never derive truth from spatial arrangement.

The most useful reference lesson is shared across Kage, Towers, the Skills guidance, and mature ThreeUI renderers: keep one **exact semantic state** and a separately bounded **smoothed visual state**. ARGUS already has the former: the live durable-event prefix or frozen replay prefix reduces to `IncidentPresentationProjection`. A later visual layer may interpolate between two already-authoritative presentation states, but must not own investigation state, alter the selected cursor, or display information that the prefix withholds.

The strongest things to reject are equally clear: Kage’s place-specific nocturnal pilgrimage, Towers’ high-cost architectural spectacle and persistent effects, Sylva’s botanical/pollen “living world” ambience, and Sketchbook’s literal paper physicality. They are memorable because they belong to their subjects. In ARGUS they would falsely imply agency, causality, or certainty and would compete with operational reading.

**Verdict:** adopt the underlying discipline—deterministic temporal orchestration, semantic DOM around a bounded visual layer, responsive recomposition, and interactions that settle—while keeping ARGUS’s geometry, annotation, palette semantics, copy, and story order product-specific.

## 2. Reference versions

| Project | Local path | Commit SHA | License / reuse status | Assigned role |
| --- | --- | --- | --- | --- |
| Kage | `.references/kage-main` | **Unavailable:** supplied archive has no `.git` directory | No root license file found; README does not grant ARGUS reuse. Study-only. Bundled Three.js retains its own license only. | Continuous composition and DOM/canvas staging reference |
| MengTo Skills | `.references/Skills-main` | **Unavailable:** supplied archive has no `.git` directory | Root `LICENSE` is MIT. Read the relevant skill files as guidance; do not copy their demos’ art direction or third-party material. | Design review checklists, native-scroll and operational-product guardrails |
| ThreeUI | `.references/threeui-main` | **Unavailable:** supplied archive has no `.git` directory | Root `LICENSE` is MIT; `ASSET-LICENSES.md`, `FONT-LICENSES.md`, and `THIRD_PARTY_NOTICES.md` require asset-level review. Component-source patterns may be adapted selectively; assets are not blanket-cleared. | Product-shell interaction craft and isolated renderer lifecycle |
| Sylva | `.references/sylva-main` | **Unavailable:** supplied archive has no `.git` directory | README explicitly grants no reuse/redistribution rights for Sylva code, design, or artwork. Only bundled Three.js (MIT) and Lexend (SIL OFL 1.1) have local third-party licenses. Study-only. | Bounded local spatial response and deterministic visual-layout reference |
| Towers | `.references/towers-main` | **Unavailable:** supplied archive has no `.git` directory | README says no license is granted for reuse/redistribution of Towers code or artwork; bundled Three.js notice remains MIT. Study-only. | Deterministic timeline orchestration and measured rendering tradeoffs |
| Sketchbook | `.references/sketchbook-main` | **Unavailable:** supplied archive has no `.git` directory | No root license file found. README attributes an upstream concept but grants no ARGUS reuse rights. Study-only. | Direct-manipulation mechanics and coordinate-space separation |

The missing Git metadata is a reproducibility limitation, not a zero SHA or an assumed `main` revision. If exact reference versions later matter, acquire the original repositories with their Git histories and record `git rev-parse HEAD` before Phase 2.

## 3. Kage findings

Kage is supplied as a static archive whose principal implementation is its large `index.html`, accompanied by `README.md`, `PROMPT.md`, and local assets. It demonstrates the useful structural idea of one persisted Three.js world staged into successive compositions while ordinary document content controls narrative progression. Its `README.md` frames the experience as an interactive five-chapter night walk; that specific cultural/spiritual premise, environmental geometry, nocturnal mountain composition, and art are not transferable.

### What transfers

- **One world, multiple compositions.** Preserve a bounded scene/world and change camera, foreground ownership, contrast, and selected landmark rather than swapping unrelated scenes. For ARGUS, this can mean one causal field whose exact authoritative prefix changes, not five unrelated “AI dashboard” illustrations.
- **Semantic conductor versus presentation damping.** The useful distinction is exact input position/state versus visually eased camera/atmosphere state. Apply it to a selected historical cursor and projected records, never to data reduction.
- **Layered depth.** Foreground annotation, a midground information field, and a quiet depth plane can make spatial orientation easier. In ARGUS, foreground is a semantic inspector/annotation rail, midground is an explicitly scoped evidence or timeline field, and background is non-semantic orientation only.
- **Native document flow.** The local Skills derivative `build-threejs-scroll-worlds/SKILL.md` makes the requirement explicit: native, reversible scroll is the conductor; wheel deltas are not story state. This is suitable for an editorial homepage, not Theater controls.
- **Composed responsive endpoints.** The same reference guidance requires independently authored mobile camera endpoints rather than scaling the desktop view. This applies if ARGUS eventually introduces a homepage field.

### What does not transfer

Do not take Kage’s Kyoto/temple/mountain semantics, gates, mist-as-mystery, ritual chaptering, night-walk pacing, dominant central landscape landmark, or its recognizable five-chapter composition. ARGUS needs a sober investigation grammar where absence and contradiction can be more visually important than spectacle. A persistent WebGL world is also not warranted in the operational Theater merely because Kage makes it compelling in an editorial experience.

### Implementation implication

If approved in Phase 2, restrict Kage-derived principles to a lazily loaded homepage Causal Field or a bounded, optional Theater subview. The field receives an immutable projection snapshot plus view state; the React/Query/store architecture remains the sole owner of semantic state. It needs exact reload/fast-scroll/reverse-scroll behavior, viewport-specific compositions, a static poster, hidden/offscreen suspension, and no cursor interception.

## 4. MengTo Skills findings

The supplied MIT Skills repository contains the requested relevant files: `agent-skills/codex/audit-reference-originality/SKILL.md`, `ui/design-first-ui-prompting/SKILL.md`, and the web-design `scroll-world-storytelling`, `build-threejs-scroll-worlds`, `webgl-landing-steering`, `editorial-tech`, `operational-enterprise-ai`, and `animation-systems` skills. The following is a selective extraction, not a blanket adoption of their recommendations.

| Skill | Principle / technique | Applicability to ARGUS | Danger of misapplication | Phase-2 implication |
| --- | --- | --- | --- | --- |
| `audit-reference-originality` | Treat similarity as evidence; separately inventory text, assets, layouts, motion, and history. | High: use it as a release gate for any new field or visual motif. | Calling a broad visual genre “copying” without evidence. | Maintain an ARGUS visual provenance ledger and run the originality test in section 19. |
| `design-first-ui-prompting` | Prompt/specify as a system: goal, hierarchy, layout, type, material, constraints, and exclusions. | High for the future Creative System Specification. | Treating a prompt card as a substitute for product facts. | Make each new visual surface declare authority, audience, state, and exclusions first. |
| `scroll-world-storytelling` | Pick one primary renderer—video, Three.js, or HTML/data—and retain native reversible scroll. | Medium: helpful for homepage narrative. | Mixing three rendering modes or turning a data story into cinematic decoration. | Homepage should choose DOM/SVG unless a spatial question demonstrably needs a field. |
| `build-threejs-scroll-worlds` | One persistent world; exact scroll conductor plus damped render state; explicit camera/interaction/performance ledgers. | Medium: strong systems discipline, not an art direction. | Building a large permanent “world” without a user-comprehension job. | Any WebGL prototype requires a scene, interaction, performance, and fallback ledger. |
| `webgl-landing-steering` | Choose one WebGL lane; protect copy clarity and conversion. | Medium: use the “subtle depth field” lane only if earned. | A technically impressive hero that hides operational proof. | Limit homepage ambient depth to one controlled metaphor and one accent family. |
| `editorial-tech` | Strong reading hierarchy, labels, and deliberate negative space. | High. | Mistaking editorial restraint for generic oversized type. | Use a forensic typographic hierarchy: finding, source/sequence annotation, interpretation, action. |
| `operational-enterprise-ai` | Show system boundaries, approvals, exceptions, audit, and rollback before claims. | Very high; it aligns directly with ARGUS’s backend contracts. | Turning every surface into sales proof or hiding the unfavorable case. | Keep human approval, unavailable information, failed grounding, and recovery visibly first-class. |
| `animation-systems` | Motion must explain hierarchy, feedback, attention, or continuity; prefer transform/opacity and settled reduced-motion states. | High. | Adding “polish” to unknown, failure, or approval states and making them appear positive. | Establish a constrained motion token set and a motion taxonomy before any implementation. |

The important conclusion from these skills is not “use Three.js.” It is that a clear product decision must select the smallest rendering mode that preserves truth, reading, and fallback. That points strongly to DOM/SVG as ARGUS’s default.

## 5. ThreeUI findings

ThreeUI is an MIT-licensed component application, not a recommended visual identity for ARGUS. Its `src/App.tsx` keeps navigation, search dialog, responsive sidebar, selected route, and theme handling as small explicit controls; `src/components/SearchDialog.tsx`, `Sidebar.tsx`, and `ThemeButtons.tsx` demonstrate composition and control ownership. The browse screen (`src/components/BrowsePage.tsx`) uses focus to begin a preview only when reduced motion is not requested. Its isolated renderer examples include a notably useful lifecycle pattern in `src/shaders/condensation/CondensationBackground.tsx`: `ResizeObserver` resizes, `IntersectionObserver` gates activity, `document.hidden` suppresses frames, and cleanup cancels RAF, disconnects observers, and disposes the renderer. `src/shaders/typography-vortex/typographyVortexRenderer.ts` follows the same visible-and-document-visible scheduling pattern.

Recommended patterns, selected for ARGUS rather than copied wholesale:

1. A command palette that searches incidents, evidence identifiers, routes, and documented commands—with availability-aware results rather than invented global search.
2. A contextual evidence inspector that retains the field’s context while changing the detail region, not a modal that loses cursor position.
3. Explicit Story / Engineering view switcher with a stable underlying projection and keyboard-visible state.
4. URL-backed, shareable evidence-claim selection where an authoritative graph exists; retain current behavior in `evidence-graph-view.tsx`.
5. A responsive inspector that becomes an in-flow disclosure below 1024px rather than a permanently squeezed right rail.
6. Search and filter controls that expose clear labels, result counts, focus handling, empty states, and no preview autoplay under reduced motion.
7. Focus/hover/pressed microinteractions that are brief, local, and semantic—not an ambient glow language.
8. Isolated live renderers that cannot leak RAF, observers, canvas contexts, or styling into the app shell.
9. Route-level/lazy loading for any WebGL feature so the common product shell remains free of its renderer bundle.
10. Variant controls as a way to reveal state differences, not as a gallery of arbitrary visual treatments.

Do not turn ARGUS into a component catalog, copy its gallery imagery/shader demos, import a theme palette, or make preview behavior a substitute for evidence. MIT source reuse must still avoid recognizable final presentation and separately respect the repository’s asset/font notices.

## 6. Sylva findings

**Evidence inspected.** The intended archive is now present at `.references/sylva-main`. Its root `README.md`, `index.html`, `licenses/THREE-LICENSE.txt`, `licenses/LEXEND-OFL.txt`, and isolated WebGL2 button documents in `sylva-assets/` were inspected. The archive has no `.git` directory, so no commit SHA is recoverable. The README explicitly withholds permission to reuse the Sylva code, design, and artwork; the local MIT and SIL OFL files cover only the bundled Three.js runtime and Lexend font. Sylva is therefore **study-only**.

Sylva is an art-first, editorial conservation landscape. Its root/arch geometry, botanical imagery, local moss parting, pollen, moth/butterfly behavior, composition, and liquid-metal controls are distinctive identity and are not transferable. Its systems reveal a narrower lesson: deterministic base composition and **bounded, one-object local response** can make focus feel precise without requiring global scene movement.

### Spatial responsiveness: source finding and ARGUS translation

Sylva writes pointer coordinates in hero-relative NDC only for fine non-touch pointers (`index.html:820–912`) and raycasts that coordinate against one plane each frame (`:3364–3385`). The hit is transformed separately into near and far root-local coordinates; its uniform is exponentially eased, and a missing/reduced-motion pointer is moved to an out-of-range sentinel. The moss vertex shader applies squared smoothstep falloff inside a declared local radius (`uMouseR` 1.20/1.40), moving only a blade’s own geometry tangentially away from the cursor and slightly down (`:1930–2050`). The source is explicit that this is a local “parting,” not a global rearrangement.

| Sylva technique | Transferable principle | ARGUS translation | Semantic risk | Implementation constraint |
| --- | --- | --- | --- | --- |
| Hero-relative raycast becomes per-group local coordinates, then eases into a bounded shader radius | A response can have a strictly local coordinate frame and falloff | A selected authoritative record may receive a short depth/outline displacement in its own representation | Neighbour motion can look like relationship, attraction, or support | Only the selected record’s rendering changes. All unrelated record positions, edges, color, and opacity remain fixed. |
| `uMouse` is set out of range when no pointer is live | Absence should resolve to a neutral rest state | On blur, pointer exit, selection clear, or reduced motion, return the selected representation to its base layout | Slow return can imply a persistent state change | Settle within 180–260ms; reduced motion is immediate. |
| Coarse/touch pointer excludes parallax and dock hover | Pointer affordances need input-specific substitutions | Pointer focus may supply a weak preview only on fine pointers; keyboard focus and selection receive the same non-geometric outline/inspector correspondence | Hover-only meaning excludes keyboard/touch users | Never make pointer position semantic. Tap/keyboard selects via DOM control. |

For ARGUS, **selection** is the only qualified trigger for a short local depth separation. Keyboard focus may provide a non-moving outline/inspector preview. Pointer focus may provide the same outline only on fine pointers. Cursor movement alone should not deform the field: it has no investigation meaning and would add noise. Nearby records must never shift, bend, emit, brighten in sympathy, or become linked.

### Procedural determinism

Sylva’s root/arch/undergrowth base is deterministic: the local `rng` begins from a fixed integer seed (`index.html:1299–1318`), with deterministic `hash2`, value noise, and FBM, and is then used for swept limbs, offshoots, blades, ferns, and flowers. This is not complete runtime determinism: ambient motes at `:2635–2643` use `Math.random()`, and interactive pollen/butterfly behavior has time-dependent/random portions. The correct finding is therefore **deterministic base composition with non-deterministic ambience**, not “the whole scene is deterministic.”

ARGUS should use deterministic base placement if, and only if, a Causal Field prototype is approved: `stableRecordIdentity + sourceHistory + compositionMode + breakpoint` should produce the same base arrangement. This supports comparison across scrub, reload, Story/Engineering mode, deep links, screenshots, and human discussion. It must not encode causal distance, confidence, or semantic support; the deterministic placement is an orientation aid and must be explained by the legend/inspector rather than inferred from proximity.

### Animation ownership and lifecycle

Sylva has one shared page RAF: `startTick()` starts an unconditional recursive loop and `tick()` drives dock springs, CSS parallax, and `renderFrame()` while a renderer exists (`index.html:835–871`). It rounds CSS values so idle style writes stop, but it does **not** stop the RAF or renderer. The main scene has no `visibilitychange`, `IntersectionObserver`, `cancelAnimationFrame`, renderer disposal, or teardown path. It disposes its temporary scan wire geometry after the introductory scan (`:3398–3418`), which is good local cleanup, but not a lifecycle model ARGUS should adopt. The embedded isolated liquid-metal button studies are also continuously scheduled; they cap genuinely idle drawing at 30Hz and provide a static reduced-motion signature, but still call RAF recursively.

ARGUS should keep a single shared scheduler **per mounted optional field**, not a global page RAF and not one loop per record. It should render only while a semantic transition, selection settle, or explicit interaction is active; cancel/stop when settled; suspend on hidden/offscreen; and dispose all GL resources/listeners on unmount. This is stricter than Sylva because ARGUS is operational software.

### HTML/canvas composition, responsiveness, reduced motion, and fallback

Sylva strengthens the existing ARGUS DOM/SVG/WebGL recommendation. It places ordinary HTML/CSS content around a transparent canvas with deliberate stacking and pointer boundaries, and its README says layout/core content remain when the main scene fails. `index.html:1294–1297` calls `ready()` and returns when Three.js is absent; build errors are caught at `:3438–3445`, while the earlier HTML remains. The source does not implement a richer scene-specific fallback or context-loss recovery, so ARGUS must still supply one.

On narrow screens (`max-width:900px`, `:585–620`), Sylva changes from a fixed composition to a single-column, in-flow stage, removes dock labels while preserving at least 44px targets, uses different root landmarks, and its `build()` reduces near/far moss from 190k/60k blades to 70k/20k (`:2520–2584`). Fine-pointer-only hover disappears. This supports ARGUS’s 390×844 recommendation: recompose to an in-flow chronological rail and inspector, eliminate hover dependence, and prefer SVG/DOM over merely shrinking a desktop field.

At reduced motion, CSS transitions, transforms, portal reveals, and scene-entry effects are removed (`:573–582`); JavaScript disables parallax and dynamic wind/scan/spray/butterfly behavior while rendering the scene in a settled configuration (`:820`, `:2592–2602`, `:3371–3429`). This is directionally right. ARGUS must additionally ensure the exact selected historical projection—not merely similar content—remains present in its settled DOM/SVG composition.

### Performance finding

Sylva makes rich local response efficient through instanced blade geometry, shader-side deformation, one raycast reused by moss/butterfly/spray, typed-array updates only when spray particles respawn, a DPR cap of 2 desktop / 1.6 small, and a substantially reduced narrow-screen scene. Its README documents up to 250k instanced blades; current source configures 190k near + 60k far on desktop, 70k + 20k on small screens. These are art-first densities, not ARGUS targets. The useful ARGUS conclusion is to favor a stable, bounded, selected-object effect over per-record CPU animation, and to retain the stricter budgets in section 18.

## 7. Towers findings

Towers is a self-contained static HTML study. Its `README.md` documents a single time variable that drives construction, camera, weather, lighting, cut plane, and progress. The implementation creates one `THREE.WebGLRenderer` at `index.html:2019`, caps renderer DPR at 2 in `layout()` (`:2911–2929`), uses a 4.40-second exact duration with `applyTime()` (`:2954`, `:3019`), exposes pointer scrubbing (`:3321–3325`), maintains a `requestAnimationFrame` loop (`:3347–3362`), and includes desktop/touch controls. Its README reports a finished frame of 1.31M triangles in 18 draw calls, with 104,000 grass blades and 2,400 stones; these numbers prove a considered art-first tradeoff, not an ARGUS budget. It enables shadows and dynamic weather and only uses `visibilitychange` for audio resume, not to suspend rendering.

### Transferable findings

- **Exact time drives many layers.** A single exact temporal state can coordinate cursor marker, timeline labels, available-prefix boundary, selected evidence visibility, inspector copy, and a restrained visual overlay. This mirrors ARGUS’s `projectLiveWindow()` and `selectShowcaseReplayWindow()` without creating a second truth model.
- **A state frontier can be useful.** Reinterpret the rising cut plane as an original, non-architectural **observation frontier**: a quiet temporal boundary that distinguishes events/evidence represented in the current prefix from items not yet observed. It must have a text label, be gated to the existing sequence, and never imply why an item is below/above it.
- **Parameterized variations over shared mechanics.** Story and Engineering modes can change emphasis and annotation density while reading the same projection. They must not create distinct conclusions.
- **Responsive rearrangement.** Towers changes controls and interaction for phone rather than merely scaling the scene. ARGUS should likewise collapse spatial depth into a timeline/inspector sequence on phone.
- **Geometry and draw-call discipline.** Its use of shared/instanced work demonstrates the right question—measure cost per visual benefit—even though its scale is unsuitable for a workplace investigation app.

### Rejections

Reject tower/building/construction metaphors, cut masonry/scaffolding imagery, cultural motifs, weather spectacle, soundscape, 1.31M-triangle scale, and an unconditional animation loop. The observation frontier must not literally resemble a clipping plane or construction progress. It must be an ARGUS-specific cartographic notation, preferably DOM/SVG first.

## 8. Sketchbook findings

Sketchbook’s static `index.html` is a useful direct-manipulation study and a non-transferable cultural/artistic design. Its README and source show: pointer capture on a dragged page (`index.html:779–815`), velocity-informed commit/cancel (`:791–810`), a requestAnimationFrame loop scheduled only while spring/view/loupe work exists (`:694–721`), a magnifier rendered in a separate coordinate context (`:893–955`), coarse-pointer removal of the loupe, tap-to-turn fallback, and reduced-motion turns that settle directly (`README.md`; `:562`, `:828`).

Transfer only the interaction mechanics:

- **Active-object ownership:** one drag owns one control; no camera parallax, scrub gesture, or selection transition competes for it.
- **Separate coordinate spaces:** a detail lens/inspector can preserve the spatial field’s context while independently framing selected evidence. This is a layout/ownership lesson, not an invitation to copy a circular brass magnifier.
- **Velocity commit/cancel:** useful for a non-critical, local timeline scrub only if it is deterministic, reversible, accessible by keyboard, and never bypasses exact selected cursor state. It is not suitable for approval, dismissal, or a destructive action.
- **Interactions settle:** animation stops once the object reaches rest. This is particularly valuable for an operational app.
- **Touch substitution:** compact/touch layouts should expose direct timeline controls and in-flow detail rather than relying on desktop hover or drag.

Do not borrow books, leaves, paper bending, watercolor, brass, botanical ornament, Singapore material, page-flip choreography, or the literal magnifier styling.

## 9. Cross-reference principles

The following patterns recur independently in the useful local sources and are appropriate only with ARGUS constraints:

1. Keep exact semantic state distinct from smoothed/presentational state.
2. Let one conductor coordinate multiple presentation layers; do not create many competing clocks.
3. Keep ordinary semantic DOM for narrative, controls, labels, and fallback.
4. Use a persistent local visual context where continuity aids orientation; do not replace scenes gratuitously.
5. Preserve native scrolling and direct, reversible controls; do not hijack the wheel.
6. Author responsive recomposition and interaction substitution rather than uniform shrinking.
7. Treat reduced motion as a settled equivalent state, not merely slower animation.
8. Gate rendering/animation by visibility and stop work at rest.
9. Make local interaction subordinate to global temporal progression.
10. Budget device pixel ratio, geometry, draw calls, and transfer before polishing effects.
11. Separate focus/selection from semantic relationship.
12. Keep a specific product job for every visual effect; delete effects justified only by impressiveness.
13. Make any spatial focus response bounded to the selected object; a local response is not permission to animate its neighbours.

## 10. Reference matrix

| Reference | Technique | Why it works there | Transferable principle | Potential ARGUS use | Product benefit | Truth / semantic risk | Accessibility risk | Performance risk | Mobile implications | Originality risk | License / reuse status | Recommendation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Kage | Persistent world | Geography makes continuity meaningful | One stable spatial context | Homepage field only | Narrative orientation | Field can look like topology | Canvas-only reading | Medium | Authored alternate composition | Medium | Study-only | ADAPT CAREFULLY |
| Kage | Native scroll conductor | Reading advances a journey predictably | Exact input is reproducible | Homepage chapters | Reversible story | Scroll is not incident truth | Low with DOM | Low | Keep normal scroll | Low | Study-only | ADOPT PRINCIPLE |
| Kage | Damped camera | Adds cinematic continuity | Smooth presentation, exact state | Optional field transition | Reduces abruptness | Damping must not delay data | Motion sensitivity | Medium | Snap/reduce depth | Low | Study-only | ADAPT CAREFULLY |
| Kage | Fore/mid/background staging | Establishes depth and focus | Explicit layer ownership | Inspector / field / quiet background | Reading hierarchy | Depth suggests rank or causality | Text contrast | Low–medium | Flatten layers | Medium | Study-only | ADAPT CAREFULLY |
| Skills | Renderer selection | Avoids mixed-media incoherence | Use smallest credible renderer | Choose DOM/SVG by default | Reliability | Decorative WebGL | Low | Low | DOM-first works | Low | MIT guidance | ADOPT PRINCIPLE |
| Skills | Scene ledger | Makes authored state explicit | Declare state and budgets first | Phase-2 visual spec | Testability | Incomplete data ledger | Low | Low | Per-viewport entry | Low | MIT guidance | ADOPT PRINCIPLE |
| Skills | Operational proof | Trust comes from boundaries | Show approval, exception, recovery | Theater and homepage | Operational confidence | Marketing gloss hides failure | Low | Low | In-flow disclosures | Low | MIT guidance | ADOPT PRINCIPLE |
| Skills | Originality audit | Evidence defeats vague similarity claims | Review references/copy/assets/motion | Design gate | Prevents accidental copying | False legal conclusion | None | None | N/A | Low | MIT guidance | ADOPT PRINCIPLE |
| ThreeUI | Command search | Fast access across catalog | Keyboard-first contextual retrieval | Command palette | Agency | Search results may imply availability | Focus management | Low | Full-screen dialog on phone | Low | MIT source; assets review | ADAPT CAREFULLY |
| ThreeUI | Responsive sidebar | Explicit mobile navigation state | Recompose controls | Inspector drawer/disclosure | Reachability | None | Focus return needed | Low | In-flow inspector preferred | Low | MIT source; assets review | ADOPT PRINCIPLE |
| ThreeUI | URL-backed selection | Deep links preserve state | Share selection, not a new model | Claim/evidence inspection | Collaboration | Invalid URL must fail closed | Announce selection | Low | Same URL semantics | Low | MIT source; assets review | ADOPT PRINCIPLE |
| ThreeUI | Isolated renderer lifecycle | Demos avoid work when hidden | Visibility-gated RAF and cleanup | Any optional canvas | Battery/perf safety | Stale canvas view | Fallback needed | Medium | Disable on constrained device | Low | MIT source; assets review | ADOPT PRINCIPLE |
| ThreeUI | Focus-preview guard | Hover is optional | Focus gives equivalent, reduced motion settles | Evidence row preview | Comprehension | Preview could imply truth | Keyboard clarity | Low | Tap to open | Low | MIT source; assets review | ADAPT CAREFULLY |
| ThreeUI | Microinteraction discipline | Controls feel precise | State-local feedback | Tabs, scrub, disclosure | Confidence | Glowing status semantics | Focus contrast | Low | Larger targets | Low | MIT source; assets review | ADOPT PRINCIPLE |
| Sylva | Fixed-seed base generation | An authored landscape remains stable between loads | Deterministic base layout supports orientation | Optional field arrangement by record identity and composition mode | Reload/scrub comparison | Placement may be read as causality | Text/legend needed | Low | Same deterministic rule, simpler layout | Low | Study-only | ADOPT PRINCIPLE |
| Sylva | Shader-local pointer falloff | Moss parts only near the pointer | Bounded response stays local | Selected-record depth/outline settle | Focus orientation | Nearby motion implies support/relation | Must have DOM selection equivalent | Low–medium | Do not use pointer deformation | Medium | Study-only | ADAPT CAREFULLY |
| Sylva | Single shared continuous RAF | Coordinates rich editorial motion | One owner is better than competing loops | Per-field scheduler ownership | Fewer timing races | Ambient movement suggests activity | Motion sensitivity | High while idle | Disable field / settle | Low | Study-only | REJECT FOR ARGUS |
| Sylva | Mobile recomposition and density cut | Subject stays legible under a new composition | Substitute layout and input, reduce cost | Mobile timeline/inspector with no hover | Comprehension | Simplification could hide negative state | Ensure same source facts | Medium | DOM/SVG first at 390px | Low | Study-only | ADOPT PRINCIPLE |
| Sylva | Pollen, wind, living response | Makes a conservation scene feel alive | None for ARGUS | None | None | Implies sentience/relationships | Distracting | High | Remove | High | Study-only | REJECT FOR ARGUS |
| Towers | Single exact timeline | Construction stages share one time | One exact cursor orchestrates views | Historical prefix field | Temporal understanding | Frontier can imply causality | Label/keyboard need | Low–medium | 2.5D timeline | Medium | Study-only | ADOPT PRINCIPLE |
| Towers | Moving cut plane | Visually distinguishes built/not built | Explicit known/not-yet frontier | Observation frontier prototype | As-of comprehension | Appears as a claim boundary | Must have text equivalent | Medium | Simplify to SVG | Medium | Study-only | PROTOTYPE |
| Towers | Parameterized styles | Many variants share a system | One truth, different emphasis | Story/Engineering emphasis | Mode clarity | Modes diverge semantically | Low | Low | Same projection | Low | Study-only | ADOPT PRINCIPLE |
| Towers | Pointer scrub/play/reset | Direct temporal control | Deterministic local control | Existing timeline refinement | Agency | Momentum could obscure exact step | Keyboard equivalent | Low | Thumb-sized controls | Low | Study-only | ADAPT CAREFULLY |
| Towers | Instancing/budgets | Dense scene remains measurable | Cost each visual choice | Optional field rendering | Predictability | None | None | High if ignored | Aggressive reduction | Low | Study-only | ADOPT PRINCIPLE |
| Towers | Weather/audio spectacle | Subject benefits from atmosphere | None for ARGUS | None | None | Suggests sentience/drama | Sensory overload | High | Disable anyway | High | Study-only | REJECT FOR ARGUS |
| Sketchbook | Pointer capture | Drag feels controlled | One active interaction owner | Timeline/field manipulation | Confidence | Drag could change truth accidentally | Keyboard substitution | Low | Tap controls | Low | Study-only | ADOPT PRINCIPLE |
| Sketchbook | Velocity commit/cancel | Mimics a page’s physical inertia | Intent-aware local settle | Optional scrub feel | Tactile orientation | Skips exact temporal state | Motion/precision | Low | Avoid on phone | Low | Study-only | PROTOTYPE |
| Sketchbook | Secondary coordinate lens | Detail retains context | Separate context and inspection spaces | Evidence inspector | Less context loss | Lens could imply importance | Zoom/reading risk | Low | Use disclosure instead | Medium | Study-only | ADAPT CAREFULLY |
| Sketchbook | Coarse-pointer substitution | Loupe has no touch equivalent | Substitute, do not shrink | Mobile controls | Reachability | None | Low | Low | In-flow detail | Low | Study-only | ADOPT PRINCIPLE |
| Sketchbook | Idle-only RAF | Motion work ends at rest | No unbounded ambient loop | Any local animation | Battery safety | None | Low | Low | Same | Low | Study-only | ADOPT PRINCIPLE |
| All | Semantic DOM around visuals | Content remains readable | Canvas is progressive enhancement | All primary content | Accessibility | Canvas becomes truth owner | High if ignored | Low | DOM base is responsive | Low | Mixed | ADOPT PRINCIPLE |
| All | Responsive recomposition | Different input/device realities | Change layout and interaction | Four target viewports | Comprehension | Desktop map compressed falsely | Focus/order errors | Medium | Dedicated mobile treatment | Low | Mixed | ADOPT PRINCIPLE |
| All | Ambient motion | Creates atmosphere in art pieces | Only a weak optional cue | No default ARGUS use | Minimal | Suggests activity/relationship | Motion sensitivity | Medium | Remove | High | Mixed | REJECT FOR ARGUS |
| All | Particle fields | Creates visual density | None without data meaning | None | None | Implies graph / causality | Low contrast | High | Bad fit | High | Mixed | REJECT FOR ARGUS |

## 11. Causal Cartography translation

### What the map maps

ARGUS does not currently prove a complete service-dependency graph. The map should therefore map an **investigation record in time**, not infrastructure geography. The valid shared axes are:

- **Primary axis: sequence/time.** The current source exposes ordered live events and replay `sequence_index`/relative time. This is the only axis that should be spatially stable across a historical cursor.
- **Secondary lanes: record class.** Lanes can distinguish observation/tool result, retrieved context, agent claim/hypothesis, evaluation/grounding, human approval, and recovery where the corresponding projected record exists. A lane is a categorical annotation, not an assertion of causal distance.
- **Depth/inspector level: provenance.** Source/tool/event identifier/timestamp/class may be disclosed in a detail rail or annotation, only when present in the existing model.
- **Boundary: availability.** The selected prefix has a clear “known through this point” boundary. Complete-only artifacts at historical cursor remain unavailable, exactly as `showcase-reducer.ts` currently expresses.

Do not map unproven service topology, similarity embeddings, confidence as physical elevation, source trust as distance, or citations as a causal vector. A node’s x/y location is never semantic evidence; labels and legends must say this.

### Product-specific sequence

For homepage editorial use, the story can progress from **disturbance → observation → investigation → grounding failure or insufficiency → human boundary → verified recovery**, using only accepted showcase facts. For the Theater, the selected historical cursor is the conductor; the visual scope is a bounded field/list hybrid rather than a narrative fly-through.

## 12. Proof Ledger integration

Causal Cartography needs Proof Ledger rigor as an annotation language.

- **Observation** is a record of what a tool or event returned; show source/tool and sequence.
- **Retrieved context** is supplied material, not proof that it supports a claim.
- **Claim/hypothesis** is an assertion, rendered separately from the evidence it cites.
- **Citation** is an authoritative persisted relationship, not automatically semantic support.
- **Structural grounding** and **semantic support** remain distinct assessments; REAL-INC-005 proves why collapsing them would be deceptive.
- **Contradiction/failed grounding** needs a visually negative but calm state, with the concrete reason and source visible.
- **Unavailable** is a first-class terminal state for that field at that cursor, using `Maybe<T>`’s reason—not a muted guessed default.
- **Human decision** is a real server-confirmed boundary. It must not animate as completed/approved ahead of the canonical mutation/stream result.
- **Verified recovery** appears only when the authoritative final/recovery record exists; approval is not recovery.

Use marginal annotations, stable identifiers, and source traces instead of turning every attribute into a pill. The annotation grammar should be sparse at overview scale and expand in the inspector.

## 13. Relationship visual grammar

No relationship shares another relationship’s shape, label, or meaning. Color is redundant, never sole encoding.

| Meaning | Authoritative basis | Overview grammar | Detail/accessible equivalent | Never imply |
| --- | --- | --- | --- | --- |
| Chronology | Event/replay sequence | Aligned sequence rail and cursor frontier; directional order, not a connector edge | “Occurred at step/time …” | Cause, support, or proximity |
| Citation | Persisted claim-to-evidence edge in current graph scope | Solid, labeled SVG connector with citation label | Claim/evidence IDs and “cites” relation | Semantic support or correctness |
| Semantic support | Available V3 assessment only | Status marker beside claim, no spatial pull | Explicit assessment/status/reason | That a citation alone supports it |
| Contradiction / unsupported | Authoritative assessment/falsification only | Broken bracket/negative assessment marker, textual reason | “Unsupported/contradicted because …” | Human rejection, system failure, or causal break unless recorded |
| Provenance | Source/tool/event/timestamp/class available in data | Fine annotation tick and source label | Full provenance fields | Trust rank or causal origin |
| Selection / focus | Local presentation state | Temporary outline/halo and inspector correspondence | `aria-selected`/live announcement as appropriate | A data relationship |
| Unavailable | `Maybe<T>` unavailable reason / absent prefix | Reserved neutral hatch or explicit unavailable block | Exact unavailable reason | Empty equals false or unknown equals negative |
| Human decision | Server-confirmed approval record | Distinct boundary band and decision record | Decision, status, action, reason availability | Automated completion or recovery |
| Execution progression | Live/replay timeline record | Progress rail/lifecycle label | Current stage/event | Evidence support or causal topology |

SVG is the correct renderer for the authoritative Evidence Graph because connectors, labels, focus, and a text alternative need exact deterministic behavior. Do not animate an edge into being before the source prefix contains it.

## 14. Motion taxonomy

| Category | Legitimate trigger | Allowed behavior | Stop condition | Forbidden behavior |
| --- | --- | --- | --- | --- |
| Semantic state | New projected event, exact cursor change, confirmed approval outcome | Instant semantic update; optional announced state | Immediately after projection applies | Interpolating data values or preplaying future result |
| Transition motion | Change between two already-rendered authoritative states | 160–260ms control transition; 220–420ms local layout/selection continuity | End of transition; reduced motion snaps | Motion that conceals unavailable/negative state or alters cursor |
| Interaction response | Hover, keyboard focus, evidence selection, local scrub drag | Local emphasis, inspector handoff, bounded parallax only if it aids orientation | Pointer exits, focus moves, drag ends, or settle completes | Moving unrelated records toward selection or emitting particles |
| Ambient motion | None by default | At most a slow, non-relational, off-by-default orientation cue in optional homepage field | Page hidden/offscreen/reduced motion/idle limit | Perpetual field motion, pulse implying liveness, autonomous activity |

Motion tokens for later specification: micro 120–180ms; control/selection 180–260ms; inspector handoff 220–360ms; authored editorial transition 420–700ms only on homepage. Use opacity and transform; avoid layout animation and large blur filters. The current shared reduced-motion mechanism remains the single source for motion preference.

## 15. DOM / SVG / WebGL boundary recommendation

**DOM (default and required):** incident metadata; lifecycle; source and transport distinction; evidence text; provenance; exact identifiers; errors; `Maybe` reasons; human approval; recovery; forms; timeline labels; mode controls; primary navigation; all keyboard controls; Story/Engineering copy; summaries; legends; text fallback. This is consistent with the current Theater panels and accessibility tests.

**SVG (authoritative, deterministic diagrams):** existing Evidence Graph citations; provenance traces; a timeline/observation-frontier overlay; any small annotation diagram that needs labeled paths and keyboard/focus correspondence. SVG geometry must be directly derived from the current authoritative graph/prefix and must retain text alternatives.

**WebGL (exception, progressive enhancement):** a lazily loaded homepage Causal Field may be valid if it teaches the investigation flow better than DOM/SVG. A bounded Theater spatial field may be prototyped only if it adds orientation to a finite, already-authoritative record set. It receives projection snapshots and local view configuration, owns no server/cache/cursor state, and has DOM/SVG equivalence. No common-shell renderer, no WebGL-only graph, no approval interaction, no raw evidence text, and no fallback-less canvas.

## 16. Responsive strategy

| Viewport | Information composition | Interaction | Rendering level |
| --- | --- | --- | --- |
| 390 × 844 | Single chronological rail; selected record detail is in-flow below it; concise provenance summary with disclosure. | Thumb-friendly playback/scrub controls, tap selection, no hover-only content, no drag dependency. | DOM/SVG default; WebGL disabled or static poster/2.5D only. |
| 820 × 1180 | Rail plus an inspector region that can dock below/alongside without overlap; preserve readable labels and legends. | Tabs/disclosures and persistent selected-record context. | SVG preferred; optional low-complexity field only after profiling. |
| 1440 × 900 | Field/rail and persistent inspector can coexist; Story/Engineering modes may alter annotation density. | Keyboard selection, pointer focus, direct scrub, command palette. | Optional bounded WebGL field with full DOM/SVG equivalent. |
| 3840 × 2160 | Increase whitespace and annotation measure, not semantic density or effects; retain max readable line length and panel widths. | Same controls at a deliberately capped content measure. | More pixels do not authorize more effects; DPR and field quality remain capped. |

At every width, change ownership/layout rather than shrinking text, canvas labels, or controls. Preserve the established `lg` navigation boundary that avoids the documented 820px overflow. Test normal, fast, reverse, and reload-at-depth interactions at all target sizes.

## 17. Reduced-motion and fallback strategy

- At `prefers-reduced-motion`, render the same exact selected projection with no camera easing, scroll scrub animation, autonomous ambient loop, parallax, particle response, or staged reveal. Selections and cursor changes settle instantly while status/text order remains intact.
- If WebGL is unavailable, fails context creation, loses context, or fails an essential asset, keep the DOM/SVG field and show a concise non-blocking statement that the optional spatial view is unavailable. Do not hide evidence, controls, or approval.
- Canvas is never the only way to select or inspect an item. Every interactive canvas target has an equivalent DOM control in document order, clear focus indication, correct expanded/selected semantics, and announced state.
- At high zoom, labels and inspector text reflow; do not rely on miniature canvas type. No color-only state. Preserve current skip link and `main#main-content` landmark.
- Pause RAF when hidden or offscreen; cancel it on teardown; dispose renderer/materials/textures/observers/listeners. Resume only from current exact projection, not elapsed wall time.

## 18. Preliminary performance budgets

These are intentionally lower than the supplied art-first references. They are **prototype gates**, not achieved claims. A later implementation must measure on representative hardware at the stated viewport rather than reporting theoretical counts.

| Budget | Desktop | Tablet | Mobile |
| --- | ---: | ---: | ---: |
| DPR cap | 1.5 | 1.25 | 1.0–1.25 |
| Visible triangles | Prefer <200k; hard prototype ceiling 250k | Prefer <120k; ceiling 150k | Prefer <60k; ceiling 80k |
| Normal draw calls | Prefer <70; soft ceiling 100 | Prefer <50; soft ceiling 60 | Prefer <35; soft ceiling 45 |
| Frame target during authored motion | Median ≥55 FPS | ≥45 FPS | ≥30 FPS |
| Dynamic shadows | 0 preferred; justify any | 0 | 0 |
| Continuous idle work | None | None | None |

Additional gates: no canvas-caused CLS; no common-shell Three.js/WebGL bundle; no approval/input blocking attributable to the visual layer; hidden/offscreen suspension; no large full-screen blended stacks; no texture/audio/weather payload borrowed from an art reference. Measure frame time, draw calls, triangles, texture memory, transfer, shader compilation, long tasks, and recovery from context loss. Towers’ documented 1.31M triangles/18 draw calls and Sylva’s 190k+60k desktop instanced-blade configuration are useful warnings that draw-call count or instancing alone cannot judge operational suitability.

## 19. Originality guardrails

### ARGUS originality test

A proposed visual concept may proceed only when all answers are “yes”:

1. Does it have a specific ARGUS comprehension, agency, temporal-understanding, evidentiary-rigor, provenance, or operational-confidence rationale?
2. Is its geometry derived from an ARGUS information structure and canonical projection, rather than a reference image or scene?
3. Do color, labels, and annotation encode existing ARGUS semantics—especially unavailable, citation, support, contradiction, and human decision?
4. Would a viewer still recognize it as ARGUS rather than Kage/Sylva/Towers/Sketchbook with relabeled content?
5. Is it useful and complete when decorative WebGL is disabled?
6. Does it avoid any distinctive reference composition, chapter order, camera journey, artifact, texture, shader, geometry, copy, sound, or logo?
7. Does every asset/code fragment have documented license and provenance appropriate to its use?
8. Does it refuse to turn spatial proximity, color similarity, animation, or decorative connection into an unsupported domain relationship?

### Failure examples

- A foggy trail passing through gate-like milestones from alert to recovery fails 2, 4, and 6 (Kage-derived composition, not ARGUS information structure).
- A time cursor that “builds” evidence upward through a masonry-like plane fails 4 and 6 (Towers metaphor) and risks failing 8.
- Evidence dots orbiting a selected claim fail 1 and 8 because coordinated motion implies relation/support.
- A pointer that parts, pulls, or brightens records near a selected evidence item fails 1 and 8: Sylva’s local moss deformation is a study-only interaction grammar, not evidence semantics.
- A watercolored evidence lens, page turn, or brass circular loupe fails 4 and 6 (Sketchbook identity).
- A dense green/red graph with unlabeled edges fails 3 and 8 because it collapses citation, support, contradiction, and causality.
- A canvas-only approval boundary fails 5 and violates protected operational accessibility/approval constraints.

Before shipping a new visual system, run the local `audit-reference-originality` rubric against rendered output and source history, treating any overlap as an originality risk rather than making unsupported legal claims.

## 20. Anti-patterns

Future phases must not:

- invent service topology, causal edges, claim-level live evidence IDs, confidence precision, or temporal facts absent from the selected prefix;
- show replay terminal/evaluation/forensic facts before replay tip, or live current snapshot facts at a historical cursor;
- conflate current SSE viewer connectivity with historical lifecycle;
- conflate structural grounding, semantic support, citation, and causal proof;
- imply that approval was accepted, execution happened, or recovery verified before server-confirmed state says so;
- render all relationships as glowing lines between dots, or use position/distance/animation as truth;
- replace usable DOM/SVG with canvas, put raw evidence text/control state solely in WebGL, or make canvas a state store;
- add an always-running particle field, cyberpunk neon, sentient/omniscient language, game HUD framing, weather/audio spectacle, or generic AI orb;
- copy Kage’s landscape/chapters, Towers’ buildings/cut-plane spectacle, Sketchbook’s book/lens/paper identity, Sylva’s botanical/pollen/liquid-metal identity, or ThreeUI demo art;
- put Three.js in the common app shell, create another investigation truth model, or merge live and frozen histories;
- interpret screen-reader, keyboard, reduced-motion, narrow viewport, high-zoom, context-loss, or unavailable states as afterthoughts.

## 21. Reference stack

| Reference / source | Narrow responsibility | Explicit non-responsibility |
| --- | --- | --- |
| Current ARGUS source | Truth, data ownership, cursor contract, availability, approval, relationship authority | It is not a visual-art direction by itself. |
| Kage | Continuous spatial composition and DOM/canvas staging | Cultural/material/scene identity or direct source reuse. |
| Proof Ledger direction | Evidence/claim distinction and provenance annotation rigor | A generic ledger/pill dashboard. |
| MengTo Skills | Decision frameworks: native scroll, operational boundaries, performance, originality | A mandate for WebGL or a landing-page formula. |
| ThreeUI | Component microinteraction, responsive inspector/search patterns, renderer isolation | A visual component catalog or its demo art. |
| Towers | Exact temporal orchestration, responsive interaction substitution, performance measurement | Architecture/building/time-of-day/weather spectacle. |
| Sketchbook | Direct-manipulation ownership, coordinate separation, settle behavior | Paper/book/magnifier styling or physical metaphor. |
| Sylva | Deterministic base composition, bounded selected-object response, mobile density reduction | Botanical/living-world identity, particles, continuous idle animation, source/artwork reuse. |

## 22. Recommendations for Phase 2

The Creative System Specification should decide, in this order:

1. Define the canonical Causal Cartography field schema: which existing projection fields occupy which chronology lanes, and which fields remain inspector-only.
2. Write the annotation vocabulary and token mapping for observation, retrieved context, claim, citation, structural grounding, semantic support, contradiction, unavailable, human decision, and verified recovery; map each to the existing `lib/design/semantics.ts` authority rather than adding ad-hoc colors.
3. Specify the exact observation-frontier behavior for a historical cursor, including its DOM/SVG fallback and a prohibition on causal meaning.
4. Design Story and Engineering as density/emphasis variants over one `IncidentPresentationProjection`, with the same unfavorable evidence and unavailable reasons.
5. Decide whether the homepage needs an optional Causal Field at all. Begin with DOM/SVG wireframes; require an explicit comprehension hypothesis before a WebGL prototype.
6. Preserve the existing authoritative SVG Evidence Graph and define visual grammar only for relationships that current data proves.
7. Define the evidence inspector: desktop context retention, tablet docking, mobile in-flow order, keyboard focus ownership, URL state, and selection announcement.
8. Establish motion tokens, exact-versus-smoothed state rules, idle/visibility teardown requirements, and reduced-motion substitutions.
9. Turn the performance budgets into a device/profile test plan before selecting a renderer or adding a dependency.
10. Produce an originality/provenance checklist for every generated asset, visual concept, and third-party source before implementation begins.
11. If an optional field is prototyped, specify deterministic base-placement inputs and a selection-only local-response contract: what moves, for how long, and the invariant that no unrelated record or edge moves.

### Source-backed contract note

`docs/FRONTEND_REDESIGN_ARCHAEOLOGY.md` includes both the historical defect description and a later “Cursor-integrity resolution note.” The historical description is intentionally retained as a record, while current source corroborates the later resolution: `projectLiveWindow()` reruns the reducer over an event prefix without snapshot data at a non-tip cursor; `selectShowcaseReplayWindow()` prefixes replay events; `ShowcaseInvestigationTheater` supplies terminal artifacts/evidence appendix/falsification only at tip; and `InvestigationTheater` receives `projection.lifecycleStatus`. The report follows the later/source-backed contract. This is a documented chronology, not a silent reconciliation.
