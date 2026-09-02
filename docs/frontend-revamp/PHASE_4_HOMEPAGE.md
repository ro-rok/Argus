# Phase 4 — ARGUS Homepage Cinematic Editorial Narrative

## 1. Verdict

**PASS.**

The homepage is no longer a stack of ten equal marketing sections. It is an eight-chapter guided
investigation with a persistent Investigation Field beside it, driven by one continuous scroll scalar,
built entirely from already-accepted ARGUS artifacts, and complete without motion, without WebGL, and
without a single new runtime dependency.

Full release gate green:

| Gate | Result |
| --- | --- |
| `npx tsc --noEmit` | PASS |
| `npx eslint .` | 0 errors, 1 pre-existing warning |
| `npx vitest run` | 59 files / 478 tests PASS |
| `npx playwright test` (full default set) | 110 tests PASS |
| `npm run build` | PASS |
| Production console (`/`, Theater, Evidence Graph, deep anchors) | 0 errors, 0 warnings, 0 page errors |
| Horizontal overflow at 390 / 820 / 1440 / 3840 | 0 px |

One genuine pre-existing regression was found and fixed on the way (see §23).

---

## 2. Skills

### 2.1 Already installed before Phase 4

`.claude/skills/` contained four skills, all copied during Phase 3:

- `animation-systems`
- `operational-enterprise-ai`
- `split-layout-technical`
- `technical-wireframe-info-layout`

### 2.2 Local MengTo Skills reference

Verified path (not assumed): **`.references/Skills-main/agent-skills/web-design/`** — 88 web-design
skills, plus `ui/` (3) and `media/` (2). The repository root also carries `.references/kage-main`,
`sketchbook-main`, `sylva-main`, `threeui-main`, `towers-main`.

### 2.3 Skills inspected

Frontmatter and use-cases read for 17 candidates: `build-awwwards-quality-sites`,
`cinematic-scroll-storytelling`, `editorial-tech`, `animation-on-scroll`,
`scroll-scrubbed-visual-sequence`, `editorial-portfolio-chapters`, `scroll-progress-timeline`,
`progressive-blur`, `masked-reveal`, `staggered-word-reveal`, `number-details`, `container-lines`,
`cinematic-gsap-lenis-motion-system`, `gsap-scrolltrigger-storytelling`, `scroll-world-storytelling`,
`documentary-brutalist-agency`, `product-proof-saas`.

### 2.4 Skills copied into `.claude/skills/`

Eight, each with its complete folder structure (`SKILL.md`, `REFERENCES.md`, `demo/`, `agents/`):

| Skill | Copied from |
| --- | --- |
| `build-awwwards-quality-sites` | `.references/Skills-main/agent-skills/web-design/build-awwwards-quality-sites` |
| `cinematic-scroll-storytelling` | `.references/Skills-main/agent-skills/web-design/cinematic-scroll-storytelling` |
| `editorial-tech` | `.references/Skills-main/agent-skills/web-design/editorial-tech` |
| `scroll-scrubbed-visual-sequence` | `.references/Skills-main/agent-skills/web-design/scroll-scrubbed-visual-sequence` |
| `scroll-progress-timeline` | `.references/Skills-main/agent-skills/web-design/scroll-progress-timeline` |
| `editorial-portfolio-chapters` | `.references/Skills-main/agent-skills/web-design/editorial-portfolio-chapters` |
| `container-lines` | `.references/Skills-main/agent-skills/web-design/container-lines` |
| `staggered-word-reveal` | `.references/Skills-main/agent-skills/web-design/staggered-word-reveal` |

> `.claude/` is listed in the repository `.gitignore`, so these copies are local tooling and do not
> appear in `git status`.

### 2.5 Skills applied, and where

| Skill | Applied as |
| --- | --- |
| `editorial-tech` | The primary aesthetic direction: asymmetric grid, oversized statement paired with mono utility labels, fine structural rules, restrained semantic accent, no centered SaaS hero. Visible in every chapter header and in the flattening of every card grid onto hairline rules. |
| `scroll-scrubbed-visual-sequence` | The persistent field's mechanic: one normalized progress value, a sticky stage in normal document flow, a **DOM/SVG renderer** (the skill's own recommendation for diagrams and accessible text), no implicit easing, reduced motion rendering a chosen static frame. Its "never make wheel delta or elapsed time the source of truth" rule is the reason scroll position alone drives the field. |
| `scroll-progress-timeline` | The chapter rail: data-driven ordered list, real headings, real anchors, `aria-current="step"`, a base line with a `scaleY` progress fill on the compositor, discrete reached-state under reduced motion, collapse below `xl`. |
| `container-lines` | The homepage container's two edge hairlines and the field's corner marks, at page/major-section level only, `pointer-events: none`, hidden under 640 px so they never crowd text. |
| `editorial-portfolio-chapters` | Chapter-sequence composition thinking: the page as distinct chapters with a decisive finale, rather than uniform sections. |
| `build-awwwards-quality-sites` | Used as the acceptance bar and the honesty rules: no stock imagery, no invented proof, no logo-wall theater, complete semantic page, visible focus, reduced-motion renders final states rather than shortened animations, validate the production build. Its GSAP/Lenis/Three.js prescriptions were explicitly overridden (see §12). |
| `staggered-word-reveal` | Its motion defaults (opacity + 20 px rise, expo-out `cubic-bezier(0.16, 1, 0.3, 1)`, reveal once on entry, keep content visible without JS) informed `ChapterReveal`. Implemented per-block rather than per-word, so the accessible name is never split. |
| `cinematic-scroll-storytelling` | Principles only: chaptered progression, sticky stage, section-by-section storytelling. Its Lenis + GSAP ScrollTrigger stack was rejected. |
| `animation-systems` (pre-installed) | Duration/easing discipline and reduced-motion rules, reconciled with ARGUS's own Phase 1 motion contracts, which take precedence. |

### 2.6 Skills rejected, with reasons

| Skill | Reason |
| --- | --- |
| `cinematic-gsap-lenis-motion-system`, `gsap-scrolltrigger-storytelling`, `gsap`, `masked-reveal` | All require GSAP, and `masked-reveal` additionally requires ScrollTrigger. Phase 4's package gate says prefer zero new runtime dependencies; the existing `motion@12` gives `useScroll`/`useTransform`/`useMotionValueEvent`, which covered every requirement. See §12. |
| `scroll-world-storytelling` | Overlaps `scroll-scrubbed-visual-sequence`, and two of its three production modes are scrubbed video and Three.js. Activating two scroll systems for one field would have been the exact mistake the brief warns about. |
| `animation-on-scroll` | Superseded by the already-installed `animation-systems` plus `staggered-word-reveal`; adding a third reveal pattern would have fragmented one page's motion language. |
| `documentary-brutalist-agency` | Billboard black-and-white brutalism is a different visual identity. Causal Cartography's mineral dark neutrals and restrained semantic colour are authoritative. |
| `product-proof-saas` | Prescribes a pale atmospheric shell and audience tabs; directly conflicts with the established dark instrument palette, and its "deterministic demo" framing risks reading as fake live activity. |
| `landing-page`, `pricing-page`, `company-logos` | Generic marketing structures. ARGUS has no customers to display and no pricing; a logo wall with no honest proof is explicitly forbidden by `build-awwwards-quality-sites` itself. |
| `progressive-blur` | Attractive, but it had no narrative role here and the brief calls out excessive glow as a defect class. Rejected rather than added decoratively. |
| `number-details` | Chapter numbering was already required by the chapter model; a separate decorative-numeral skill would have duplicated it. |
| All WebGL/Three.js/shader/particle skills (`build-threejs-scroll-worlds`, `threejs*`, `webgl-*`, `shaders-*`, `dither-*`, `atmosphere-background`, `globe-*`, `ambient-section-particles`, `unicorn-studio`, `vantajs`, …) | Phase 4 must succeed without WebGL; Phase 6 is the dedicated optional WebGL proof. None installed. |

---

## 3. Kage principles transferred

Studied: `.references/kage-main/README.md`, `PROMPT.md`, and the relevant orchestration inside
`index.html` (`measure()` / `progressFor()` / `wireNav()` / `wireHeroExit()` at lines ~4089–4400).

| Kage principle | ARGUS-native transfer |
| --- | --- |
| **One continuous position scalar.** Kage measures per-section anchors and maps scroll onto a *fractional* section index, then drives camera, rail, nav and foreground from that single number. | `NarrativeStage` measures the eight chapters from the real DOM and maps `scrollY` onto a fractional chapter index (2.37 = a third of the way from chapter 03 into 04). The field and the rail read the same value, so they can never disagree. |
| **A persistent visual layer that survives chapter handoffs and changes meaning.** | One `<svg>` in a sticky column spans hero through chapter 08. Its layers arrive in narrative order; two annotations that stop being true fade out rather than lingering. |
| **Composed handoffs rather than hard switches.** Kage's foreground layers arrive, hold while their section is active, then fade during the handoff. | Layer *k* begins arriving 0.42 chapters before chapter *k* and completes a quarter into it (`layerWindow`), so chapters overlap at the seam instead of snapping. |
| **Editorial typography: large statements, fine annotations, strong negative space.** | Each chapter is a mono number/title line, a mono question, an oversized statement `h2`, one lead paragraph, then content. Chapter 08's four figures are the only oversized data on the page. |
| **Foreground / structural middle / environmental background layering.** | Narrative column (foreground) · chapter rail and container hairlines (structural) · investigation field (environmental). |
| **Scroll as narrative input, never as a slideshow.** | Native scroll is authoritative; nothing intercepts wheel, snaps, or traps. |
| **Active chapter indication.** Kage's rail dots derive from `Math.round(progressFor(y))`. | The rail's active step derives from `Math.round(progress)`, and React only re-renders at the eight chapter boundaries. |
| **Reduced-motion equivalence that preserves the complete reading experience.** | Under `reduce` the field renders every state at once as a measured map, and the page is a complete editorial document. |
| **Anchor navigation honouring the motion preference.** Kage passes `behavior: REDUCE ? 'auto' : 'smooth'`. | ARGUS uses plain in-page anchors; the global reduced-motion block already forces `scroll-behavior: auto`. |

## 4. Kage principles explicitly rejected

Nothing environmental, thematic or technical was taken. Rejected outright: temples, torii, castles,
Kyoto imagery, lanterns, the vermilion moon, rain, drifting leaves, embers, fog; Japanese vertical
display typography; the near-black/amber/vermilion Kage palette; the Three.js scene, procedural
texture generation, the bloom/grain/vignette pipeline, and the live camera path; the custom cursor;
the preloader; the nav auto-hide-on-scroll (it removes orientation, which a technical product cannot
afford); and every line of Kage source and artwork. Kage's licence grants no reuse, and none was
taken: what transferred is compositional thinking only.

---

## 5. Before → after

| | Before (M10.3) | After (Phase 4) |
| --- | --- | --- |
| Structure | 10 sections of identical weight, each `border-t` + `Headline` + content | Hero + 8 numbered chapters + final CTA + chapter index |
| Hero | MetaLabel, display heading, paragraph, two buttons, one bordered card | Oversized statement, single-sentence thesis on a rule, real replay CTA, an accepted incident entering the field, and the field itself at its origin state |
| Continuity | None; sections were unrelated blocks | One scroll scalar; a persistent field that evolves across every chapter |
| Orientation | None | Chapter rail with `aria-current="step"`, per-chapter numbers, end-of-page chapter index |
| Surfaces | `rounded-xl` / `rounded-lg` cards on `bg-surface`, three repeated card grids | Hairline-ruled editorial blocks, gap-`px` bordered grids, no card radius |
| Human authority | One bullet inside a "Control" pillar | Its own chapter, with a gold boundary rule and the corpus's two real terminal outcomes |
| Recovery | One bullet inside the same pillar | Its own chapter contrasting action decision against recovery verification, by actor and by event distance |
| Metrics | Four `rounded-lg` stat cards, 4-up | Four oversized editorial figures on hairlines, 2-up, inside the Record chapter |
| Removed | `capability-pillars-section.tsx` (the generic Observe/Reason/Control 3-card grid) | Its content redistributed into chapters 02, 04 and 06, where it is now demonstrated rather than asserted |

---

## 6. Narrative architecture

The page argues one thesis: **ARGUS does not display an incident; it investigates one, and it is
explicit about what remains unproven.** Each chapter answers one question and hands off to the next.

Every factual claim is traceable to an accepted artifact, and every chapter prints its own provenance
line under a rule. There are no invented metrics, no live counters, no simulated dashboards and no
"AI thinking" theatre anywhere on the page.

## 7. Chapter model

Declared once in [`frontend/lib/homepage/chapters.ts`](../../frontend/lib/homepage/chapters.ts). The
rail, the anchors, the field's layer stack and the page all read it; none of them re-derives ordering.

| # | id | Title | Question | Statement (`h2`) | Source artifact |
| --- | --- | --- | --- | --- | --- |
| 01 | `disturbance` | Disturbance | What happened? | An incident begins as an incomplete signal. | REAL-INC-003 · evt-0 `alert_received` |
| 02 | `observation` | Observation | What do we actually know? | Evidence is gathered, not assumed. | REAL-INC-003 · `context_retrieved` and `tool_result` events |
| 03 | `investigation` | Investigation | What changed before the failure? | The investigation acquires an order. | REAL-INC-003 · projected replay timeline |
| 04 | `claim` | Hypothesis | What explanation fits the evidence? | A hypothesis is a claim, not a conclusion. | REAL-INC-003 · evt-22 / evt-23 causal hypothesis |
| 05 | `proof` | Proof | Does the citation actually support the claim? | **A valid citation is not proof** | REAL-INC-005 · replay, evidence appendix, falsification report |
| 06 | `authority` | Authority | What may the system do? | The system proposes. A human decides. | REAL-INC-001 and REAL-INC-003 · `approval_or_escalation` |
| 07 | `recovery` | Recovery | Did the system actually recover? | Recovery is verified, not declared. | REAL-INC-001 and REAL-INC-003 · `recovery` events |
| 08 | `record` | Record | What is left afterwards? | An investigation becomes a record. | `showcase/manifest.json` and the accepted corpus |

Every chapter has exactly one `fieldState`, and a type-level invariant keeps that list in step with the
field's layer stack. The model is presentation structure only: nothing writes to it, nothing persists
it, and no URL owns it. Chapter 04's rail title is *Hypothesis* rather than *Claim* deliberately — the
artifacts call it `causal_hypothesis_v3`, and it keeps the word "Claim" unambiguous in chapter 05.

## 8. Hero

- Left: mono eyebrow, the `h1` (`AI INCIDENT INVESTIGATION / FOR DISTRIBUTED SYSTEMS`), a one-sentence
  thesis set against a vertical rule, the primary CTA **Replay REAL-INC-003** plus **Follow the
  investigation** (`#disturbance`), then the accepted-incident strip under a hairline.
- Right: the investigation field at its **origin state** — measured, almost empty, holding one
  disturbance and a signal band with real gaps in it. The sticky field in the chapter stage below picks
  up from exactly this state, so the handoff reads as one continuous surface.
- The incident strip is the same six-event REAL-INC-003 micro-investigation as before
  (`evt-0 → evt-2 → evt-6 → evt-22 → evt-23 → evt-26`), recomposed from a bordered card into a
  chronological stage row with an inspector line on a cyan rule. Playback contract unchanged: bounded
  autoplay once on scroll into view, hold the final frame, reduced motion lands directly on it, Replay
  is an explicit user action.
- No paragraph-plus-two-buttons-plus-screenshot pattern; no stock imagery; no backend badge duplicated
  from the navigation.

## 9. Persistent visual layer

[`frontend/components/homepage/investigation-field.tsx`](../../frontend/components/homepage/investigation-field.tsx)
over [`frontend/lib/homepage/field-geometry.ts`](../../frontend/lib/homepage/field-geometry.ts).

The field is a coordinate space, not a picture:

- **x** — investigation time, from the alert to a closed record.
- **y** — evidence depth: raw observations low, causal claims above them.

| Layer | Chapter | What it means |
| --- | --- | --- |
| L0 structure | always | Column and depth rules plus corner marks. The field is measured before anything is put in it. |
| L1 | 01 | A red disturbance with three waves, and a grey signal band whose gaps are the message. Both this band and its "signal incomplete" label fade out once observations arrive. |
| L2 | 02 | 22 observation marks: cyan squares (logs), cyan circles (metrics), violet diamonds (retrieved context), one hollow grey square (deploy history, the simulated source). |
| L3 | 03 | The chronology axis with ticks, stems tying each observation to its tick, and a dashed observation frontier. |
| L4 | 04 | A claim node above the evidence plane with support lines from a minority of marks. |
| L5 | 05 | The cited path drawn bright cyan, a solid emerald **V2 structural** ring that closes, a severed dashed red **V3 semantic** ring, and a red strike through the cited path. |
| L6 | 06 | A gold vertical boundary the field stops at, with a gap at its centre and two outcome marks beyond it. Label set vertically along the rule. |
| L7 | 07 | A separately anchored recovery mark past the boundary: a pre/post pair inside measurement brackets, tied to the chronology axis, not to the claim. |
| L8 | 08 | A frame with solid corner squares closing the whole field, labelled `ONE INSPECTABLE RECORD`. |

Design constraints honoured:

- **Deterministic.** Every coordinate is computed once at module scope from a seeded `mulberry32` PRNG —
  never `Math.random()`, `Date.now()` or a measurement. Server render and first client paint are
  byte-identical, so the field can never become a hydration mismatch. Pinned by a test.
- **Zero React work on scroll.** Layer visibility is carried by ten CSS custom properties written
  directly by MotionValues onto a wrapper element. Scroll updates set numbers that only affect
  `opacity`; they never touch layout and never re-render React.
- **Not application state.** It is a narrative renderer over the chapter model. It reads no incident
  store, owns no URL parameter, and cannot influence the Theater or the Evidence Graph.
- **Never the sole carrier.** Everything it illustrates is stated in the chapter copy beside it. It is
  `role="img"` with `aria-labelledby` (title) and `aria-describedby` (a full prose description).

## 10. Evidence / proof chapter

Chapter 05 is the signature moment, composed as a four-row **proof ledger** the reader advances
themselves. Pending rows keep their label and their place in the sequence, so nothing appears out of
nowhere and the reader always sees how many steps remain.

| Row | Content, verbatim from the accepted artifacts |
| --- | --- |
| 01 Claim | REAL-INC-005's `failure_mechanism` value — *Cache Layer Failure / Thundering Herd* |
| 02 Cited evidence | the real `search_logs` call and its arguments, and **0 matches** |
| 03 Structural grounding (V2) | `Structurally grounded`, plus the backend's verbatim `grounding_status` string |
| 04 Semantic grounding (V3) | `Unsupported`, the real semantic-judge reason, and `semantic_judge:gpt-5.5` provenance |

The two verdicts are deliberately stacked and adjacent, and row 04 carries a red bottom rule: the
structural pass sits directly above the semantic verdict that contradicts the comfortable reading of
it. The teaching line is one sentence — *"V3 asks a different question: does the cited evidence
actually support what the claim says? Here it does not. The citation was never the proof."*

The verdict is never faked: every value flows through `buildGroundingCaseStudy`, which fails closed to
`unavailable` if the three artifacts disagree. The chapter exits into the real Evidence Graph deep link
`/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism`.

Chapter 04 sets this up honestly: REAL-INC-003's five real V3 causal dimensions, each naming the
evidence it cites, *all* structurally grounded. Chapter 05 then shows exactly what that guarantee buys.

## 11. Human authority chapter

Spatially and temporally distinct: the chapter opens with a full-width gold rule labelled
`HUMAN AUTHORITY BOUNDARY`, and the field's own gold boundary is the line every mark stops short of.

Rather than a glowing approve button, it shows the two real terminal states the accepted corpus
produced at the same gate:

- **REAL-INC-001** — `approved`, *Simulated remediation approved*, `decision=approved, reason=safe_simulated_execution_only`
- **REAL-INC-003** — `escalated`, *Auto-escalated, no approval requested*, with the artifact's own note
  that this incident's final status differs from REAL-INC-001/002

Both are presented as equal, quiet records. The closing line states what neither case did: ARGUS never
executed a remediation on its own authority, and remediation in the accepted corpus runs against
simulated infrastructure only. `buildAuthorityAndRecovery` fails closed if a transcript has no
`approval_or_escalation` event rather than describing a boundary the artifact does not record.

## 12. Recovery and memory chapters

**Chapter 07** separates the two things a "resolved" badge would collapse:

| | Action decision | Recovery verification |
| --- | --- | --- |
| REAL-INC-001 | Simulated remediation approved · actor `operator` | Chaos fault restored · actor `chaos_controller` · 1 event after the decision |
| REAL-INC-003 | Auto-escalated, no approval requested · actor `argus_agent` | Chaos fault restored by the test harness · actor `chaos_controller` · 1 event after the decision |

Different actors, different events, different columns, separated by a rule. The builder refuses to
render if a recovery event does not follow its boundary, and a test asserts that the recovery actors
never include `argus_agent` — recovery is demonstrably not self-reported. No checkmark, no confetti;
the field's recovery glyph is a pre/post measurement pair inside brackets, because recovery is a
reading taken afterwards.

**Chapter 08** is what remains: four oversized figures (5 real incidents, 3 fault classes, 0/13
false-support cases, 17 disclosed limitations), then fault-class breadth, the REAL-INC-001→003
engineering arc, the model-comparison rows, and the architecture teaser — each as an `h3` subsection
under the chapter's single `h2`. It leads into the final CTA.

## 13. Motion architecture

**One scalar.** `NarrativeStage` measures each chapter's top from the real DOM, offsets by 30 % of the
viewport (so a chapter becomes current when its header reaches the upper third — anchoring on centres
left the very tall final chapter inactive while it was being read), forces the anchor array strictly
increasing, and maps `scrollY` onto a fractional chapter index. Re-measured on resize, on
`ResizeObserver`, once after fonts settle, and once after 600 ms for lazy sections. No polling loop.

**Where motion is spent.**

| Motion | Duration | Token |
| --- | --- | --- |
| Rail active state, stage dot/label colour | 220 ms | `--motion-control` |
| Existing operational primitives (`FadeInNewData`, `ResolveStatusBadge`) | 140 / 220 / 300 ms | unchanged Phase 1 contracts |
| Chapter opening block reveal, once on entry | 560 ms | `motionDuration.narrative`, `motionEasing.editorial` |
| Field layer handoffs | scroll-linked, no implicit easing | overlapping windows, ~0.64 chapters wide |

Nothing exceeds the narrative token. No multi-second wait gates any text.

**What was deliberately not built:** no scroll-jacking, no wheel interception, no section snapping, no
drag gestures, no keyboard trapping, no smooth-scroll engine, no idle `requestAnimationFrame`, no
continuously animated offscreen content, no rotation, no constant zoom, no parallax that carries
meaning.

## 14. Story vs Engineering

The mode is used where the homepage genuinely has two densities of the same truth, and nowhere else:

| Surface | Story | Engineering |
| --- | --- | --- |
| Chapter 04 causal claim | "Cites 1 evidence record" | the full `incident:REAL-INC-003:tool:…` evidence IDs, plus the verbatim `grounding_status` string |
| Chapter 06 authority | outcome title and detail | the event id and the machine-readable decision line |
| Chapter 07 recovery | titles and actors | the verbatim `fault_restoration_*` summary |
| Chapter 08 metrics | value, label, caption | plus the `source` provenance tooltip (pre-existing behaviour) |
| Global rhythm | editorial spacing | `.argus-chapter` padding tightened from 7 rem to 3 rem, matching how every other ARGUS surface behaves |

Both modes read identical underlying values; the existing `homepage-mode.test.tsx` still asserts that.

## 15. Desktop (1440)

Three-column grid at `xl`: `5.75rem` rail · narrative column · 45 % field.

- Rail lives in its own grid track and is `position: sticky`, so it can never overlap the editorial type
  at any width — the first refinement pass fixed exactly that collision.
- The field is a sticky, viewport-height stage that spans the whole chapter run.
- At `lg` (1024–1279) the rail track collapses and the grid becomes narrative + 46 % field.
- Verified: 1 `h1`, 9 `h2`, 8 chapter sections, 0 px overflow, 0 console problems, `#main-content`'s first
  child capped at 1440 px even at a 3840 px viewport.

## 16. Tablet (820)

Single column. No sticky field, no rail. Each chapter renders its **own** compact in-flow field at that
chapter's state, at roughly 780 × 520 — large enough that the glyphs read clearly, which is where this
breakpoint is actually strongest. The chapter number/title header carries orientation; the end-of-page
chapter index carries navigation. Verified: 0 px overflow, 0 console problems.

## 17. Mobile (390 × 844)

Deliberately designed, not a shrunken desktop:

- The `h1` sets to five lines and holds the opening on its own.
- The hero's stage list stacks vertically instead of wrapping horizontally.
- Each chapter gets one compact field mark; every text annotation inside the SVG — including the claim
  node's own label — is dropped at this size rather than rendered at ~4 px.
- No sticky choreography, no rail, no hover-dependent interaction.
- Content order follows narrative order exactly; the CTA is repeated in the hero and the finale.
- Verified: 0 px overflow, 0 console problems.

## 18. Accessibility

- One `h1`; every chapter a `<section>` with a real anchor id, `aria-labelledby` pointing at its own
  `h2`; chapter 08's blocks are `h3`.
- Chapter rail is a labelled `<nav>` containing an ordered list of real `<a href="#…">` anchors with
  `aria-current="step"` on the active chapter and a visually hidden purpose sentence on each link, so
  it is never decoration-only. Verified by keyboard: focus lands on the anchor, `Enter` updates the hash
  and scrolls, and `aria-current` follows.
- A second, always-visible **Chapter index** `<nav>` at the end of the page carries the same eight
  anchors for any viewport where the rail is not rendered.
- The field is `role="img"` with a title and a full prose `aria-describedby` description; a test asserts
  every rendered field instance carries it.
- No colour-only information anywhere: every semantic colour is paired with a text label
  (`REAL SOURCE` / `SIMULATED`, `approved` / `escalated`, `Structurally grounded` / `Unsupported`).
- No scroll-position-only information: the rail's state duplicates what each chapter header prints.
- Visible focus everywhere via the project's `:focus-visible` outline plus `focus-visible:ring-2`.
- 200 % zoom equivalent (720 px CSS width) verified at 0 px overflow.
- The page is fully usable with every animated layer removed.

## 19. Reduced motion

Under `prefers-reduced-motion: reduce` the homepage becomes an intentional composition, not a fallback:

- `useScroll` output is not passed to anything. The field renders `complete` — **every layer drawn at
  once**, turning the sequence into a measured map of the whole investigation, with both time-bound
  annotations held rather than faded.
- The rail's progress line renders at the reached step with a plain `scaleY` transform, no interpolation.
- `ChapterReveal` returns a plain `<div>`: no `initial`, no `whileInView`, no motion component mounted at
  all. Nothing is deferred behind an animation.
- The hero lands directly on its final real frame, and Replay re-lands on that same frame rather than
  forcing an animated replay against the stated preference.
- Every chapter stays in normal document flow. No parallax, no line-draw dependency, no camera metaphor.
- State semantics are unchanged: same chapters, same facts, same CTAs.
- Verified by screenshot (`desktop-1440-reduced-motion-*`) and by unit test.

## 20. Performance

- **No new runtime bytes.** Zero packages added.
- **No idle RAF.** The only scroll work is one passive listener via `useScroll` plus the transforms it
  feeds. There is no animation loop, no timer, and no offscreen animated content.
- **No scroll re-renders.** Layer opacities are written as CSS custom properties by MotionValues,
  bypassing React entirely. React re-renders only at the eight chapter boundaries, for the rail.
- **No layout thrash.** Every scroll-driven property is `opacity` or `transform`. Measurement happens on
  mount, on resize, on `ResizeObserver`, once on fonts-ready and once at 600 ms — never in a loop.
- **No layout shift from the visual layer.** The field is deterministic and server-rendered, so it paints
  with the first HTML rather than appearing after hydration. Hero loading states reserve `min-h`.
- **No images.** The entire visual layer is inline SVG and CSS. No stock photography, no generated
  backgrounds, no decorative assets of any kind.
- Below-the-fold chapters remain `next/dynamic`-split (11 chunks) while still server-rendering into the
  initial HTML, so meaningful content is present without JavaScript.
- `npm run build` succeeds; `/` remains a statically prerendered route.

## 21. Packages and dependency decisions

**Zero new packages. Zero removed.**

Considered and rejected/deferred:

| Package | Decision | Reasoning |
| --- | --- | --- |
| `gsap` + `ScrollTrigger` | **Rejected.** | Four selected reference skills recommend it. But every capability Phase 4 needed — normalized scroll progress, sticky stages, reversible scrubbing, transform interpolation, in-view reveals — is already provided by `motion@12` (`useScroll`, `useTransform`, `useMotionValueEvent`, `whileInView`), which is installed, already used by the Theater and the Evidence Graph, and already wired to `useReducedMotionSafe` for hydration-safe reduced motion. Adding GSAP would have introduced a second animation system controlling the same properties, which `build-awwwards-quality-sites` itself forbids. No limitation in the current Motion implementation was encountered. |
| `lenis` / `locomotive-scroll` | **Rejected.** | Smooth-scroll engines replace native scrolling with a JS-driven transform. That directly contradicts Phase 4's "normal browser scroll remains authoritative" rule, degrades keyboard and assistive-technology scrolling, adds a per-frame RAF loop the performance budget forbids, and must be bypassed entirely under reduced motion anyway. |
| `three` / `@react-three/fiber` / `drei` | **Deferred to Phase 6.** | Phase 4 must succeed on DOM/SVG alone, and it does. None installed. |

## 22. Screenshots and refinement passes

`docs/frontend-revamp/phase4-screenshots/` — 30 captures, produced by
[`frontend/e2e/phase4-capture.spec.ts`](../../frontend/e2e/phase4-capture.spec.ts). Phase 0–3
screenshot directories are untouched (any incidental rewrites from running the release gate were
restored to `HEAD`).

**Inventory**

- 1440: `01-hero`, `02-chapter-disturbance` … `09-chapter-record`, `proof-ledger-complete-citation-is-not-proof`, `authority-boundary`, `final-cta`, `chapter-claim-engineering-mode`, `reduced-motion-hero`, `reduced-motion-chapter-proof`, `reduced-motion-full-page`
- 820: `01-hero`, `chapter-investigation`, `chapter-proof`, `chapter-authority`, `chapter-recovery`, `final-cta`
- 390 × 844: `01-hero`, `chapter-observation`, `chapter-investigation`, `chapter-proof`, `chapter-authority`, `chapter-recovery`, `chapter-record`, `final-cta`

Every capture asserts zero horizontal document overflow before it is written.

**Refinement pass 1** — defects found in the first capture set and fixed:

1. The chapter rail was `position: fixed` at the viewport edge and **overlapped the `h1` and body copy**
   at 1440. Rebuilt as a real grid track with `position: sticky`.
2. The hero's right half was a large dead zone; the field was not present in the hero at all. The field's
   origin state now occupies it, and the incident strip moved into the left column.
3. The field rendered at ~460 px in a 630 px column. Column rebalanced and the field given `w-full`.
4. The capture harness used `element.offsetTop`, which is relative to the positioned homepage container,
   so every chapter screenshot was one chapter short. Switched to `getBoundingClientRect().top + scrollY`.
5. The structural grid was drawn at `--rule-quiet` and effectively invisible at hero scale. Raised to
   `--rule-standard` at 55 % opacity.
6. The claim node's text rendered at ~4 px in the compact mobile field. All SVG text is now dropped in
   compact mode.
7. Ledger and causal-claim label columns were 16 rem/15 rem inside a ~570 px column, crushing the content
   measure. Narrowed to 11 rem.

**Refinement pass 2** — defects found in the second capture set and fixed:

1. **"signal incomplete" and "observation frontier" persisted as stale assertions** over a field that had
   moved on. Added two lifecycle variables so both fade out when they stop being true (and are held under
   reduced motion, where the field is a map rather than a sequence).
2. The chapter-08 metric grid was 4-up inside a ~570 px column, wrapping labels to four lines. Now 2-up.
3. The rail showed `07 RECOVERY` while the reader was in chapter 08, because anchors were measured at
   chapter centres and chapter 08 is very tall. Anchors moved to the upper-third rule.
4. The `human authority` field label collided with the cited-observation mark. Rotated onto the boundary
   rule itself and given the gold semantic colour.
5. Chapter 08's record frame was not legibly distinct. Corner squares enlarged and recoloured, and the
   frame labelled `ONE INSPECTABLE RECORD`.
6. `observation frontier` and the rotated boundary label touched under reduced motion. Frontier label
   re-anchored to the left of its line.
7. Chapter 07's three-column row was cramped at the narrative measure. Restructured to an incident-id
   header with a two-column action/recovery pair, the recovery half set on an emerald rule.

## 23. Tests

| Command | Result |
| --- | --- |
| `npx tsc --noEmit` | PASS |
| `npx eslint .` | 0 errors, 1 warning (`components/motion/primitives.tsx:146` `_active` unused, pre-existing) |
| `npx vitest run` | **59 files / 478 tests PASS** (baseline 55 / 442) |
| `npx playwright test` | **110 tests PASS** across desktop / tablet / mobile / 4k projects |
| `npm run build` | PASS |
| `git diff --check` | clean |

New test files (4 files, 36 tests):

- `tests/homepage-chapters.test.ts` — chapter model invariants, `fractionalChapter` clamping/monotonicity/
  zero-span safety, layer-window ordering.
- `tests/homepage-field-geometry.test.ts` — determinism across re-import (the hydration guarantee),
  bounds, and the spatial relationships the diagram's meaning depends on: observations below the claim
  plane and above the axis, nothing crossing the authority boundary, recovery beyond it, cited
  observations a strict minority.
- `tests/homepage-authority-recovery.test.ts` — both real boundary outcomes present, recovery strictly
  later and attributed to a non-agent actor, fail-closed on a missing boundary/recovery/empty corpus,
  and the causal-claim builder's five-dimension completeness and fail-closed behaviour.
- `tests/homepage-narrative.test.tsx` — eight landmarked chapter sections with anchor ids, statements as
  `h2`, questions and provenance rendered, the chapter index as real anchors, reduced-motion flow
  completeness, the field's text alternative, and CTAs pointing at real routes.

Modified tests:

- `tests/homepage-fixtures.ts` — routes REAL-INC-001's real bundled `replay.json`, needed by the
  Authority and Recovery chapters. Real artifact, not a synthetic payload.
- `tests/homepage-a11y.test.tsx` — one `waitFor` given a 5 s window. The narrative now splits into eleven
  `next/dynamic` sections and in jsdom each is a separate module resolution; the **assertion is
  unchanged**, only the wall-clock room it is given.

**Pre-existing regression found and fixed.** `tests/no-double-hyphen-scan.test.ts` forbids repeated
hyphens anywhere under `frontend/e2e/`. `e2e/phase3-capture.spec.ts` line 68 violated it at `HEAD`
(`cf5f3ea`), so `pnpm test` was already failing before Phase 4 began. Both that line and one line in the
new Phase 4 capture spec were reworded; the scan is green.

## 24. Protected contracts

Verified unchanged. No file under `backend/`, `showcase/`, `frontend/lib/investigation/`,
`frontend/components/theater/`, `frontend/components/evidence/`, `frontend/stores/` or
`frontend/lib/api/` was modified in this phase.

- **Backend API, SSE, replay/event schemas** — untouched; no backend file changed.
- **`IncidentPresentationProjection`** — untouched. The homepage is driven by its own `lib/homepage/*`
  builders. The one shared reader is `projectFromReplayTranscript` in chapter 03's Theater preview,
  which pre-dates Phase 4 and is unchanged.
- **Theater prefix semantics, Playback Rail, Human Authority Boundary, Outcome/recovery** — untouched.
- **Evidence Graph persisted citation policy, V2 semantics, V3 semantics, policy/remediation semantics,
  approval behaviour, recovery behaviour** — untouched. The homepage reads V2/V3 verdicts through the
  existing `buildGroundingCaseStudy` and `deriveStructuralGroundingStatusValue`; it computes no verdict
  of its own.
- **URL state ownership** — unchanged. `?claim=` remains the Evidence Graph's; `?tab=` remains the Lab's.
  The homepage introduces **no** URL state: chapter position lives only in scroll and in in-page
  fragments, which is browser navigation, not application state.
- **Lab / route authorities** — untouched.
- **Existing homepage e2e contract** — `e2e/homepage.spec.ts` passes byte-identical. When new chapter copy
  made its non-exact `getByText("Cited evidence")` selector ambiguous, the **copy** was reworded rather
  than the spec, so the contract still proves the same behaviour.
- **No fake metrics or fake runtime state.** Every number, verdict, actor and status on the page is read
  from an accepted artifact by a builder that fails closed to `unavailable` rather than substituting a
  placeholder.

## 25. Remaining limitations

1. **The field's mark positions are illustrative, not a one-to-one rendering of a specific run.** The 22
   observation marks mirror the *shape* of a real accepted run (nine `search_logs`, four
   `query_metrics`, one `list_recent_deploys`, three `context_retrieved`) without claiming to be that
   run's coordinates. The exact counts live in the chapter copy, which is artifact-derived. This is
   documented in the module and is deliberate; the alternative would be a second, drifting projection of
   the Theater's chronology.
2. **The chapter rail is not rendered below 1280 px.** Orientation at narrower widths comes from each
   chapter's own numbered header plus the end-of-page chapter index. That is a designed trade, but a
   tablet reader has no persistent progress indicator.
3. **Eleven `next/dynamic` sections mount immediately**, firing showcase fetches for chapters the visitor
   has not reached. This is the pre-existing M10.10 note, unchanged: gating mounts behind
   `IntersectionObserver` would improve first-load work but would change what the server renders, and
   Phase 4 chose to preserve server-rendered meaningful content instead.
4. **`components/motion/primitives.tsx:146` lint warning** (`_active` unused) is pre-existing and was left
   alone; it is outside Phase 4's scope.
5. **Playwright runs against `next dev`** per the project's serialized runner configuration, which was not
   changed. Production verification was done separately against `next start` on port 3200.

## 26. Phase 5 readiness

**READY.**

| Criterion | Status |
| --- | --- |
| Homepage materially transformed, not restyled | Eight-chapter narrative, persistent field, new hero, two new chapters, one generic card grid deleted |
| Narrative feels continuous | One scroll scalar; overlapping layer handoffs; field survives from hero to finale |
| Kage influence is principles/craft only | No imagery, palette, code, typography or environment taken |
| ARGUS identity distinct | Causal Cartography palette, typography, rules, semantic roles and motion contracts all preserved |
| Accepted artifacts drive factual claims | Every builder fails closed; nothing fabricated |
| DOM/SVG succeeds without WebGL | No Three.js, no shaders, no canvas |
| "Citation is not proof" legible | Chapter 05's `h2` and its four-row ledger |
| Human authority boundary clear | Its own chapter, gold rule, two real outcomes |
| Recovery distinct from action | Separate columns, actors and event distances |
| CTA leads to a real product surface | `/incidents/REAL-INC-003`, `/incidents/REAL-INC-005?view=evidence-graph&claim=…`, `/investigate` |
| Desktop / tablet / mobile intentionally designed | Three distinct compositions, verified |
| Reduced-motion page complete | Field as a measured map; no motion components mounted |
| Accessibility passes | Headings, landmarks, anchors, `aria-current`, text alternatives, focus, 200 % zoom |
| Two screenshot refinement passes complete | 7 defects fixed in pass 1, 7 in pass 2 |
| Full tests / Playwright / build pass | 478 unit, 110 browser, build green |
| Production console clean | 0 errors, 0 warnings across four routes |
| No Theater / Evidence Graph / projection contracts changed | Confirmed in §24 |
| No fake metrics or runtime state | Confirmed in §24 |
