# ARGUS Frontend Revamp — Phase 8: Motion, Micro-Interactions, and Homepage Hero Elevation

## 1. Phase 8 verdict

**PASS.**

The homepage no longer reads as a sequence of static editorial screenshots. The
hero composes itself at first paint, the eight chapters arrive as sequences
rather than as one block fade, the persistent Investigation Field now resolves
each chapter's argument step by step instead of as a single opacity ramp, and
the two moments the product exists to make legible — a semantic check that does
not close, and a recovery that arrives separately from the action — are now
carried by motion as well as by layout and words.

The verdict is not "the tests are green". It is that the before/after frame
sequences in `phase8-screenshots/frames/` show a materially different product:
the baseline's frame 0 is identical to its frame 20, and the Phase 8 sequence is
an authored composition from 0ms to roughly 1.5s.

Cost: **zero new packages**, **+6.2 KB gzipped (+1.24%)** total client JS and
CSS, **no long tasks** during a fast flick, **fewer** DOM mutations during a
full-page scroll than the baseline, and a reduced-motion path that is now
strictly better than before (see §20).

---

## 2. Motion audit (Pass 0)

Recorded against commit `68ca48e`, at 1440x900, as a 20-frame sequence of the
hero entrance plus per-chapter stills. The audit's single most important finding:

> **The hero's frame 0 and frame 20 are pixel-identical for the eyebrow, the
> h1, the thesis, both CTAs, and the entire Investigation Field.** Nothing
> animated. The only motion on the page was a 140ms opacity fade on the hero's
> stage text and the field's scroll-driven layer opacity.

| # | Surface | Current interaction | Current animation | Problem | Desired response | Category | Pri | Reduced motion |
|---|---|---|---|---|---|---|---|---|
| 1 | Hero, all of it | none | **none** | Dead first ten seconds; the page paints as a finished screenshot | Authored entrance: frame, eyebrow, headline, thesis, CTAs, strip | editorial | P0 | settled instantly |
| 2 | Hero field L0/L1 | none | **none** | Structure and disturbance simply exist | Frame corners and rules draw, then the disturbance materialises | editorial | P0 | drawn complete |
| 3 | Hero field idle | none | **none** | Nothing alive while the reader is stationary | 2.5px/32s whole-field drift; pointer depth on fine pointers | ambient | P1 | removed |
| 4 | Hero stage strip | autoplay once | colour only; 140ms text fade | Stage progression nearly invisible | Marks materialise, current mark scales, record hands off | stateChange | P0 | final frame |
| 5 | CTA arrow | hover | none | Buttons feel inert | Arrow leans toward its destination | control | P1 | instant |
| 6 | Chapter header | scroll | ONE opacity + y18 block, 560ms | Exactly the generic reveal the brief forbids | Rule draws, number, question, statement word groups, lead | editorial | P0 | settled |
| 7 | Chapter body | scroll | **none** | Chapter content never revealed; only the header did | Deferred body reveal after the header settles | editorial | P0 | settled |
| 8 | Field layer 5 (proof) | scroll | one opacity ramp for path + V2 + V3 + strike | The signature idea arrived as one undifferentiated fade | Path draws, V2 closes, pause, V3 fails to close, strike lands | relationship | P0 | complete |
| 9 | Field layer 6 (authority) | scroll | one opacity ramp | The boundary just appeared | Boundary draws outward; outcomes follow | relationship | P0 | complete |
| 10 | Field layer 7 (recovery) | scroll | one opacity ramp | Recovery read as attached to the action | Brackets, then the pre reading, then the post reading, visibly later | stateChange | P0 | complete |
| 11 | Hero to chapter 01 handoff | scroll | none | Two copies of the field on screen at once, at different heights | One complementary crossfade | editorial | P0 | both at rest |
| 12 | Chapter rail | scroll | colour + progress scaleY | Active item had no positional feedback | One marker that travels | selection | P1 | static at step |
| 13 | Proof ledger | click x3 | rows swap instantly; 140ms badge scale | Weakest motion on the most important idea in the product | Trace draws, V2 ring closes, pause, V3 ring fails to close, trace severed | relationship | P0 | instant rows |
| 14 | Authority boundary | scroll | none | The gold rule was simply drawn | Rule closes outward, then both outcomes arrive identically | relationship | P0 | complete |
| 15 | Recovery | scroll | none | Two columns appeared together | Action first, real gap, then verification | stateChange | P0 | complete |
| 16 | Nav link | hover | underline scaleX | Already correct | Keep; token the duration | control | P3 | 1ms |
| 17 | RouteViewSwitcher tabs | click | border toggles | No selection movement | One indicator that travels | selection | P1 | static border |
| 18 | Theater frontier | scrub | jumps in px | The scrub cursor teleported | translateX transition on the cursor only | inspect | P1 | instant |
| 19 | Theater record mark | select | bg + ring | Selection not tactile | Glyph scale on select | selection | P2 | instant |
| 20 | Evidence Graph claim | select | ring toggles | Selection not tactile, and the ring conflates selected with related | Left marker grows in for selected only | selection | P1 | instant |
| 21 | Evidence Graph ledger | select | swaps instantly | No inspector handoff | Keyed inspector fade | inspect | P1 | instant |
| 22 | Backend health badge | resolves | 140ms scale | Pops into the nav on every load | Left as is (see §25) | stateChange | P2 | opacity only |

### Where motion was deliberately NOT added

- **Status dots.** No pulse anywhere. Liveness is a claim about the system.
- **Recovery.** No connector, no travelling mark, nothing at all running from
  the action column into the verification column. Joining them would assert
  that the action produced the recovery.
- **Authority.** Approval gets no warmer entrance than escalation; they share
  one beat, asserted by a test.
- **Numbers.** Nothing counts up. Every figure is a real artifact value.
- **Scrubbing.** Future records stay absent, never faded.
- **Approval.** No optimistic animation of any kind.
- **Dense tables.** Removed in refinement pass B; see §25.

---

## 3. Skills

Inspected under `.claude/skills/`:

| Skill | Used? | What was taken, or why not |
|---|---|---|
| `animation-systems` | **Applied** | The category grammar (control / selection / inspect / state change / relationship / editorial) and the discipline of binding durations to a small named table. ARGUS's own Phase 1 tokens supplied the numbers. |
| `staggered-word-reveal` | **Applied, modified** | Word-group reveal on the hero h1 and every chapter h2. Rejected its per-character splitting: ARGUS's heading contracts are asserted through the accessible name, so the text stays one uninterrupted node per group (see §21). |
| `cinematic-scroll-storytelling` | **Partially applied** | Chapter choreography and the scroll handoff. **Rejected**: Lenis (banned), GSAP ScrollTrigger (would fight the existing chapter scalar), the immersive preloader (banned), and sticky card stacks (wrong for a forensic instrument). |
| `scroll-scrubbed-visual-sequence` | **Applied in principle** | The field's intra-layer sequencing is a reversible scroll-controlled transformation over normalized progress. Implemented against the existing scalar rather than the skill's own pinning machinery. |
| `optimize-web-animations` | **Applied** | Compositor-only properties, no new rAF, pause-when-hidden reasoning, and the removal of blanket `will-change`. |
| `editorial-tech` | **Consulted** | Confirms the existing Phase 1 direction; no new device adopted. |
| `operational-enterprise-ai` | **Consulted** | Reinforced the approvals/authority restraint already in place. |
| `container-lines` / `framed-grid-layout` | **Already applied** in Phase 4/5 | Phase 8 only made the existing rules *draw*. |
| `build-awwwards-quality-sites`, `build-threejs-scroll-worlds`, `threejs` | **Rejected** | Require GSAP, one smooth-scroll engine, and/or WebGL. Phase 6 rejected WebGL; the brief bans Lenis and scroll-jacking. |
| `audit-ai-design-slop` | **Applied as a filter** | Used as the checklist for what NOT to add. Nothing on its banned list appears: no glowing blobs, orbiting nodes, particles, gradients, cursor followers, fake charts, or animated numbers. |

---

## 4. Animation technology decision

**Motion (`motion@12.42.2`) only. Zero new packages.**

`package.json` and `pnpm-lock.yaml` are byte-identical to `HEAD` (verified by
`git diff --name-only`).

The division of labour is deliberate and is the phase's main architectural
decision:

**CSS owns the entrance choreography.** The hero and the chapters animate
through CSS keyframes driven by two custom properties (`--argus-delay`,
`--argus-dur`) that components emit from one TypeScript timeline module.
Reasons, in order of weight:

1. It starts **at first paint**, not at hydration. A JavaScript entrance would
   leave ARGUS's own thesis invisible until the bundle arrived.
2. It **cannot produce a hydration mismatch**, because the server and the
   client emit identical markup and the browser owns the clock.
3. It costs **zero React renders**, preserving the Phase 4 property that
   scrolling the homepage never re-renders React.
4. The whole block sits behind `@media (prefers-reduced-motion: no-preference)`,
   so a reduced-motion reader is never served a rule that could hide content —
   not even for one frame before hydration. This is strictly better than the
   previous `motion`-based reveal, which server-rendered `opacity: 0`.
5. One media query compresses the entire sequence for tablet and phone, which
   is why beats are emitted as unitless numbers.

**Motion owns everything interaction-driven**: the proof ledger, the verdict
rings, selection markers, the shared tab indicator, the chapter-rail marker, the
inspector handoffs, the field's scroll-linked MotionValues, and the pointer
depth springs.

---

## 5. GSAP

**Not added.** No requirement survived examination.

- A *master timeline* is not needed: the hero is a one-shot sequence of ten
  elements, which CSS expresses declaratively and starts earlier than GSAP
  could.
- *Multi-element scroll choreography* already has a single authoritative source
  in the Phase 4 fractional chapter scalar. ScrollTrigger would either duplicate
  it (banned by the brief) or read it, in which case GSAP adds nothing.
- *SVG timeline choreography* is handled by `stroke-dashoffset` driven from that
  same scalar, which is reversible by construction — a property a timeline would
  have to be carefully configured to preserve.

Adding GSAP would have meant a second animation runtime, a second scroll
authority, and roughly 25 to 70 KB gzipped, to express the same sequences less
reversibly. The bar the brief set ("identify an actual requirement that the
current Motion architecture handles poorly") was not met.

---

## 6. Package and bundle delta

Measured by building `HEAD` and the Phase 8 tree with the same toolchain and
gzipping every emitted `.js` and `.css` under `.next/static`.

| | Baseline (`HEAD`) | Phase 8 | Delta |
|---|---|---|---|
| Client assets | 37 files | 37 files | 0 |
| Raw total | 1673.4 KB | 1695.9 KB | **+22.5 KB** |
| **Gzipped total** | **495.8 KB** | **502.0 KB** | **+6.2 KB (+1.24%)** |
| CSS gzipped | 15.3 KB | 16.3 KB | +1.0 KB |
| Dependencies | unchanged | unchanged | **0** |

For comparison, Phase 6 rejected WebGL at an estimated +100 to 125 KB gzipped.
Phase 8 delivers the motion layer for about one twentieth of that.

---

## 7. Hero: before and after

**Before.** Every element of the hero was painted at full opacity in the first
frame: the eyebrow, the four-line headline, the thesis, both CTAs, the strip's
rule and identifiers, and the entire Investigation Field including its grid,
disturbance mark and rings. The only thing that ever moved was the six-frame
REAL-INC-003 stage advance, and its text change was a 140ms opacity fade small
enough to miss. The right-hand 42% of the composition was a still image for the
entire time a reader spent there.

**After.** The composition assembles. Two hairlines draw the frame it is set on.
The category line arrives. The headline lifts out of its own clipping boxes in
four word groups. The thesis rule draws downward and the sentence rises against
it. The two calls to action arrive in order. Beside all of it, the field is
measured — corners, then columns, then depth bands — and only then does the
disturbance enter it with its rings drawing outward. Once settled, the field
carries a 2.5px drift over 32 seconds and a 4px pointer depth response on two
planes, and nothing else on the page moves at all.

---

## 8. Hero choreography timeline

Declared once in `lib/motion/homepage-choreography.ts` and asserted by
`tests/homepage-choreography.test.ts`. All values in ms from first paint.

**Structure track** — the measure, before anything is set on it:

| Beat | Delay | Duration |
|---|---|---|
| `frameRule` (above the eyebrow) | 0 | 520 |
| `stripRule` (above the accepted replay) | 110 | 520 |
| `stripLabel` | 170 | 420 |

**Content track** — in reading order:

| Beat | Delay | Duration |
|---|---|---|
| `eyebrow` | 60 | 420 |
| `headline1` "AI INCIDENT" | 150 | 620 |
| `headline2` "INVESTIGATION" | 215 | 620 |
| `headline3` "FOR DISTRIBUTED" | 275 | 620 |
| `headline4` "SYSTEMS" | 335 | 620 |
| `thesisRule` | 460 | 520 |
| `thesis` | 520 | 620 |
| `ctaPrimary` | 610 | 420 |
| `ctaSecondary` | 665 | 420 |

**Field track** — offset from `fieldOrigin` at 200ms:

| Beat | Offset | Duration |
|---|---|---|
| `corners` | 0 | 560 |
| `columns` | 120 | 620 |
| `depths` | 200 | 620 |
| `signal` | 480 | 520 |
| `disturbance` | 620 | 480 |
| `rings` | 700 | 620 |
| `annotation` | 900 | 420 |

**Budgets, enforced by test.** Everything carrying words the reader needs has
finished by **1140ms**, inside the declared 1500ms readability budget. The whole
opening including the field settles by **1520ms**, inside the 2000ms budget.
There is no preloader, and the first element starts at 0ms.

**The strip's records are not on this timeline and must not be.** They appear
when the accepted REAL-INC-003 replay resolves, with a 55ms stagger measured
from their own arrival. A test asserts `HERO.stripStages` does not exist: a
finding may never be withheld to suit a sequence.

---

## 9. Homepage chapter motion system

Every chapter runs the same sequence, roughly half the hero's span, from
`CHAPTER` in the choreography module:

| Beat | Delay | Duration | What |
|---|---|---|---|
| `rule` | 0 | 460 | The chapter's own hairline draws |
| `number` | 40 | 380 | `01`, and the chapter title |
| `question` | 110 | 420 | The mono question line |
| `statement` | 160 | 560 | The h2, word group by word group, 34ms apart, capped at 240ms total |
| `lead` | 330 | 520 | The editorial statement |
| `body` | 420 | 520 | **The chapter's actual content — which had no reveal at all before** |
| `source` | 500 | 420 | The provenance line closes the chapter |

**Arming.** `useScrollReveal` writes `data-argus-reveal` directly to the DOM
through a ref, so arming a chapter costs zero React renders. The server renders
`"shown"`, so a reader with no JavaScript receives the whole composition
animated once rather than a section held blank behind an observer. On mount the
hook only intervenes for a chapter genuinely below the fold, resetting it to
`"pending"` and re-arming it on intersection. A chapter already on screen at
load is left alone: motion reconstructs from scroll position instead of
replaying a sequence the reader scrolled past.

**Field continuity.** The persistent field's layers no longer arrive as one
opacity ramp per chapter. Each layer resolves its own internal order against the
same single scalar, through `stepWindow`: observations arrive in four waves, the
chronology axis draws before its stems, the claim's supporting lines reach up
before the claim node resolves, and chapters 05 to 08 each sequence their own
argument (§10, §11, §12). There is still exactly one source of scroll truth.

**Hero to chapter 01.** The hero's copy of the field is drawn at `1 - p` and the
stage's at `p`, where `p` is `fieldHandoffProgress(scrollY, viewportHeight)`.
Their opacities therefore sum to exactly one at every scroll position — measured
in the browser at 15 scroll positions, and asserted both as a unit invariant and
as an end-to-end assertion.

---

## 10. Proof interaction (chapter 05)

The strongest interaction on the site, and the one the whole product exists to
make legible.

**In the ledger**, on each of the reader's three clicks:

1. A **trace** extends down the ledger's gutter into the row just reached, so
   four clicks compose into one chain rather than four unrelated reveals.
2. On the structural row, a **ring closes**: `pathLength` 0 to 1, emerald,
   440ms, drawn clockwise from the top against a neutral seat.
3. On the semantic row, the **same ring is drawn identically and stops**. It
   begins after a deliberate 180ms pause, travels the same arc at the same
   speed, and ends at 72% of its circumference. It is never allowed to close.
4. The trace into that row is **severed**: it draws to 38% of the row and stops
   against a measured horizontal terminator that arrives afterwards, leaving the
   row's own mark alone below an empty gutter.

**In the field**, chapter 05's layer is now four separately timed findings
instead of one fade: the citation path draws, its mark resolves, the V2 ring
closes, and — after a gap — the V3 ring is drawn to a constant 72% and the
strike lands last.

**What is deliberately absent.** No shake, no flash, no red explosion. An
unsupported verdict in ARGUS is the correct, calm result of asking the right
question. And the verdict's **words are never delayed**: an earlier revision
held the semantic row's text back by 160ms to match the ring, and the recorded
frames showed a visibly empty row at 315ms that reads for a moment as though the
check had returned nothing. That delay was removed and the `delay` parameter
deleted from the component so the mistake cannot recur. Motion may pace an
illustration; it may never pace a finding.

An end-to-end test scrolls the whole page and asserts the semantic ring's dash
offset is greater than zero at every one of 21 scroll positions: the ring can
never be drawn closed, whatever the reader does with the scrollbar.

---

## 11. Authority interaction (chapter 06)

The boundary **closes outward from its own label** in both directions at once,
over 560ms, so it reads as a limit closing across the whole width rather than as
one more line arriving from the left. In the field, layer 6's upper and lower
segments draw outward from the middle over the same window.

Only then do the two outcomes exist beyond it.

Two rules govern this chapter and both are about honesty:

- **Nothing crosses the boundary.** No mark travels through it, and no motion
  originates on the system's side and terminates on the human's. A crossing
  would be an animation asserting an authority ARGUS does not have.
- **Approval and escalation share one beat, one duration and one treatment.**
  There is deliberately a single `outcome` beat in the choreography rather than
  a pair, and a test asserts that no second one has been added. Both are correct
  results of a human deciding, and a difference in timing would editorialise a
  corpus that does not support one.

---

## 12. Recovery interaction (chapter 07)

The chapter's argument is a distance, so the motion is a distance.

| Beat | Delay | What |
|---|---|---|
| `identifier` | 0 | Which incident |
| `action` | 100 | What was decided |
| *(gap)* | | **360ms of nothing** |
| `verificationRule` | 380 | The verification column's own rule draws |
| `verification` | 460 | Whether the system actually got better |
| `distance` | 700 | "N events after the decision" |
| `caption` | 820 | Who recorded it, and why that matters |

`RECOVERY_SEPARATION_MS` is 360ms and a test asserts it stays at or above 250,
so a later tidy-up cannot quietly collapse chapter 07 into a single simultaneous
reveal. In the field, the recovery brackets are set up first and the
post-restoration reading is the last thing in the whole chapter to arrive.

**There is no connector, no travelling mark, and no motion of any kind running
from the action column to the verification column.** An animation joining them
would assert that the action produced the recovery, which is precisely the
inference the accepted corpus refuses to support — REAL-INC-003 recovered
although the agent was never approved to act.

---

## 13. Global micro-interaction grammar

Six named categories in `lib/motion/tokens.ts`, each bound to a duration that
already existed in the Phase 1 token table rather than to a fresh literal:

| Category | Answers | Duration | Band |
|---|---|---|---|
| `control` | "Your input landed." | 140ms | 80 to 160 |
| `selection` | "This is now the selected thing." | 220ms | 120 to 220 |
| `inspect` | "The panel beside your selection was replaced." | 300ms | 160 to 300 |
| `stateChange` | "A real recorded state resolved into another." | 360ms | 220 to 400 |
| `relationship` | "This relationship is being shown to you." | 440ms | 250 to 500 |
| `editorial` | "A composed statement is arriving." | 560ms | 400 to 800 |

`inspect`'s upper bound is 300ms rather than the brief's 280ms, documented in
place: `inspector` is a shipped Phase 1 contract used across the Theater, the
Evidence Graph and every route switcher, and retuning it by 20ms to fit a
rounder band would be churn, while adding a second "inspect" duration beside it
would be worse.

`tests/motion-grammar.test.ts` asserts the set is exactly six, each stays inside
its band, the order is monotonic, every duration and easing comes from the
shared tables, each category carries only keys an animation library understands,
and — by parsing `app/globals.css` — that **the stylesheet's `--motion-*` and
`--ease-*` values equal the TypeScript ones**. "One motion system" is now a
fact, not a claim.

Applied to: navigation underline (tokened), CTA arrows (hero and final CTA),
shared tab indicator, chapter-rail marker, Evidence Graph claim and evidence
selection markers, Evidence Graph inspector handoff, Theater record-mark
selection, Theater scrub cursor, proof ledger trace and rings, hero stage marks
and record handoff.

---

## 14. Investigation Theater changes

Not redesigned. Three additions to the existing instrument:

1. **The scrub cursor travels.** `ObservationFrontier` moved from `left: x` to
   `left: 0` plus `translateX(x)` with an inspect-timed transition. This is the
   one thing in the Theater that moves rather than being replaced, and it is the
   hardest state change to follow without it. It is a compositor transform, so
   moving the cursor never triggers layout inside a horizontally scrolling
   field.
2. **Selection is tactile.** A selected record mark's glyph scales to 1.25 over
   220ms. Same shape, same colour: nothing about the record's class or status is
   restated by the movement.
3. **The chronology strip's current record transitions** its border and
   background rather than snapping.

The temporal rules are untouched. Projection changes first and animation
follows; future records remain **absent** from the projection rather than faded,
so no animation can outlive the truth it points at. No optimistic approval
motion. Nothing auto-pans away from a manual selection.

---

## 15. Evidence Graph changes

Deterministic structure unchanged; no force layout, no repositioning.

1. **A selection marker** grows from the left edge of a selected claim or
   evidence chip. This is an information improvement, not only a tactile one:
   the existing focus ring is shared by "selected" and "connected to the
   selected evidence", and the marker distinguishes them.
2. **The grounding ledger hands off.** Zone C is keyed on the current
   claim/evidence pair and fades through the shared `FadeInNewData` primitive,
   so switching claims reads as one panel being replaced rather than as content
   silently mutating.
3. Selection ring transitions are tokened at `selection` (220ms).

The connector semantics are unchanged and remain the point: a drawn connector
means *"this persisted claim cites this evidence"*, never *"this evidence
supports this claim"*.

---

## 16. Other route changes

Deliberately light. Operational surfaces stay faster and calmer than the
homepage.

- **Shared `RouteViewSwitcher`** (Incidents, Lab): one indicator that travels
  between tabs instead of eight borders that blink. Purely visual — the
  indicator contributes no text, so each tab's `textContent` is still exactly
  its label, and `aria-selected` plus the roving tabindex remain the entire
  contract. Under reduced motion the static border is restored.
- **Navigation**: the underline transition is tokened to `control`.
- **Engineering, Architecture, Investigate**: unchanged. The Engineering
  disclosure already reveals its body through the shared `FadeInNewData`
  primitive and the chevron already rotates; adding a second reveal would have
  been one cue restating another.
- **Lab tables**: a hover treatment was added and then removed in pass B (§25).

---

## 17. Desktop behaviour (1440)

Full choreography at `--argus-scale: 1`. Hero entrance as §8. Persistent field
with intra-layer sequencing, complementary handoff, 2.5px ambient drift, and a
4px/1.5px two-plane pointer depth response on fine pointers only. Chapter rail
marker travels. All eight chapters and the final CTA verified at their settled
state.

---

## 18. Tablet behaviour (820)

`--argus-scale: 0.82` — an intermediate choreography, not a smaller desktop.
Every beat is 18% shorter and the whole span closes up accordingly.

The sticky field is not rendered below `lg`, so each chapter carries its own
compact in-flow field showing that chapter's complete state — verified in the
capture at chapter 05, where the compact field correctly shows the closed V2
ring, the open V3 ring, the drawn citation path and the strike. Ambient drift
and pointer depth do not run (fine-pointer only). No horizontal overflow.

---

## 19. Mobile behaviour (390x844)

`--argus-scale: 0.62`. The readability budget scales with it: everything
carrying words has arrived by roughly 710ms, asserted by test.

- No pointer interaction, no parallax, no ambient drift (all fine-pointer gated).
- Fewer simultaneous movements: the sticky field and the chapter rail are not
  rendered at all at this width.
- No horizontal choreography anywhere; every transform is vertical or opacity.
- No animation-induced overflow: asserted at 390 by the motion spec, the
  responsive project, and the capture harness.
- Text stays stable — the masked-line reveal moves a wrapper, never reflows.

---

## 20. Reduced-motion behaviour

**Improved relative to the baseline, not merely preserved.**

The entire Phase 8 entrance system sits behind
`@media (prefers-reduced-motion: no-preference)`. A reduced-motion reader is
therefore never served a rule that could hide content — the settled composition
is the default and motion is layered on top. The previous `motion`-based chapter
reveal server-rendered `opacity: 0` and depended on hydration to become visible;
that is now gone.

Verified in the browser at 1440 with `reducedMotion: reduce`:

- Every `.argus-rise` / `.argus-fade` / `.argus-lift` / `.argus-mark` /
  `.argus-rule-x` element reports `animation-name: none` and `opacity: 1`.
- `.argus-field-drift` reports `animation-name: none`.
- The hero lands directly on its final real stage ("Decision reached", the real
  evt-26 record).
- The grounding case study reaches its real semantic verdict ("Unsupported")
  through the same three clicks, with no motion at all.
- The field renders its **complete** composition — every layer at once, as a
  measured map rather than a sequence — including the semantic ring drawn open.
- The hero/stage field crossfade is not applied; both render at rest.
- Selection markers, tab indicators, rings, traces and inspector handoffs all
  render their final state with `duration: 0`.

All information, hierarchy, selection, semantic state, navigation, approval
behaviour and evidence relationships are preserved. Three new reduced-motion
specs were added to `e2e/reduced-motion.spec.ts`.

---

## 21. Accessibility verification

Verified in a real browser against the production build, not from source.

- **Heading contracts intact.** The hero h1 and every chapter h2 are now split
  into masked word groups. The separating space is a **direct sibling** of the
  masks, never nested inside a per-word wrapper, because accessible-name
  computation trims the text it accumulates at every level of recursion — an
  earlier revision nested it and silently turned "A valid citation is not proof"
  into one run-on word. Every `getByRole("heading", { name })` contract still
  passes, and the text is never split per character, so selection, search,
  translation and copy/paste are unaffected.
- **Keyboard sweep**: 26 focusable elements reached by Tab on the homepage.
  Every one had opacity ≥ 0.99, a real box, and stayed inside the viewport. No
  animation detaches focus from its element.
- **Command palette**: opens on Ctrl+K, closes on Escape, focus restored.
- Arrow/Home/End on the tab systems, `aria-pressed`, `aria-current="step"`,
  `aria-selected` and `aria-expanded` all unchanged.
- Every mark added by this phase is `aria-hidden` and restates something its
  surroundings already carry in words: the verdict rings, the ledger trace, the
  selection markers, the tab indicator, the rail marker, the drawn rules and the
  entire field.
- Exactly one h1 per route, asserted at three viewports by the capture harness.

---

## 22. Performance measurements

Measured against the production build, baseline vs Phase 8, same machine and
same script.

| Measure | Baseline | Phase 8 |
|---|---|---|
| Long tasks during a fast flick (12x900px) | none | **none** |
| DOM mutations under `<main>` for a full-page scroll | 418 | **324** |
| Animations still running when idle | none | **1** (the ambient field drift, a CSS animation) |
| Idle rAF callbacks, homepage, 6s | 47 | 60 |
| Idle rAF callbacks, homepage, reduced motion | 0 | **0** |
| Idle rAF callbacks, `/lab` and `/architecture` | 0 | **0** |

- `requestAnimationFrame` occurrences in `app/`, `components/`, `lib/`,
  `stores/`: **0**, unchanged. The idle ticks are the `motion` library's own
  scroll scheduling for the MotionValues bound to the persistent field, which is
  the Phase 4 architecture; Phase 8 adds roughly two ticks per second to it, on
  one route, and none anywhere else.
- The one idle animation is CSS on the compositor, confined to the hero field
  container, 2.5px over 32s, fine-pointer only. A background tab performs no
  compositing, so it costs nothing when the document is hidden.
- Every animated property is `transform`, `opacity` or `stroke-dashoffset`.
  Bounded SVG stroke animation only; no scroll-linked width/height/top/left, no
  animated filters, no large blurs.
- Blanket `will-change` was written and then removed: holding it permanently on
  every revealing element is memory cost for no benefit, since a running
  transform/opacity animation is composited anyway.

---

## 23. React and render behaviour

The Phase 4 property is preserved: **scrolling the homepage does not re-render
React**, except for the eight discrete chapter-boundary updates the rail needs.

- The entrance is CSS. Components emit two custom properties and nothing else.
- `useScrollReveal` writes a DOM attribute through a ref. No component state, no
  render.
- The field's layer variables, the two handoff opacities and the pointer depth
  values are all MotionValues written straight to style. None re-render React.
- The pointer depth listener is a single passive `pointermove` on `window`,
  attached only when the pointer is fine and motion is allowed, feeding two
  springs that stop on their own.
- No new client boundary, no new dynamic import, no new data fetch.

The measured drop in scroll-time DOM mutations (418 to 324) reflects this.

---

## 24. Visual refinement pass A — findings and fixes

Conducted against recorded frame sequences and production captures, not stills.

| # | Finding | Fix |
|---|---|---|
| A1 | The semantic row's content was held back 160ms to match its ring. The recorded frame at 315ms showed a **completely empty verdict row**, which reads for a moment as though the check returned nothing. | Delay removed, and the `delay` parameter deleted from `StepReveal` so it cannot be reintroduced. The pause now lives only in the ring. |
| A2 | Roughly 190ms of empty dark page before the first word. The frame rule is a good first beat but is a 40px hairline and does not read as content. | Whole sequence head pulled in: eyebrow 90 to 60, headline 190 to 150, every later beat moved with it. |
| A3 | Two copies of the field on screen at once during the hero to chapter 01 handoff, at different heights, with a gap between them — a hard scene reset. | Complementary crossfade on a shared scalar. First implemented against each container's own scroll progress, which produced a **visible flash of the departing field returning to full opacity** once its element left the viewport; rebuilt against raw page scroll so the two opacities always sum to exactly 1. Measured at 15 scroll positions and now asserted by test. |
| A4 | The accepted replay's records regularly arrived **before** the rule and label that frame them, so the strip composed itself bottom-upward. | The strip's frame moved onto the structure track (110/170ms) so data can never overtake it, and the fictional `stripStages`/`stripInspector` beats — which no component actually used — were deleted from the timeline. |
| A5 | `argus-mark` on an SVG element scales about the view-box origin, so the disturbance mark would have flown in from the top-left corner instead of materialising in place. | `transform-box: fill-box` for marks inside SVG. |
| A6 | The field's "signal incomplete" annotation had both a finished entrance animation and a narrative layer variable competing for `opacity`; the completed animation would pin it visible forever. | Split into a group that owns the entrance and a text node that owns the narrative variable. |

---

## 25. Visual refinement pass B — what was removed

Pass B looked only for motion to delete.

| Removed | Why |
|---|---|
| The hero inspector's **rule redraw** on every stage advance | Two cues for one event. The record hands off; the rule beside it now simply stays. Six redundant redraws per replay. |
| The **dense table row hover** | A hover tint on rows that cannot be clicked offers an affordance that is not there. The incidents corpus already puts its feedback on the actual links inside a row, which is where it belongs. |
| The **chronology strip's selection marker** | The current record already changes border and background, and both now transition. A third mark restated it. |
| The `.argus-disclose` utility | Written, then found redundant: the Engineering disclosure already reveals its body through `FadeInNewData`. Deleted rather than left as dead CSS. |
| Blanket `will-change` | Memory cost for no benefit (§22). |
| `scaleBeat()` | Production code with no production caller — the stylesheet does the scaling. The test now computes it inline. |
| Three unused `.argus-select-marker` selectors | `[data-selected]` and `[aria-current="true"]` had no consumer. |
| `HERO.stripStages`, `HERO.stripInspector` | Beats no component read. Their presence implied the strip's findings were on a presentation clock, which they must never be. |

Deliberately **kept** after examination: the ambient drift (explicitly requested,
tiny, fine-pointer only), the pointer depth (two planes, encodes nothing), the
four-wave observation arrival (reads as gathering, not flicker), and the Evidence
Graph selection marker (it disambiguates "selected" from "related", which the
shared focus ring conflates).

---

## 26. Tests

| Gate | Result |
|---|---|
| `tsc --noEmit` | **exit 0** |
| `eslint` | **exit 0** |
| Vitest | **511 passed / 511, 61 files** (was 478/59) |
| Temporal integrity | included above, green |
| Homepage tests | green (a11y, narrative, hero, mode, grounding badges, metrics) |
| Theater tests | green |
| Evidence Graph tests | green |
| Repeated-hyphen scans (3) | green |
| Playwright release gate | **106 passed / 106**, all projects (was 95) |
| Responsive 1440 / 820 / 390 / 3840 | green |
| Reduced motion | green, 3 new specs |
| `git diff --check` | **exit 0** |
| Production build | **exit 0** |

**New tests added (33 assertions across 3 files):**

- `tests/homepage-choreography.test.ts` (24) — readability and settle budgets;
  no preloader; content-track reading order; structure in place before content
  finishes; rules draw before what they frame; the field measured before it is
  filled; a chapter materially faster than the hero; **chapter 07's action to
  verification gap held at or above 250ms**; **the authority chapter has exactly
  one outcome beat**; **the strip's records are off the timeline entirely**; the
  handoff sums to one and is monotonic; unitless emission; narrow-viewport
  scaling.
- `tests/motion-grammar.test.ts` (9) — exactly six categories; each inside its
  band; monotonic ordering; durations and easings drawn from the shared tables;
  spreadable into a transition; **the stylesheet's motion values parsed and
  compared against the TypeScript ones**.
- `e2e/homepage-motion.spec.ts` (8) — the opening settles with nothing left
  hidden; a chapter reached by anchor is fully readable; loading directly at a
  chapter shows it settled; **the field reconstructs from scroll position, not
  from the path taken to reach it**; **the field hands over without doubling or
  disappearing**; **the semantic ring is never drawn closed at any of 21 scroll
  positions**; **no orphaned animation after route navigation**; no horizontal
  overflow at three viewports.
- `e2e/reduced-motion.spec.ts` (+3) — the composition renders settled with no
  entrance machinery attached; the ambient drift is not attached; the grounding
  case study reaches its real verdict with no motion.

**No existing test was weakened.** Two assertions were *rewritten* as the design
changed and both became stricter or more honest: the hero ordering test now
checks two tracks plus a structure-before-data property, and the hero-span
comparison now measures the hero's whole opening including the field.

---

## 27. Production build

`npx next build`: **exit 0**. Compiled in ~20s, TypeScript in ~20s, 10/10 static
pages generated. Route output unchanged from Phase 7: `/`, `/architecture`,
`/engineering`, `/foundation`, `/incidents`, `/investigate`, `/lab` static; the
five API routes and the two `[incidentId]` routes dynamic. No new client
boundary, no new dependency.

---

## 28. Console, page errors, hydration

Swept against `next start` on ten routes at 1440, capturing `console.error`,
`console.warning` and `pageerror`, each with a scroll to mid-page:

`/`, `/incidents`, `/incidents/REAL-INC-003`,
`/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism`, `/lab`,
`/lab?tab=grounding`, `/architecture`, `/engineering`, `/investigate`,
`/foundation`.

**Result: clean.** One entry, expected and pre-existing: `/foundation` returns a
real 404 in production by design (`notFound()` when `NODE_ENV === "production"`),
which the browser reports as a failed resource. No React error, no hydration
mismatch, no uncaught exception.

Hydration deserves a specific note, because it was the main risk of this phase:
the entrance is CSS driven by static inline custom properties, so the server and
the client emit identical markup and there is nothing for React to reconcile.
`useScrollReveal` writes its attribute in an effect, never during render.

---

## 29. Screenshots, video and frame sequences

Written by `e2e/phase8-capture.spec.ts` into
`docs/frontend-revamp/phase8-screenshots/`, run explicitly through
`playwright.capture.config.ts` and excluded from the release gate.

- **82 frame sequence PNGs** in `frames/`, named by their millisecond offset:
  `hero-entrance` (14), `hero-handoff` (14), `reverse-scroll` (14),
  `proof-step1` (12), `proof-step2` (14), `proof-step3` (14). Captured through
  the Chrome DevTools screencast, which delivers a frame every time the page
  actually paints, so a passage that paints less produces fewer frames.
- **3 webm recordings** in `video/`: hero entrance, hero handoff plus reverse
  scroll, and the proof interaction.
- **29 stills**: hero initial / settled / leaving, all eight chapters, the final
  CTA, the four proof steps, reduced-motion hero and proof, tablet and mobile
  hero plus proof/authority/recovery, and the three operational surfaces the
  phase touched.

Baseline captures for comparison were taken at `68ca48e` before any change and
retained outside the repository.

Every capture asserts exactly one h1 and no horizontal document overflow before
saving. The generated artifacts are **untracked**, consistent with commit
`68ca48e` having removed earlier phases' screenshot archives; the harness
regenerates them on demand.

---

## 30. Files changed

**19 modified:**

```
frontend/app/globals.css
frontend/components/homepage/authority-boundary-section.tsx
frontend/components/homepage/chapter-rail.tsx
frontend/components/homepage/chapter.tsx
frontend/components/homepage/final-cta-section.tsx
frontend/components/homepage/grounding-case-study-section.tsx
frontend/components/homepage/hero-section.tsx
frontend/components/homepage/investigation-field.tsx
frontend/components/homepage/narrative-stage.tsx
frontend/components/homepage/recovery-section.tsx
frontend/components/navigation/nav-link.tsx
frontend/components/primitives/data-table.tsx
frontend/components/primitives/route-view-switcher.tsx
frontend/components/theater/causal/chronology-strip.tsx
frontend/components/theater/causal/field-record-mark.tsx
frontend/components/theater/causal/observation-frontier.tsx
frontend/components/theater/evidence-graph/evidence-graph-view.tsx
frontend/e2e/reduced-motion.spec.ts
frontend/lib/motion/tokens.ts
```

**8 added:**

```
frontend/lib/motion/homepage-choreography.ts     the timeline, as data
frontend/lib/hooks/use-scroll-reveal.ts          arms a CSS sequence on scroll
frontend/components/motion/reveal.tsx            the five entrance primitives
frontend/components/homepage/grounding-verdict-ring.tsx
frontend/tests/homepage-choreography.test.ts
frontend/tests/motion-grammar.test.ts
frontend/e2e/homepage-motion.spec.ts
frontend/e2e/phase8-capture.spec.ts
```

+1698 / -529. Nothing deleted. Nothing committed.

---

## 31. Protected contracts

Every item on the protected list is **unchanged**, and no change in this phase
touches any of them:

backend API · SSE/event contracts · `IncidentPresentationProjection` · event
reducers · showcase reducers · live/replay history rules · temporal prefix
semantics · claim/evidence source authority · V2 structural grounding meaning ·
V3 semantic grounding meaning · policy/remediation semantics · approval
behaviour · recovery behaviour · React Query ownership · Zustand ownership ·
accepted-corpus truth · URL ownership · Lab artifact authority · historical
frozen artifacts.

No file under `backend/`, `showcase/`, `lib/investigation/`, `lib/api/` or
`stores/` was modified. Motion is a presentation enhancement here in the strict
sense: **it created no second truth model**, and the three assertions that
enforce that are new tests — the semantic ring can never close, chapter 07's
separation cannot collapse, and the authority chapter cannot grow a second
outcome beat.

WebGL was not reopened. No `three`, `@react-three/*`, `canvas`, or `WebGL*`
appears anywhere in the tree.

---

## 32. Remaining limitations

1. **The hero field is quiet by design and Phase 8 did not change that.** Its
   structure renders at a deliberately low contrast chosen in Phase 4 and
   approved in Phase 7. The entrance and the ambient drift give it presence in
   *time*, but at rest the right-hand column is still a very restrained diagram.
   Raising its static contrast is a visual-design decision, and this phase was
   explicitly not a visual redesign.
2. **The hero field's own sticky range is short.** Its container is only about
   one viewport tall, so it effectively scrolls rather than sticking. The
   crossfade makes the handoff clean, but the two fields are still two elements;
   a single sticky context spanning hero and narrative would be a layout change
   beyond this phase.
3. **Idle rAF on the homepage is ~10/s** from the `motion` library's scroll
   scheduling (7.8/s at baseline). Not a defect and not our code, but it is not
   literally zero, and it is worth knowing before anyone adds more bound
   MotionValues to that page.
4. **Below-the-fold chapters run their entrance once, invisibly, at load**
   before `useScrollReveal` resets them to `pending`. Bounded, one-shot and
   compositor-only, and it is the price of the no-JavaScript-required guarantee.
5. **`stripStages` timing is data-dependent.** If the accepted replay ever
   became slow to resolve, the strip's records would arrive well after the rest
   of the hero. That is the honest behaviour, but it means the strip's own
   sequence is not covered by the readability budget test.
6. **The capture harness is Chromium-only**, like the rest of the suite. The
   masked-line reveal, `transform-box: fill-box` and `text-wrap: balance` were
   not verified in Safari or Firefox.
7. **Capture artifacts are untracked** (20MB). Anyone wanting the before/after
   evidence must re-run the harness.

---

## 33. Final recommendation

Phase 8 is complete and the release gate is green. Recommended next actions, in
order:

1. **Review the frame sequences before the stills.** `hero-entrance.t*.png` and
   `proof-step3.t*.png` are the evidence for this phase; a screenshot cannot
   show it, which was the point of the brief.
2. **Commit.** The tree is clean, `git diff --check` passes, and every gate is
   green. Nothing has been committed by this phase, consistent with Phases 2
   through 7.
3. **Decide on limitation 1** as a separate, explicitly visual change if the
   hero field's rest state still reads as too quiet — it is the one thing the
   motion work could not fix from inside its own remit.
4. **Do not add more motion to the operational routes.** Pass B removed three
   additions that did not earn their place; the calm of the Theater, the
   Evidence Graph and the Lab is a feature.
