# ARGUS Frontend Revamp — Phase 6: Optional WebGL / Spatial Homepage Proof

## 1. Verdict

**PASS — `REJECT WEBGL`.**

The experiment was run as a proof, and the proof came back negative. The Phase 4 DOM/SVG
homepage already implements the architecture that WebGL was supposed to introduce: **one
persistent world, one normalized chapter scalar, continuous state, no idle render loop.**
A GPU layer would have added a renderer, not a capability.

The decision was taken at the **package gate (Pass 3)**, before `three` or
`@react-three/fiber` were installed into the project. This is the outcome the phase brief
names `WEBGL PROOF REJECTED BEFORE IMPLEMENTATION`, and it is recorded here as
**SUCCESS B**: the experiment proved Control A is stronger, and production stayed clean.

Three findings drove it, each independently sufficient:

1. **The semantic budget is already spent.** The Investigation Field defines X = chronology
   and Y = evidence depth, both source-backed and both stated in the field's accessible
   description. ARGUS has no *third* source-backed axis. A Z axis would therefore be either
   decorative (banned by the restraint rules) or a second encoding of depth that contradicts
   the Y axis (a comprehension regression, and banned by the semantic-limits rule).
2. **There is no performance case.** The field draws 22 observation marks and fewer than
   ~100 primitives in total. WebGL's advantage is batching thousands of draw calls; at this
   scale SVG is not merely adequate, it is the correct renderer.
3. **The cost is real and measured.** Three.js + React Three Fiber would add roughly
   **100–125 KB gzipped** to one route, against a **480 KB gzipped whole-application**
   baseline — a ~21–26% increase in total shipped JavaScript, for a layer that must be
   switched off under reduced motion and on mobile, i.e. exactly the contexts where it would
   otherwise have to justify itself.

No production source file was modified in this phase.

---

## 2. Phase 5 gate

Phase 5 (`docs/frontend-revamp/PHASE_5_PRODUCT_ROUTES.md`, committed in `2ee7843`) cleared
all six required conditions:

| # | Gate condition | Phase 5 evidence | Status |
|---|---|---|---|
| 1 | Verdict `PASS` / `PASS WITH LIMITATIONS` | §1 — **PASS** | ✅ |
| 2 | Phase 6 readiness `READY` | §24 — **READY** | ✅ |
| 3 | Release gate green, no correctness blocker | §19 — typecheck, lint, 478 unit, 8 temporal, 115 Playwright, build, `diff --check` | ✅ |
| 4 | Protected contracts unchanged | §22 — explicit | ✅ |
| 5 | Two screenshot refinement passes complete | §17 pass A, §18 pass B | ✅ |
| 6 | No unresolved route regression | §23 — 5 limitations, all cosmetic/documented | ✅ |

**Independently re-verified in this phase** rather than taken on the prior session's word:
`npx tsc --noEmit` exit 0, and `npx next build` green (compile 17.9s, TypeScript 26.5s,
10/10 static pages). Git state was frozen and clean at `2ee7843` before any Phase 6 work.

> Note for the record: when this phase was first invoked, `PHASE_5_PRODUCT_ROUTES.md` did not
> exist and Phase 5 was uncommitted work in progress. Phase 6 correctly returned
> `NOT STARTED` at that point. The report was authored and committed between invocations,
> which is what allowed the gate to open.

---

## 3. Skills

### Already installed (13, inspected)
`animation-systems`, `build-awwwards-quality-sites`, `cinematic-scroll-storytelling`,
`container-lines`, `editorial-portfolio-chapters`, `editorial-tech`, `framed-grid-layout`,
`operational-enterprise-ai`, `scroll-progress-timeline`, `scroll-scrubbed-visual-sequence`,
`split-layout-technical`, `staggered-word-reveal`, `technical-wireframe-info-layout`.

The reference repository was located at `.references/Skills-main/agent-skills/` (verified,
not assumed). Its `web-design/` directory carries 27 spatial/WebGL-adjacent candidates.

### Copied (3)
| Skill | Source | Why |
|---|---|---|
| `build-threejs-scroll-worlds` | `web-design/` | The governing skill for this phase: one persistent world + one normalized reversible scroll scalar, with a `references/kage-anatomy.md` that documents the Kage architecture directly. |
| `threejs` | `web-design/` | Renderer/scene/camera lifecycle, materials, disposal, performance — needed to cost the package honestly. |
| `optimize-web-animations` | `codex/` | RAF-loop policy, offscreen pause, memory-leak and long-session behaviour — the discipline behind the render-loop and performance-budget sections. |

**Kage artwork was deliberately excluded from the copy.** `build-threejs-scroll-worlds` is
3.7 MB on disk, almost all of it `demo/secret-pathways-assets/` — temple, torii, lantern,
sakura and moon WebP cut-outs plus a bundled `three.min.js`. Phase 6 explicitly forbids
copying Kage assets, so only `SKILL.md`, `references/` and `agents/` were taken: **85 KB
instead of 3.7 MB.** `.claude/` is git-ignored, so all three are local tooling and are never
committed.

### Rejected (and why)
| Skill | Reason |
|---|---|
| `background-grid-webgl` | Perspective grid with "slow forward drift, particle haze, gentle camera parallax" — continuous ambient animation and decorative drift, banned by the camera and restraint rules. |
| `scroll-world-storytelling` | Overlaps `build-threejs-scroll-worlds`; its third mode (semantic HTML/SVG data + typography) is *literally what Phase 4 already built*. Nothing to add. |
| `webgl-landing-steering` | Inspected as mandated. It steers *landing pages* toward a brand feeling by balancing conversion against WebGL spectacle. ARGUS's homepage is an evidence narrative whose visual system is already fixed by Phases 1–4; there is no open steering question. |
| `optimize-threejs-games` | Game-loop, draw-call and enemy-system framing; assumes a continuous render loop, which this phase forbids by default. |
| `performance-profiling` | Apple-platform Instruments/MetricKit. Not applicable to a web frontend. |
| `add-mouse-driven-orbit`, `add-shader-cursor-trail`, `shaders-cursor-ripples`, `build-interactive-particle-trail` | Cursor-driven camera wobble and pointer spectacle — explicitly banned. |
| `ambient-section-particles`, `globe-particles`, `webgl-laser`, `threejs-landscape`, `threejs-towers`, `threejs-weather` | Decorative particles and scenery; "generic particles / glowing network" is named as a Phase 6 failure mode. |
| `cinematic-gsap-lenis-motion-system`, `gsap-scrolltrigger-storytelling` | Require GSAP + Lenis. Phase 4 succeeded on Motion + native scroll; the brief forbids replacing that architecture. |

### Applied
`build-threejs-scroll-worlds` (technical analysis of the Kage architecture and the
scroll-conductor model), `threejs` (package costing, disposal/lifecycle reasoning),
`optimize-web-animations` (render-loop policy and the performance budget). No skill was
treated as product authority; ARGUS truth and Phase 4 architecture outranked all of them.

---

## 4. Kage technical findings

Studied via `references/kage-anatomy.md`, `references/realtime-architecture.md`,
`references/quality-and-qa.md` and `references/scroll-conductor.js`. No code, shader,
palette, geometry or asset was copied.

### Transferred principles — and where Phase 4 already satisfies them

| Kage principle | ARGUS status |
| --- | --- |
| **One persistent world**, never per-section effects. Failure signature: "flash at section boundary → renderer, scene or poster is being swapped". | **Already satisfied.** One SVG survives all eight chapters (`investigation-field.tsx`). Nothing is swapped, so the seam flash is structurally impossible. |
| **Fractional chapter scalar** — convert scroll into a value like `2.35`, where `2` is the frame and `.35` is progress toward the next. | **Already satisfied, and credited in-source.** `fractionalChapter()` in `narrative-stage.tsx` carries the comment *"Kage's continuous-position idea, ARGUS-side"*. |
| **Separate `rig.target` (exact) from `rig.smooth` (damped) from `activeChapter` (rounded).** Failure signature: "chapter label changes late → UI is reading damped camera progress". | **Already satisfied.** The rail reads `Math.round(progress)` via `useMotionValueEvent`; the field reads the continuous value. They cannot disagree. |
| **Scroll owns the route; pointer owns only local detail** and can never redirect the camera. | **Already satisfied, and stronger** — there is no pointer response at all on the field. |
| **Native document flow; fixed canvas behind; DOM copy above.** | **Already satisfied** — sticky column, ordinary flow, no scroll-jacking. |
| **Tall viewport is a second composition, not a crop** ("step backward along the view direction and open FOV; do not simply crop the wide composition"). | **Already satisfied by a different mechanism** — below `lg` the sticky field is dropped entirely and each chapter carries its own compact in-flow mark. An authored second composition, not a shrunk first one. |
| **Reduced motion snaps to designed chapter frames**, stops ambient loops, keeps meaning. | **Already satisfied** — `complete` renders every layer at once as a measured map. The source comment is precise: *"the reduced-motion composition, not a degraded fallback"*. |

The decisive finding: **Phase 4 did not skip the Kage lesson — it implemented it in SVG.**
The transferable content of Kage is an *architecture*, and ARGUS already runs that
architecture. What remained on offer was only Kage's *renderer*.

### Rejected Kage patterns
The entire Kyoto sanctuary vocabulary — temple, torii, sanmon approach, stone lanterns, red
moon, fog, rain, maple/sakura leaves, embers, water; the alpha-WebP foreground cut-out host
and its 820 ms retiring choreography; instanced foliage; ACES exposure with bloom, film grain
and haze; the vermilion/amber palette; the six-waypoint `CAM` table and its Catmull–Rom
position/target curves; camera-space pointer wisps; card cloth simulations. Also rejected:
the bundled `three.min.js` and every generated `.webp`. ARGUS is not "Kage but servers".

---

## 5. Control A baseline

**Control A = the shipping Phase 4 homepage** at `2ee7843`, captured fresh in this phase
(Phase 5 touched `globals.css` and `motion/primitives.tsx`, so stale Phase 4 captures would
not have been a valid control).

### Architecture
- `app/page.tsx` — server component. `HeroSection`, `NarrativeStage`, `Chapter`,
  `EvidenceSourcesSection` and `FinalCtaSection` are static imports; the **eleven**
  below-the-fold chapter sections are `next/dynamic` with SSR left on, so they are
  server-rendered into the initial HTML but split out of the hero's hydration chunk. Every
  chapter is individually wrapped in `SectionBoundary`, so one failing chapter cannot take
  down the narrative.
- `narrative-stage.tsx` (140 lines) — the single scroll authority. Measures each chapter
  anchor from the real DOM at header-reaches-upper-third, forces the anchor list strictly
  increasing (so the fractional mapping can never divide by a non-positive span), and maps
  `scrollY` onto a fractional chapter index via a Motion `useTransform`. Re-measures on
  `ResizeObserver`, `resize`, `document.fonts.ready`, and one 600 ms settle timer.
- `investigation-field.tsx` (597 lines) — the persistent field. Eight narrative layers whose
  visibility is carried by **eight CSS custom properties on a wrapper**, so scroll updates
  never re-render React and never touch layout: they write eight numbers that only affect
  `opacity`. `role="img"` with a full prose description.
- `field-geometry.ts` (165 lines) — the spatial model, seeded and deterministic
  (`mulberry32`).

### The spatial model that already exists
From the field's own accessible description:

> *"Time runs left to right, from an alert to a closed record; evidence depth runs top to
> bottom, with raw observations low in the field and causal claims above them."*

- **X = chronology.** 13 axis ticks, marks spanning x 118→612, boundary at `BOUNDARY_X`.
- **Y = evidence depth.** Five depth rules; `context` marks band at y 286–372 (interpretation,
  nearer the claim plane), `metric` at 396–470, `log`/`deploy` at 446–528 (raw, deeper).
- **Gold vertical plane = the Human Authority Boundary**, which the field stops at.
- Recovery marks are rendered *beyond* the boundary, as a separate record.

### Measured baseline
| Metric | Control A |
|---|---|
| Production build | **PASS** — Next 16.2.10 Turbopack, compile 17.9s, TypeScript 26.5s, 10/10 static pages; `/` prerenders `○ Static` |
| Typecheck | **PASS** — `npx tsc --noEmit` exit 0 |
| Total static JS, all routes, on disk | 1,621,621 bytes (chunks dir 968 KB) |
| **Total static JS, all routes, gzipped** | **491,985 bytes = 480.45 KB** |
| Scene primitives in the field | 22 observation marks; **< ~100 total** (7 column rules, 5 depth rules, 13 axis ticks, signal segments, claim node, boundary, recovery mark, 3 authority outcomes) |
| Idle render loop | **None.** One passive scroll listener; React re-renders 8 times across the whole page (chapter boundaries only) |
| Horizontal overflow | None at 1440 / 820 / 390 (asserted per capture) |

### Captures
20 files in `docs/frontend-revamp/phase6-screenshots/`, via `frontend/e2e/phase6-capture.spec.ts`:
1440 hero + all eight chapters; 820 hero/proof/authority/record; 390 hero/proof/authority/record;
1440 reduced-motion hero/proof/record.

---

## 6. Spatial concepts considered

Three concepts were designed against the existing field. All three failed, and — this is the
important part — **none failed on execution quality. Each failed on a structural conflict
with a commitment ARGUS has already made**, which no amount of visual iteration could
resolve.

### Concept A — Depth-separated Investigation Field (2.5D, orthographic)
Lift the existing SVG layers onto z-separated planes: grid behind, observation marks at
zero, claim plane forward, the authority boundary as a literal vertical plane the camera
approaches and stops at, the record frame forward of everything. Orthographic camera, subtle
dolly driven by the existing chapter scalar. No perspective distortion, no shaders, no post.

*What it would add:* parallax separation between chart furniture and data; the authority
boundary as a plane rather than a line.

*Why it fails:* **Y already means depth.** The field's own description says raw observations
sit low and claims sit above them. Adding Z as a second depth axis forces the reader to hold
two contradictory encodings of the same variable — is the claim *above* the observations or
*in front of* them? Under Concept A, inconsistently both. That is a comprehension
regression, and it is precisely the "fake semantic depth" the brief names as a failure mode.
Strip the semantics out and the remaining benefit is parallax, which is a figure/ground
contrast problem already solved by the `rule-quiet` / `rule-standard` / `rule-emphasized`
token ladder. And parallax requires camera motion, so under reduced motion it collapses to a
flat render — which is Control A, rendered by a 100 KB GPU pipeline.

### Concept B — Chronology corridor (perspective, camera travels the timeline)
Time becomes a corridor in Z. The camera flies from the disturbance to the record;
observations are marks along the corridor; the authority boundary is a gate the camera stops
at and only passes once recovery is established.

*Why it fails, on four independent counts:*
1. It **re-maps chronology from X to Z**, destroying the left-to-right time axis that the
   field's accessible description states and that the Investigation Theater timeline shares.
   That mental model is consistent across ARGUS; breaking it on the homepage alone is a
   product regression, not a visual choice.
2. Perspective makes marks at different Z **different apparent sizes**, which reads
   immediately as severity or significance. That is unbacked semantics — banned outright.
3. Flying a camera down a corridor is the motion-sickness and "dramatic depth swing" risk the
   brief explicitly warns against.
4. It is **"Kage but servers"** in its purest form: the sanmon approach with the temple
   replaced by a record. Named as the canonical Phase 6 failure.

### Concept C — Evidence constellation (3D claim/citation graph)
The claim, its 22 observations and the citation edges as a 3D graph; the camera separates the
V2 structural pass from the V3 semantic verdict by moving around the citation.

*Why it fails:* It is the **"generic neural network" / "abstract particle galaxy"** the brief
bans by name. Worse, it would create a **parallel truth model**: the Evidence Graph is a
protected product surface with its own persisted citation policy, and a second, prettier,
non-authoritative 3D rendering of the same citations is exactly the "WebGL evidence state"
Phase 6 forbids. A force-directed or manual 3D layout also destroys chronological ordering,
sacrificing a real axis for an arbitrary one.

### Comparison

| Criterion | A (2.5D depth) | B (corridor) | C (constellation) |
|---|---|---|---|
| Preserves X = time | ✅ | ❌ destroys it | ❌ destroys it |
| Preserves Y = evidence depth | ⚠️ contradicts it with Z | ❌ | ❌ |
| Avoids unbacked semantics | ⚠️ depth means nothing, or means Y twice | ❌ size reads as severity | ❌ proximity reads as support |
| Avoids parallel truth model | ✅ | ✅ | ❌ duplicates Evidence Graph |
| Avoids Kage mimicry | ✅ | ❌ | ⚠️ |
| Survives reduced motion | ❌ collapses to Control A | ❌ | ❌ |
| Survives mobile | ❌ dropped | ❌ | ❌ |
| Net gain over Control A | parallax only | negative | negative |

### Selected direction
**Concept A**, as the only candidate not disqualified outright — carried forward to the
package gate as the honest best case for WebGL. B and C were eliminated at the concept stage
for violating hard constraints.

---

## 7. Selected concept

Concept A, evaluated at the package gate and **rejected there**. Its entire surviving benefit
over Control A is parallax depth separation, available only on desktop, only with motion
enabled — and purchased with a second renderer, a WebGL context, a disposal surface, a
context-loss path, and ~21–26% more application JavaScript.

The core Phase 6 question was: *does a spatial GPU layer add enough depth, continuity and
orientation to justify its complexity?* Taken term by term against Control A:

- **Depth** — already encoded, semantically, on Y. WebGL's Z would be decorative or
  contradictory.
- **Continuity** — already achieved. One SVG across eight chapters, one MotionValue, eight
  interpolated opacity scalars, zero re-renders, zero scene swaps.
- **Orientation** — already achieved. Fixed axes, a persistent chapter rail bound to the same
  scalar, and corner brackets that frame the Record chapter as one bounded artifact.

All three of WebGL's advertised contributions are already delivered. The answer is **no**.

---

## 8. Package decision

Costed against a **real installation in an isolated scratch directory outside the
repository** (`three@latest` + `@react-three/fiber@latest`, 17 packages, 31 MB
`node_modules`), so the numbers below are measured rather than estimated. **Nothing was
installed into `frontend/`.**

### Package
`three` (25 MB installed) + `@react-three/fiber` (2.2 MB installed; pulls `its-fine`,
`react-use-measure`, `suspend-react`, `scheduler`, `zustand`, `buffer`, `base64-js`,
`use-sync-external-store`, `@babel/runtime`).

### Purpose
Render the Concept A depth-separated field on the GPU.

### Alternative
**Yes — and it already ships.** Motion + SVG + eight CSS custom properties render the same
field with a richer semantic model, no dependency and no GPU context.

### Cost (measured)
| Artifact | Raw | Gzipped |
|---|---|---|
| `three.module.min.js` | 365,552 B | **86,590 B** |
| `three.core.min.js` | 385,386 B | **100,867 B** |
| `@react-three/fiber` ESM dist (all chunks) | — | **146,419 B** |
| **Control A — entire app, all routes** | 1,621,621 B | **491,985 B (480.45 KB)** |

A tree-shaken minimal scene lands below the full-library figures, but the `WebGLRenderer`
core is irreducible and dominates the bundle. Realistic landed cost: **~100–125 KB gzipped**
— roughly **+21–26% of the entire application's shipped JavaScript**, concentrated on the one
route that is the product's front door. (Range stated as an estimate derived from measured
full-library numbers; a tree-shaken production build was not produced, because the decision
did not depend on resolving that range — even the floor is disqualifying for a decorative
layer.)

### SSR
Solvable, at a price: `next/dynamic` with `ssr: false` behind a mount gate. But `page.tsx`
currently server-renders *every* chapter into the initial HTML; the canvas would be the one
element that cannot participate, permanently split into a second rendering path.

### Accessibility
The DOM equivalent that would remain is **Control A itself** — which is the tell. The
fallback for the experiment is the thing the experiment was meant to replace.

### Mobile
Dropped. Below `lg` there is no sticky field at all; the compact in-flow marks are DOM/SVG.
WebGL would serve zero mobile users while adding battery and thermal risk if forced on.

### Reduced motion
Dropped. Concept A's only benefit is parallax, which requires camera motion. Under
`prefers-reduced-motion: reduce` it degrades to a flat render of Control A's composition.

### Disposal
A genuine new burden: geometries, materials, render targets and the renderer itself must be
disposed on unmount; scroll/resize/visibility listeners removed; `webglcontextlost` handled
with a fallback path. Control A's disposal surface is one `ResizeObserver`, one listener and
one timer — all already cleaned up.

### Decision
**Rejected.** A dependency that is disabled on mobile, disabled under reduced motion, adds
~21–26% to total application JS, introduces a disposal and context-loss surface, and whose
fallback is the page it was meant to improve, has not earned its place. Nothing installed;
`frontend/package.json` and `pnpm-lock.yaml` are byte-identical to `2ee7843`, and neither
contains `three` or `@react-three/*`.

---

## 9. Scene architecture

**Not implemented.** Had Concept A proceeded: a single `<Canvas frameloop="demand">` in
`components/homepage/spatial/`, orthographic camera, procedural `BufferGeometry` lines and
points only, no GLTF, no textures, no shaders, no postprocessing, `invalidate()` on scroll /
resize / chapter change, paused on `visibilitychange` and when the field leaves the viewport.
Integration confined to a single boundary (see §10) so deletion would be one import and one
directory.

---

## 10. DOM / WebGL ownership

Everything remains canonical DOM/SVG. The integration boundary that *would* have been used is
worth recording, because it is what made the experiment cheap to evaluate and cheap to refuse:

`NarrativeStage` renders `<InvestigationField progress={…} complete={…} />` at exactly **one**
call site (`narrative-stage.tsx`, the column-3 sticky block). A spatial variant would have
been a sibling at that one point, consuming the same `MotionValue` — no WebGL logic in any
chapter component, and rejection costs one directory plus one import.

Canonical and unchanged: headings, copy, links, CTA, status, source/provenance lines, the
proof ledger, the chapter rail, all eight chapter anchors, and the Investigation Field itself.

---

## 11. Scroll-state architecture

Unchanged, and it is the reason the experiment failed. One scalar governs everything:

```
scrollY ──useTransform──> fractionalChapter(scroll, anchors) : MotionValue<number>  [0 .. 7]
                            │
                            ├─> ChapterRail    (rounded → activeIndex, 8 discrete renders)
                            └─> InvestigationField (continuous → 8 CSS custom properties)
```

No competing scroll calculation was introduced. No GSAP, no Lenis, no Locomotive, no
scroll-jacking, no wheel interception. Native scroll remains authoritative.

---

## 12. Camera

**No camera.** The field is orthographic-by-construction: a fixed `viewBox` with a stable
coordinate system. Chapter progression is expressed as layer arrival, not camera travel —
which is why reverse scroll is exactly symmetric and why there is no motion-sickness surface
at all.

---

## 13. Geometry / material system

**No geometry or material system.** SVG primitives — circles, lines, rects, paths — over the
Phase 1 token palette. Deterministic placement via a seeded `mulberry32` PRNG, so the field
is byte-identical between server and client render (this is also what keeps SSR safe).

---

## 14. Desktop (1440)

Control A. Three-column grid at `xl` (`5.75rem` rail / narrative / 45% field); two columns at
`lg`. The field is `sticky top-24`, `h-[calc(100svh-7rem)]`, vertically centred, and persists
across all eight chapters. Verified: no horizontal overflow, all eight chapters captured.

---

## 15. Tablet (820)

Control A. Below `lg` the sticky field is not rendered; each chapter carries its own compact
in-flow mark (`compact` drops the smallest annotations so the field stays legible at reduced
size). This is an authored second composition, not a scaled desktop scene — which is exactly
what the Kage QA reference demands, achieved without a renderer.

---

## 16. Mobile (390×844)

Control A, and **the chosen mobile strategy is `DOM/SVG only`** — option 3 of the three the
brief offers. Same in-flow compact marks as tablet. No canvas, no GPU work, no battery or
thermal cost, no readability sacrifice. Verified at 390×844: hero, proof, authority and record
all compose without horizontal overflow.

---

## 17. Reduced motion

Control A, complete. Under `prefers-reduced-motion: reduce`, `NarrativeStage` passes
`progress={undefined}` and `complete={true}`: every layer renders at once as a **measured map
of the whole investigation**, not a sequence and not a degraded fallback. No delayed reveal,
no interpolation, no camera. Captured at 1440 for hero, proof and record.

This is the superior accessible result the brief asks for, and notably it is *not* a lesser
version of the animated page — it is a legitimate alternative composition.

---

## 18. Accessibility

Unchanged from Phase 4/5. No canvas exists, so there is no canvas semantics question. The
field carries `role="img"` with a full prose description of the spatial model (quoted in §5);
`idPrefix` keeps accessible names distinct when more than one field is present at different
breakpoints. Every fact the field illustrates is also stated in the chapter copy beside it —
the field is an enhancement in the strict sense that removing it costs the reader nothing.
Keyboard navigation, chapter anchors and the CTA are untouched. No required control lives
inside a graphical surface.

---

## 19. SSR / hydration

Unchanged and green. `/` prerenders `○ Static`. No browser-only API was introduced; no
`ssr: false` boundary was added. Deterministic seeded geometry keeps server and client output
identical. Production build passes with 10/10 static pages.

---

## 20. Lazy loading / fallback

Unchanged. The existing `next/dynamic` split (SSR on) keeps below-the-fold chapter hydration
out of the hero's chunk while still server-rendering every chapter into the initial HTML. No
graphics bundle exists to defer. There is no WebGL failure path to handle, no context-loss
path, and no blank-hero risk — because there is no canvas.

---

## 21. Performance

| Dimension | Control A (measured) | Variant B (projected from measured package data) |
|---|---|---|
| Added JS | 0 | **~100–125 KB gzip**, +21–26% of total app JS |
| Total app JS (gzip) | **480.45 KB** | ~580–605 KB |
| Build | compile 17.9s / TS 26.5s / 10 static pages | + Three.js compile and tree-shake |
| Idle main thread | one passive scroll listener | RAF loop unless `frameloop="demand"` is correct on every path |
| Idle GPU | **none — no WebGL context** | one context held for the page's lifetime |
| Scene primitives | < ~100 SVG nodes | same count, on a GPU pipeline |
| React re-renders on scroll | **8 total** (chapter boundaries) | unchanged (WebGL would read the MotionValue directly) |
| Memory | DOM nodes only | + geometries, materials, render targets, context |
| Mobile | no GPU work | disabled anyway |
| Disposal surface | 1 ResizeObserver, 1 listener, 1 timer | + renderer, geometries, materials, targets, context-loss handling |

No FPS figures are quoted, because no variant was built to measure and inventing them was
explicitly out of bounds. The bundle and package figures above are measured; the projection is
labelled as such.

---

## 22. Visual QA pass A

Reviewed the 20 Control A captures against the Phase 6 failure list.

- **Readability** — the narrative column holds a comfortable measure at 1440; the field never
  competes with the copy. No text sits over the field.
- **Spatial coherence** — chronology reads left-to-right, evidence depth bottom-to-top,
  consistently across all eight chapters.
- **Generic sci-fi appearance** — none. No glow stack, no grid horizon, no particle haze.
- **Visual noise** — the field's grid is quiet enough to read as furniture rather than data.
- **Semantic confusion** — none observed: V2 structural (green ring) and V3 semantic (dashed
  red ring) are visually distinct and legended.
- **Kage mimicry** — none. No atmosphere, no foreground cut-outs, no warm accent.
- **Proof chapter (05)** — the strongest composition. Citation lines converge on the claim
  node; the red ✕ marks the semantically-failed path against the cyan cited path. The
  chapter's argument ("a valid citation is not proof") is legible *in the diagram*, not only
  in the prose.
- **Record chapter (08)** — corner brackets close the field into one bounded artifact
  labelled `ONE INSPECTABLE RECORD`, with the gold `HUMAN AUTHORITY` boundary and the
  recovery marks beyond it.

**Finding:** the "pull back to reveal the complete investigation as one inspectable object"
camera move that the brief proposes for WebGL's Record chapter is *already achieved* — by
corner brackets and layer completion, at zero GPU cost.

No defects requiring change were found. No source edit was made.

---

## 23. Visual QA pass B

Second pass, against the brief's own questions:

| Question | Finding |
|---|---|
| Does spatial depth improve comprehension? | The existing Y-axis depth does. A *third* axis would not — there is no third source-backed variable for it to carry. |
| Does the scene make chapter handoffs more memorable? | Handoffs are already continuous: eight interpolated opacity scalars off one MotionValue, no hard switch, symmetric under reverse scroll. |
| Does it still feel like ARGUS? | Yes — restrained, technical, monospace provenance lines, evidence-first. Adding a GPU layer risked exactly this. |
| Is DOM still primary? | Yes, and exclusively so. |
| Does Proof become stronger? | Proof is the best chapter in the control. WebGL's proposed contribution (separating V2/V3 in depth) is already done with colour, stroke style and a legend — and works under reduced motion, where a camera would not. |
| Does Authority feel meaningful? | Yes. The gold boundary is a hard vertical the field stops at; recovery is rendered beyond it as a separate record. The semantics are carried by position against a labelled axis, not by camera restraint. |
| Does Record feel like closure? | Yes — see §22. |
| Is the GPU cost justified? | **No.** |

Both refinement passes are complete. Neither produced a change to production source, which is
the correct outcome when the control is already at the quality bar.

---

## 24. Control A vs Variant B scorecard

Variant B is scored as the honest best case for Concept A: a competently built,
demand-rendered, orthographic depth-separated field on desktop with motion enabled, falling
back to Control A everywhere else. Scored 1–5, higher is better.

| # | Criterion | Control A | Variant B | Note |
|---|---|---|---|---|
| 1 | Product comprehension | **5** | 3 | Z would duplicate or contradict the Y depth axis |
| 2 | Visual distinctiveness | **4** | 4 | Draw. The control is already unlike anything generic; B risks *less* distinctiveness by drifting toward familiar WebGL idiom |
| 3 | Continuity | **5** | 5 | Draw — one persistent world either way |
| 4 | Proof chapter clarity | **5** | 4 | B's depth separation is unavailable under reduced motion; colour + legend always work |
| 5 | Authority clarity | **5** | 4 | A plane is not clearer than a labelled hard boundary |
| 6 | Recovery clarity | **5** | 4 | Position beyond the boundary already carries it |
| 7 | Accessibility | **5** | 4 | Canvas is `aria-hidden` at best; the control's `role="img"` description is genuinely informative |
| 8 | Reduced motion | **5** | 2 | B collapses to the control, having shipped a GPU pipeline to do it |
| 9 | Mobile quality | **5** | 2 | B serves zero mobile users; risks battery if forced |
| 10 | Performance | **5** | 2 | +21–26% app JS, a held GPU context, a disposal surface |
| 11 | Maintenance complexity | **5** | 2 | Second renderer, second rendering path, context-loss handling |
| 12 | Failure resilience | **5** | 3 | B adds init failure, context loss and dynamic-import failure as new modes |
| | **Total** | **59 / 60** | **39 / 60** | |

Variant B does not win a single criterion. It draws on two (continuity, visual
distinctiveness) and loses ten. The scoring was not tuned to justify prior effort — no
implementation effort was expended to justify, which is precisely why the gate was placed
before installation.

---

## 25. Final KEEP / REJECT decision

# `REJECT WEBGL`

Control A remains better. The production homepage stays DOM/SVG.

This is **SUCCESS B** as the brief defines it: the experiment proved the Phase 4 page is
stronger, and production is clean. WebGL was not rejected because it is hard, or because the
phase ran short — it was rejected because Phase 4 had already implemented the architecture
that makes Kage-class scroll worlds work, and the only thing left to buy was a renderer that
ARGUS's data does not need and whose depth axis ARGUS's semantics cannot honestly fill.

---

## 26. Packages retained / removed

- **Installed into the project: none.** `frontend/package.json` and `frontend/pnpm-lock.yaml`
  are unchanged from `2ee7843` (`git diff --stat` empty for both); neither contains `three`
  or `@react-three/*`.
- **Removed: none required**, because nothing was added. There is no dead graphics dependency
  and no lockfile restoration to perform.
- The costing install lived entirely in the session scratchpad, outside the repository, and
  never touched the workspace.

---

## 27. Tests

Run from `frontend/` with the established serialized configuration.

| Gate | Command | Result |
|---|---|---|
| Typecheck | `npx tsc --noEmit` | **PASS** — exit 0 |
| Lint | `npx eslint .` | **PASS** — 0 errors, 1 pre-existing warning (`_active` unused in `motion/primitives.tsx`, unchanged since Phase 1) |
| Unit | `npx vitest run` | **PASS** — 59 files / **478 tests**, 204.4s (see §27.1) |
| Temporal integrity | `npx vitest run tests/temporal-integrity.test.tsx` | **PASS** — 1 file / 8 tests, 5.0s |
| Playwright (full, all projects) | `npx playwright test` | **PASS** — **119 passed**, 7.8m (desktop + tablet + mobile + 4k) |
| Production build | `npx next build` | **PASS** — compile 17.9s, TS 26.5s, 10/10 static |
| Phase 6 captures | `npx playwright test e2e/phase6-capture.spec.ts --project=desktop` | **PASS** — 4/4 in 39.4s |
| Whitespace | `git diff --check` | **PASS** — exit 0 |

### 27.1 One real failure was found and fixed

The first full unit run came back **1 failed / 477 passed**, and the failure was caused by
this phase:

```
tests/no-double-hyphen-scan.test.ts
  "no file under frontend/e2e/ contains a repeated hyphen
   (the entire directory is M10.6-owned)"
```

`e2e/phase6-capture.spec.ts` had used a repeated hyphen as a prose dash in three places (one
file-header comment and two `test.describe` titles). ARGUS enforces M10.6 text compliance
across the whole of `frontend/e2e/`, so this was a genuine convention violation introduced by
the new capture harness, not a flake.

Fixed by rewording all three (`"Phase 6 screenshot capture harness for the WebGL/spatial
homepage proof"`, `"Phase 6 Control A (Phase 4 DOM/SVG homepage)"`, `"Phase 6 Control A under
reduced motion"`). The scan then passed 3/3, and the full suite returned to **478/478**.

This is worth recording precisely because Phase 6 changed no production source: the only
defect the gate could catch was one in the phase's own instrumentation, and it caught it.

### 27.2 Playwright count reconciled

**119 = 115 (Phase 5 baseline) + 4 (new Phase 6 Control A captures).** Every Phase 5 test
still passes, and the delta is exactly the new capture harness. That harness is documentation
and QA only; it asserts nothing about application truth beyond "this chapter composed at this
viewport without horizontal overflow".

Because **no production source file was modified in this phase**, any *other* change in these
results relative to Phase 5 would indicate flake or environment drift, not a Phase 6
regression. There was none.

### 27.2a Side effect of the full Playwright run, and how it was handled

Running the **full** suite re-executes `phase2-capture.spec.ts` and `phase4-capture.spec.ts`,
which regenerate their own screenshot directories. That rewrote 11 Phase 2 and 19 Phase 4
PNGs, which Phase 6's file-safety rules explicitly forbid ("do not overwrite Phase 4
screenshots").

No production source had changed, so the re-renders were the same compositions differing only
in antialiasing and timing — but the rule is a rule, and the files were restored with
`git checkout -- docs/frontend-revamp/phase2-screenshots docs/frontend-revamp/phase4-screenshots`.
Verified afterwards: the only working-tree entries are this document, the Phase 6 screenshot
directory, the new capture spec, and one generated Playwright artifact.

**Finding for Phase 7:** the capture specs are wired into the default Playwright project, so
*any* full-suite run silently rewrites historical phase screenshots. That is a documentation-
integrity hazard independent of Phase 6 — a prior phase's visual record can be mutated by a
routine test run. Consider moving the capture specs behind a dedicated project or a
`--grep-invert` tag so the release gate cannot touch them.

### 27.3 Production verification

`npx next build` then `npx next start`, probed with a headless Chromium pass over ten
scenarios. Console errors matching documented no-backend transport noise (`502`, proxy/live
feed failures) were tolerated; everything else was treated as a defect.

```
PASS  homepage                     h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  incidents                    h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  lab                          h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  architecture                 h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  engineering                  h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  investigate                  h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  theater REAL-INC-003         h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  evidence graph REAL-INC-005  h1=1 overflow=no canvas=0 err=0 warn=0 pageerr=0 hydration=0
PASS  homepage @390                overflow=no canvas=0
PASS  homepage reduced-motion      overflow=no canvas=0 role=img fields=10

ALL PRODUCTION ROUTES PASS
```

Exactly one `h1` per route, no horizontal overflow at 1440 or 390, no `console.error`, no
`console.warn`, no `pageerror`, and **no hydration mismatch** anywhere.

`canvas=0` on every route is the direct machine-checkable evidence for §25 and §26: the
`REJECT WEBGL` decision is not merely documented, it is verifiable in the production output.
Under reduced motion the homepage still exposes ten `role="img"` field elements (the sticky
desktop field plus the per-chapter in-flow marks), confirming §17: the accessible narrative is
complete with no canvas and no motion.

---

## 28. Protected contracts

**Explicitly unchanged.** No modification was made to: the backend API, SSE or event/replay
schemas, `IncidentPresentationProjection`, Theater cursor/prefix semantics, the Evidence Graph
persisted citation policy, V2 semantics, V3 semantics, remediation/policy semantics, approval
semantics, recovery semantics, route data authorities, or homepage accepted-artifact truth.

No backend work was performed: no API, no new evidence field, no graphics endpoint, no
streamed scene data. No parallel truth model was created — in the strongest possible sense,
since no scene exists.

The only files added are a screenshot harness, its output, and this document.

---

## 29. Remaining limitations

1. **The Variant B bundle figure is a projection, not a tree-shaken measurement.** The
   ~100–125 KB gzip range is derived from measured full-library artifacts; a real tree-shaken
   production build was not produced. The decision does not depend on where in that range the
   truth falls — the floor is already disqualifying — but the range is an estimate and is
   labelled as one throughout.
2. **No runtime GPU measurements exist**, because no variant was built. FPS, GPU memory and
   thermal figures are deliberately absent rather than invented.
3. **The rejection is architectural, not permanent.** If ARGUS ever acquires a genuinely
   source-backed third dimension — or a corpus view with thousands of simultaneous marks
   where SVG draw-call cost becomes real — the density and semantic arguments in §6 would
   need re-running. This document records *why* the answer is no today, so a future phase can
   check whether the premises still hold rather than re-litigating from scratch.
4. **Phase 5's five documented limitations carry forward unchanged** (see Phase 5 §23); none
   is a correctness blocker and none was touched here.

---

## 30. Phase 7 readiness

**READY.**

- Phase 5 was green and explicitly cleared the Phase 6 gate.
- The WebGL decision is resolved: `REJECT WEBGL`.
- No abandoned prototype is shipping — none was built.
- The package manifest matches the decision exactly: zero graphics dependencies.
- The homepage fallback is complete, because the homepage *is* the fallback.
- Reduced motion is complete and is a designed composition, not a degradation.
- Mobile is intentional: DOM/SVG only, chosen and documented.
- Accessibility is complete and unchanged.
- Product comprehension did not regress — no production source changed.
- Two visual refinement passes are complete.
- Control vs Variant is documented honestly, including the fact that Variant B won nothing.

Phase 7 (final holistic QA and polish) may begin.
