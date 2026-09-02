# ARGUS Causal Cartography Creative System

**Phase:** 2 — design specification only  
**Status:** implementation-ready direction for Phase 3; no production behavior, contracts, artifacts, or dependencies are changed by this document.

## 1. Executive design thesis

ARGUS is an instrument for inspecting an investigation record, not an agent persona and not a system-topology simulator. Causal Cartography makes the record legible as a calm, time-indexed field: observations, acquired context, claims, checks, human decisions, and verified outcomes retain their distinct evidentiary roles.

The visual promise is precise: **what was observed; what ARGUS inferred; what supports or fails to support that inference; what is unavailable; where authority ends; and what was verified afterward.** Spatiality is used only to orient time and record class. It never asserts service topology, causal force, confidence, trust, or semantic similarity.

## 2. Product truth constraints

The following are visual laws, not suggestions.

1. Every Theater surface derives from `IncidentPresentationProjection`; the field is a renderer downstream of that projection, never a second investigation model.
2. A non-tip cursor is an **as-of** boundary. It renders only source history available at that cursor. Complete-only evaluation, forensics, recovery, approval, and terminal data remain explicit unavailable states until authoritative.
3. React Query owns remote state. Zustand remains local presentation controls; a later renderer may own only ephemeral camera, hover, selection transition, quality, and lifecycle state.
4. A citation means “references.” Structural grounding means identifier/shape validity. Semantic support is a claim-level assessment. None is causal proof by itself.
5. Color, proximity, animation, selection, and a shared lane never create relationships. Relationships appear only when represented by an authoritative projection.
6. Human approval is a server-confirmed system boundary. Nothing visually proceeds through it before resolved truth arrives.
7. Story and Engineering modes differ in density and exposition, not in facts, unfavorable findings, unavailable reasons, or approval visibility.

**Current-source contradictions resolved:** archaeology originally recorded historical leakage from complete replay/live header data. The current wrappers now prefix showcase evidence and terminal artifacts, pass `projection.lifecycleStatus` into the shared Theater, and keep live transport state separately labelled. This specification follows the repaired current source; older `design-doc.md` intentions that imply WebSocket transport, inferred history, or one undifferentiated graph do not govern the redesign.

## 3. Causal Cartography model

The Causal Field is a bounded, two-dimensional **investigation record field**. It combines a chronological rail system with finite semantic lanes and a marginal annotation plane. It is not a production map, service diagram, embedding view, confidence landscape, or free-force graph.

It answers four questions at a glance:

- What happened, in recorded order?
- What kind of record is each item?
- What was known at the selected cursor?
- Which claims, citations, checks, decisions, and verification records are actually available?

The field is an SVG/DOM composite. SVG owns rules, rails, relation marks, and selection registration; semantic DOM owns controls, labels, inspector content, and every text equivalent. This preserves keyboard, zoom, high-contrast, and no-canvas operation.

## 4. Field coordinate system

**Primary orientation: left to right, sequence order.** The left edge is the earliest authoritative record in the selected source prefix; the right edge is the selected observation frontier. This matches timeline/playback mental models and normal reading direction. The field uses `TimelineEntryPresentation.sequence` for labels and ordering, not array position alone.

- **Placement:** each renderable record has a primary sequence anchor. Exact sequence labels are exposed in Engineering mode and the inspector. Repeated records stack within their lane using a deterministic micro-offset; they do not overwrite one another.
- **Spacing:** the primary rail is **ordinal, not proportional elapsed time**. Every available ordered event receives one slot. Large numeric sequence gaps appear as a slim indexed discontinuity (for example `… 014 → 019 …`), never as a broad empty duration that implies events occurred in the gap. If authoritative timestamps exist, they appear in annotation, not geometry.
- **Compression:** at low width, adjacent same-lane entries become a counted run cell (`3 observations`) with a visible expansion affordance. The selected record is never compressed. A run cell reports count and first/last sequence; it does not claim equivalence.
- **Cursor:** the selected cursor is a vertical **observation frontier** at the selected ordinal slot. The selected entry gets a small interior registration mark; it is not a moving playhead that redefines data.
- **Live tip:** at tip, the frontier aligns to the current final available record and is labelled `LATEST AVAILABLE`. Live connection status is a separate, neutral label in the Incident Spine.
- **Depth:** no semantic depth exists. A maximum 4px visual layer separation is permitted only for selected mark, annotation plane, and focus outline. It never encodes confidence, severity, importance, likelihood, trust, or causal distance.

## 5. Record/lane schema

Lane order is practical reading order, not rank, reliability, or causality. A lane renders only when the selected projection has a supported record class; absent categories do not get decorative empty bands.

| Order | Field lane | Current projection mapping | Rule |
|---|---|---|---|
| 01 | Observations | `evidence.kind = tool_observation`; timeline tool/node observation events | Facts returned by a tool or recorded signal. |
| 02 | Retrieved context | `evidence.kind = retrieved_context` | Retrieved documents/context; never presented as observation. |
| 03 | Claims | `hypothesis`; claim nodes only where Evidence Graph provides them | A claim/hypothesis, conditional unless persisted. |
| 04 | Checks | V2 structural status, V3 semantic status, evaluation/forensic entries where available | Assessment of a claim; not an evidence source. |
| 05 | Human boundary | `approval` only where required or resolved | Human authority, isolated from pass/fail. |
| 06 | Action & verification | `actionProposal`, `recovery`, `finalState`, only when available | Proposed/executed action and later verification; render conditionally. |

The current live projection cannot expose claim-level citations or per-assertion grounding. In live mode, Claims/Checks show the aggregate hypothesis/status only, with an explicit unavailable reason for a graph-level relation; they must not synthesize claim marks. The existing live 14-node execution graph remains a separate left-rail view when `projection.nodes` is available. Showcase replay keeps that graph unavailable rather than reconstructed.

## 6. Visual object taxonomy

The object family is based on calibrated instrument marks, not generic circular nodes. Every form has a text label in the DOM.

| Meaning | Form | Why it means that |
|---|---|---|
| Observation | 8×8 square datum with left tick | A measured reading, not an asserted conclusion. |
| Tool result | 14×8 notched datum plate | The notch identifies an executed instrument result. |
| Retrieved context | 12×8 open tab with indigo side rule | A referenced source/document, visibly distinct from observation. |
| Claim | 18×10 outlined capsule with a square right edge | A bounded proposition; its open interior avoids the solidity of fact. |
| Hypothesis summary | 1-lane claim plate with `HYP` index | A summary of claims, not an extra status class. |
| Evidence record | Indexed evidence tab `E-…` attached below datum | Provenance-addressable record, not a decorative card. |
| Citation | Fine, elbowed connector terminating at an open bracket | Explicitly reads as a reference/footnote, not a force arrow. |
| Structural grounding | `V2` left-side check bracket | A validation attachment to a claim, never a connector. |
| Semantic support | `V3` right-side assessment stamp | Claim-level verdict remains separate from citation geometry. |
| Unsupported assertion | Interrupted V3 bracket plus `UNSUPPORTED` text | Calm discontinuity remains legible in monochrome. |
| Contradiction | Offset double-rule crossing the claim's assessment bracket | Registration conflict, not an alarm/explosion. |
| Unavailable | Ghosted outline with a diagonal missing-data cut and reason in inspector | Absence is a state, not blank space. |
| Approval request | Full-height gold boundary gate with a two-bar `//` aperture | A unique authority boundary, unlike a status badge. |
| Human decision | Signed decision tab attached to the boundary | Separates a person’s resolution from validation. |
| Remediation proposal | Dashed action plate before/at boundary | Proposed does not mean executed. |
| Recovery evidence | Paired before/after observation datums | Shows post-action observation without calling it recovery. |
| Verified recovery | Closed double registration mark + `VERIFIED` label | Only verification completes the sequence. |
| Execution event | Neutral sequence tick on the Incident Spine/Execution Rail | Status/progression is not causal evidence. |
| Selected item | 2px focus registration ring + 3px lift/contrast | Local temporary attention, not support. |
| Historical context | Prefix field plus frontier and `AS OF SEQ` label | The selected historical availability boundary. |
| Live context | Frontier at tip plus separate `LIVE` transport label | Connection is viewer state; it is not an event. |

## 7. Proof Ledger annotation language

Proof Ledger is ARGUS’s marginalia system: scientific/forensic notation placed near the record it describes, with no colored-pill soup.

### Density A — field label

At overview scale, every visible mark carries only: two-letter lane code (`OB`, `CX`, `CL`, `CK`, `HU`, `RV`) and an ordinal index such as `#014`. A status shape or side rule supplies redundant state. Tool/document names and prose are withheld at this density.

### Density B — selected annotation

Selection opens a 12–16px inset annotation block tethered by a 1px stem: `SEQ 014 · TOOL_RESULT`, source/tool name, evidence/claim identifier if authoritative, and availability or assessment state. Citation reads `CITES E-014`; validation reads `V2: structurally valid` or `V3: unsupported`. A 2-line summary is permitted only if it exists in the projection.

### Density C — inspector

The inspector is semantic DOM and orders information: (1) record identity and class; (2) as-of availability; (3) sequence/time and source; (4) exact relation or assessment; (5) summary/excerpt; (6) raw bounded evidence/tool arguments in Engineering mode; (7) limitation or unavailable reason. IDs, timestamps, event types, contract versions, and source/event identifiers are Geist Mono with tabular numerals. No invented normalized identifier is shown.

Annotation stems are 1px, 70% neutral border, and never cross a relationship line. At collision, labels stack in the annotation plane or move to inspector; data marks never move to make room.

## 8. Relationship grammar

| Relationship | Visual grammar | Interaction |
|---|---|---|
| Chronology | Horizontal lane rails, sequence ticks, left-to-right direction labels; no edge between every record | Timeline selection changes the frontier/cursor. |
| Citation | 1px contextual-slate elbow connector, open bracket endpoint at evidence, `CITES` label when selected/focused | Only authoritative Evidence Graph claims/edges render it; focus highlights source and target, never repositions them. |
| Structural grounding | V2 bracket attached to claim’s left edge, state text | Opens assessment/contract provenance in inspector. |
| Semantic support | V3 stamp/bracket attached to claim’s right edge, labelled supported/unsupported/etc. | Opens reasons, provenance, and unavailable reason. |
| Unsupported/contradicted | Interrupted bracket/offset cross-rule plus text | Same DOM/keyboard treatment; no red-only cue. |
| Provenance | Fine source trace (source abbreviation → record ID) inside selected annotation | Inspector shows exact source fields. |
| Selection | Warm-neutral focus ring and 3px visual lift only | Toggle/select is local UI state; it must never look like a relation. |
| Human decision | Gold double rule crossing the whole field at its recorded sequence | Focus moves to boundary/approval region; not a graph edge. |

Relations must use a legend and visible label at 200% zoom. No arrows are used for citation. If a relation is unavailable, show the missing-data mark/reason rather than an approximate line.

## 9. Observation frontier

The frontier is an ARGUS **indexed meridian**: a 2px warm-gray vertical registration line with 6px top and bottom caps, `AS OF SEQ n` label, and a subtly hatched not-yet-observed region to the right. The hatching is 4% opacity, not a blur, clipping plane, or fading universe. It means only “not in this selected source prefix.”

- At normal tip: label `LATEST AVAILABLE · SEQ n`.
- At historical cursor: `AS OF SEQ n`; every future field item is withheld, not merely dimmed. The hatching occupies only unused field space.
- During thumb drag or keyboard stepping: frontier snaps to each authoritative ordinal; the label updates immediately. No delayed semantic data.
- During replay: records appear only once their source slot enters the prefix; a 180ms opacity settle may follow in normal motion.
- While scrubbed and SSE receives a later event: frontier remains attached to the historical cursor. Incident Spine separately says `LIVE: 1 newer record` (or current connection state); do not shift, auto-play, or expose it.

## 10. Deterministic placement

The field uses deterministic base placement. The deterministic key is: `source + incidentId + stable record/event/evidence ID + sequence + record class + composition mode + viewport family`. It excludes current time, random values, confidence, semantic status, and inferred topology.

The x anchor is ordinal sequence. The y anchor is the lane. A hash of the stable key selects one of five bounded within-lane offsets (`-10, -5, 0, +5, +10px`) and one of three annotation-side preferences; collision resolution uses stable sort by sequence then ID. A collision may create a run cell or annotation stack, but never changes a record’s sequence/lane anchor. Reloads, deep links, screenshots, Story/Engineering modes, and selection therefore preserve the base composition.

## 11. Selection/local-response contract

Only an explicitly selected record may respond spatially. On selection: 3px visual lift, `scale(1.015)`, 2px warm-neutral focus registration, 8% surface contrast increase, and annotation expansion. Duration is 220ms `cubic-bezier(.22,1,.36,1)`; deselection is 180ms. Related citation lines may increase opacity from 45% to 90%, but endpoints and unrelated records remain fixed.

Fine-pointer hover changes cursor and a 1px neutral hover outline only; it never deforms or lifts geometry. Keyboard selection uses the same response. Touch uses tap; 44px minimum hit targets are supplied by transparent DOM hit areas around small visual marks. Reduced motion snaps all selected states.

## 12. Color system

The existing semantic vocabulary remains canonical; Phase 3 evolves it through tokens rather than new arbitrary mappings. Values below are the recommended dark-theme target, chosen as restrained instrument/mineral tones. Semantic color is always redundant to text and form.

| Token family | Proposed value | Use |
|---|---:|---|
| `bg-base` | `#07090B` | Page and field void |
| `bg-elevated` | `#0C1013` | Bounded field well |
| `bg-subtle` | `#0A0D10` | Recessed rails |
| `surface-default` | `#12171B` | Panels/plates |
| `surface-hover` | `#171D22` | Hover only |
| `surface-selected` | `#1D252B` | Selection surface |
| `text-primary` | `#E8E6DF` | Warm bone primary text |
| `text-secondary` | `#AEB1AE` | Evidence/body text |
| `text-muted` | `#737A7D` | Annotation support text |
| `border-subtle` | `rgba(232,230,223,.09)` | Rules |
| `border-strong` | `rgba(232,230,223,.18)` | Boundaries |
| `focus-ring` | `rgba(232,230,223,.72)` | Non-semantic focus |
| observation | `#74B7C8` | Desaturated steel/cyan |
| context | `#8994BB` | Quiet indigo/slate |
| supported | `#74AA88` | Mineral green |
| insufficient | `#C59A57` | Ochre/amber |
| failed | `#B96B61` | Oxide red |
| human | `#B89A57` | Restrained decision gold |
| unavailable | `#747A7C` | Graphite |

Semantic fills are 8–12% alpha, borders 45–65% alpha, and text uses the full semantic token only for short labels. No bloom, glows, electric cyan, neon green/purple, rainbow keys, or all-red alarm surfaces. In forced-colors/high-contrast, use system colors and retain shapes, labels, dashes, brackets, and text.

## 13. Surface/material system

ARGUS surfaces are matte dark instruments: near-black ground, narrow tonal plates, engraved rules, and measured spacing. They are not glass cards floating over a background.

- Field and panel hierarchy: base → recessed well → surface plate → selected plate. Use 1px rules rather than layered shadows to separate most areas.
- Radius: 4px for data marks and tabs; 6px for controls; 8px maximum for bounded panels. No 16–24px “soft SaaS” containers.
- Borders: 1px subtle internal rules; 1px strong external/boundary rules; 2px only for active frontier/focus/approval gate.
- Shadows: none for field records; `0 1px 2px rgba(0,0,0,.38)` for small elevation; `0 12px 28px rgba(0,0,0,.38)` only for dialogs/sheets.
- Texture: optional static 1–2% monochrome grain on the field background, CSS/SVG procedural and disabled under forced colors/reduced transparency. Never image texture, paper simulation, animated noise, or film grain.
- Translucency: top navigation may retain an 88% opaque background for scroll continuity; operational panels remain opaque enough for text contrast. No glassmorphism.

## 14. Typography

Keep Geist and Geist Mono. Geist carries narrative and operational language; Geist Mono identifies evidence and provenance without turning prose into terminal output.

| Role | Desktop | Tablet | Mobile | Treatment |
|---|---:|---:|---:|---|
| Narrative display | `clamp(3.5rem, 7vw, 6rem)` | 56px max | 40px max | 1.02 line-height, 600, -0.045em, max 14ch |
| Section statement | `clamp(2.5rem, 4vw, 3.5rem)` | 44px | 32px | 1.08, 600, -0.035em, max 18ch |
| Page/operational title | 28px | 26px | 24px | 1.18, 600, -0.025em |
| Field/title label | 16px | 16px | 15px | 1.35, 550 |
| Body/evidence | 15px | 15px | 15px | 1.55, 400, max 68ch |
| Metadata | 12px | 12px | 12px | Mono, 1.4, +0.035em |
| Micro annotation | 11px | 11px | 11px | Mono, 1.3, +0.06em |

Metadata uses sentence case by default. Stable codes (`SEQ`, `AS OF`, `V2`, `V3`, IDs, event type) may be uppercase. Use `font-variant-numeric: tabular-nums slashed-zero` for sequence, time, IDs, and counts. Never animate text in a way that delays authoritative reading.

## 15. Layout grammar

The global grid is a 12-column desktop / 8-column tablet / 4-column mobile system. Use a shared outer max width of 1440px at normal desktop and 1600px at 4K, with deliberate whitespace rather than wider text or more records.

- 1440: 32px page margins; 24px grid gutters; editorial text max 680px; operational field may use full 1376px rail.
- 820: 24px margins; 16px gutters; modules recompose, not squeeze.
- 390: 16px margins; 12px gutters; in-flow ownership, no horizontal desktop theater.
- 3840: max 1600px instrument rail and 720px prose measure, centered; margins absorb extra width.

Shared cues: an eyebrow/record index, one strong title line, 1px section rules, 24px/32px vertical rhythm, one persistent inspector behavior, and sparse Proof Ledger labels. Cards are reserved for content requiring isolated interaction; alignments and rules carry most grouping.

## 16. Motion system

All motion is state confirmation, not atmosphere. Default easing is `cubic-bezier(.22,1,.36,1)`; exit uses `cubic-bezier(.4,0,1,1)`.

| Token | Duration | Use |
|---|---:|---|
| `motion-micro` | 140ms | Button/hover, status rule change |
| `motion-select-out` | 180ms | Deselect, local reset |
| `motion-select-in` | 220ms | Selected mark and annotation |
| `motion-control` | 240ms | Tabs/view switcher |
| `motion-inspector` | 300ms | Inspector handoff (opacity + 8px translate max) |
| `motion-field` | 380ms | Field composition/run-cell expansion |
| `motion-home` | 560ms | Homepage authored section transition |
| `motion-camera-max` | 700ms | Future optional bounded visual camera only |

Frontier is an immediate semantic snap followed by a 180ms opacity/rule settle. Citation line drawing is 240ms only after both endpoints exist and never gates labels. Approval causes non-essential field motion to settle within 180ms. Recovery adds its verification mark at 220ms after the authoritative record is rendered. Forbidden: looping glow, particles, orbiting forms, global parallax in Theater, count-up confidence, jelly/spring drift, delayed authoritative text, or sympathetic movement of neighboring records.

## 17. Reduced motion

`prefers-reduced-motion` is a complete equivalent experience: data appears at once; selection and frontier snap; field/inspector/camera do not travel; line drawing is immediately complete; there is no parallax or ambient animation. Homepage chapters remain full native-scroll sections with immediate visual states. Approval and recovery show their exact confirmed states without cinematic staging. Replay changes the selected cursor immediately; playback can still advance discretely at the user-selected rate.

## 18. Investigation Theater desktop

The Theater is a 3-column instrument with a persistent bottom timeline, not a fullscreen spectacle.

```text
┌ Incident Spine: identity · source/replay · as-of status · lifecycle · mode · view · connection ┐
├───────────┬────────────────────────────────────────────────────────┬──────────────────────────┤
│ Execution │ Causal Field                                            │ Evidence Inspector       │
│ Rail       │ chronology + lanes + frontier + selected annotation    │ provenance / claim /     │
│ 216–248px │ min 620px; fluid                                        │ availability / raw       │
│ live only │                                                        │ 320–368px                │
├───────────┴────────────────────────────────────────────────────────┴──────────────────────────┤
│ Timeline / Playback: conventional controls · exact cursor authority · 112–132px              │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

At 1440×900: Incident Spine is 64–76px, Execution Rail 232px, Inspector 344px, gap 16px, field min-width 620px, bottom timeline 124px. Below 1180px, the Execution Rail changes to a compact stage strip; it is never falsely shown for showcase replay. The view switcher changes Field/Evidence Graph within the central region while retaining one shared selected object and Inspector. Inspector selection is context-preserving; it never replaces the field.

## 19. Investigation Theater Story mode

Story mode foregrounds: incident question, current/selected observation, one claim/hypothesis summary, exact semantic assessment, approval boundary, recovery status, and every unavailable reason. Field labels remain `lane + #index`; selected annotation keeps source and sequence. Inspector uses plain-language heading, summary/excerpt, then provenance.

It hides only redundant raw event payloads, repeated identifiers, and implementation labels until requested. It cannot hide a contradiction, V3 unsupported result, no-claim graph limitation, source identity, as-of status, approval boundary, terminal limitation, or missing evidence.

## 20. Investigation Theater Engineering mode

Engineering mode adds, in disciplined rows: sequence, source event ID, phase/event type, node name, occurrence timestamp or relative time, provenance class, tool name/arguments where exposed, evidence ID, claim field, V2/V3 contract/version, relation label, and exact unavailable reason. It uses 11–12px mono metadata in the inspector and selected annotation; it does not make every field mark a paragraph.

The central field geometry remains identical to Story mode. Density grows in marginal labels and inspector sections, preserving comparability between modes.

## 21. Approval boundary

Pending approval is a **full-height decision gate** in the Human Boundary lane, aligned to its authoritative timeline slot. Two restrained gold vertical rules form a 16px aperture, capped by `HUMAN AUTHORITY REQUIRED`; a gold decision tab contains the proposed action, hypothesis excerpt, recovery criteria if exposed, optional reason, and plain Approve/Reject controls. Proposed action remains a dashed pre-boundary plate; no action or recovery form appears beyond the gate.

When pending, all non-essential field animation settles, focus moves to the boundary heading on explicit navigation, and evidence remains inspectable. Approve is neutral primary; Reject is outlined/oxide-text destructive, neither glows. After server-confirmed resolution, the gate gains a signed `APPROVED` or `REJECTED` tab and only then allows later authoritative records to appear. Gold means human authority only; it never means supported/safe.

## 22. Recovery/verification

The recovery sequence is explicit: **baseline observation → proposed/approved action → action state where known → post-action observation → verification → terminal outcome.** A proposal is dashed; an approval tab is not a health state; post-action data is another observation datum; verified recovery alone receives the closed double registration mark and green `VERIFIED` label.

Partial, failed, or unavailable recovery retains its own status/reason and open verification bracket. There is no green flood, checkmark confetti, or direct `approved → healthy` transition. If current data has only bounded recovery JSON, the inspector renders it as available details without inferring a verified recovery mark.

## 23. Evidence Graph coexistence

The Causal Field answers **how the investigation record unfolded**. The existing SVG Evidence Graph answers **which persisted claim/evidence structure can be audited**. Neither replaces the other.

- Use the current view switcher, URL-backed Evidence Graph `view`/`claim` state, and shared `selectedClaimField`/`selectedEvidenceId` controls.
- Selecting a claim/evidence in either surface highlights the same item in the other and preserves the Inspector; it never creates a relation not in `EvidenceGraphProjection`.
- Redesign the graph as two titled rails (`Claims` / `Cited evidence`) on a matte field with the citation grammar, V2 left bracket, V3 right assessment stamp, and a permanent relation legend.
- V2 renders structural status; V3 semantics render only when the actual REAL-INC-005 falsification artifact applies. Historical policy evaluation remains explicitly current policy, not historical execution.
- Live stays an honest fallback: incident-level evidence and aggregate V2/V3 strings, with the existing reason that per-assertion citations are unavailable. No empty generic graph.

## 24. Homepage narrative

The homepage is a continuous native-scroll editorial sequence. Every chapter has an ordinary semantic section, static DOM/SVG fallback, and an accepted source authority.

| Chapter | Purpose / authority | Visual and motion | Responsive/reduced-motion / CTA |
|---|---|---|---|
| 00 — Disturbance | Introduce an incident as structured disturbance; REAL-INC-003 hero selection | Sparse incident index and first observation datum resolve into ordered marks (560ms once) | Stacked heading/field; immediate final state; `Watch REAL-INC-003`. |
| 01 — Observation | ARGUS observes before concluding; REAL-INC-003 replay events | One observation rail becomes indexed datums | Rail becomes vertical list; no autoplay under reduced motion. |
| 02 — Investigation | Tool/context acquisition; projection/evidence sources | Tool plates and context tabs acquire sparse Proof Ledger labels | In-flow alternating rows; `View investigation`. |
| 03 — Hypothesis | Claim differs from fact; authoritative hypothesis fields only | Claim plate appears separate from observation rails | Claim follows evidence in document order; immediate state. |
| 04 — The Error That Looked Grounded | REAL-INC-005 replay/evidence/falsification | Claim → cited zero-match evidence → V2 structural pass → V3 unsupported stamp; user-paced | Vertical proof chain; immediate fully expanded equivalence; `Explore grounding`. |
| 05 — Human Boundary | System architecture explanation, not false claim about showcase | Full-width decision gate explains server-confirmed authority | In-flow gate with labelled states; `How approvals work`. |
| 06 — Recovery | Action is not recovery; accepted recovery artifacts only | Baseline/action/post-action/verification sequence, withholding unavailable | Stacked record chain; no celebratory transition. |
| 07 — Memory | Corpus, Engineering Evolution, Lab authorities | Indexed incident archive expands into route labels | Case rows; `Explore incidents` / `Open lab`. |
| 08 — Enter the Instrument | Handoff to real Theater | Editorial field aligns to a bounded Theater preview, then conventional control affordance | Show a compact real preview; `Enter Investigation Theater`. |

No scroll hijacking, scroll-driven fake event timing, fake map, fake metric, or opacity concealment of authoritative content. Intersection entry may trigger one bounded presentation transition but native scroll remains in control.

## 25. Homepage renderer decision

**Decision: DOM/SVG only.** The Causal Field’s useful information—ordered rails, indexed marks, citations, checks, frontier, and text provenance—is clearer, accessible, responsive, exportable, and lower-cost in SVG/DOM. WebGL contributes no unique comprehension benefit to this homepage direction and would add bundle/lifecycle/fallback complexity during a performance-sensitive narrative. Any future WebGL pitch must demonstrate a measurable comprehension task SVG cannot serve; “premium” or “immersive” is insufficient.

## 26. Theater renderer decision

**Decision: no Theater WebGL prototype.** The Theater is operational reading software. Current evidence requires precise keyboard access, semantic DOM, small-object inspectability, stable deterministic positions, and conservative performance; SVG/DOM meets all of these without obscuring source truth. A later prototype would require an explicit hypothesis that a bounded visual transition improves cursor comprehension over SVG, plus an equal DOM control/readout and baseline comparison.

## 27. `/investigate`

Treat intake as an operational instrument, not a cinematic scene. The page has: (1) `LIVE INVESTIGATION` eyebrow and concise expectations; (2) health/advisory status with exact unavailable language; (3) a single alert intake form broken by thin rules into incident signal, context, and submit; (4) post-submit state that names the incident ID and explains that the live Theater will expose only recorded steps as they arrive. Use source/provenance labels for backend availability. On mobile, inputs are full width with 44px controls; no causal map is forced onto the form.

## 28. `/incidents`

Design the route as a **case archive / investigation memory**. Keep exactly `All Incidents`, `Engineering Evolution`, and `Fault Classes` as the primary corpus views and retain existing URL state.

Use dense case rows on desktop: incident ID/index, concise title/fault class, source identity (`SHOWCASE REPLAY`/`LIVE`), lifecycle/outcome state, one evidence/semantic-status annotation where authoritative, and a direct action. Use cards only for featured REAL-INC-005 failure detail and mobile tap targets. Preserve negative result visibility: REAL-INC-005 carries `STRUCTURALLY GROUNDED / SEMANTICALLY UNSUPPORTED` as separate textual annotations, never a polished success card. Filters reflect actual existing fields only. On mobile, each row becomes a two-line case ledger with disclosure; source and limitation text remain visible.

## 29. `/lab`

The Lab is an analysis bench with the current five tabs—Grounding, Models, Retrieval, Evaluation, Failure Analysis—unchanged. Tabs are rule-based, labelled, keyboard conventional, and URL-backed; active state uses neutral focus/under-rule, not a floating segmented capsule.

Each tab uses a fixed comparison grid: question/provenance column, primary evidence/table/chart area, and conclusion/limitation margin. Data tables retain semantic DOM and horizontal containment at small sizes. Unavailable results explain why. Failure Analysis opens with the REAL-INC-005 chain: claim, cited zero-match log, V2 structural status, V3 semantic status, implication; no aggregate score hides that progression. No persistent WebGL.

## 30. `/architecture`

Architecture is a documentation-backed system map, not live telemetry. Preserve the seven-section rhythm, 24 documented components, ten-step flow, three current production tools, and separately marked future work. Use SVG/DOM: ordered flow rails, component plates, source-path annotations, and `CURRENT`/`FUTURE` registration marks. Tooltips are supplementary; all relationships and limitations appear in DOM. Mobile changes the map to an ordered flow with expandable component groups—never a tiny pan/zoom diagram.

## 31. `/engineering`

Engineering is a technical case study with nine documented stages. Use a numbered left stage rail and an editorial main column whose invariant structure is: **Problem → Failure observed → Decision → Correction → Outcome**. Measurements and citations appear as Proof Ledger marginalia with source references; diagrams use rules, decision brackets, and version labels. Mobile collapses to a top stage selector plus in-flow chapter; numbers retain tabular mono treatment. No WebGL.

## 32. `/foundation`

Retain its development-only production 404 behavior and unlinked status. Expand it as the Phase 3 redesign laboratory with galleries for: color semantics; typography; Proof Ledger A/B/C density; evidence/object forms; unavailable states; status; approval gate; chronology/citation/check/selection grammar; motion tokens; local selection response; timeline/frontier; Story/Engineering density; desktop/tablet/mobile examples; reduced-motion and fallback states. Each sample must show its semantic label and accessible DOM equivalent.

## 33. Shell/navigation

The shell becomes a 56px editorial instrument bar: left `ARGUS` wordmark (Geist Mono, tracked), one 1px vertical rule, current route label/section index, then primary navigation; right command palette, compact backend health text, mode toggle, and `Start investigation`. It is sticky with opaque/88% backdrop ground, not a floating glass capsule.

Desktop preserves current `lg` / 1024px safety breakpoint. At 820px and below, show wordmark, current route, command access, and menu; the sheet uses a vertically indexed route list, mode, health, and CTA. Backend health remains advisory and compact, never a hero metric. Icons supplement text; use existing Lucide for generic controls, and simple custom rules/ticks/brackets only for cartographic semantics.

## 34. Responsive system

| Viewport | Composition |
|---|---|
| 1440×900 | Full 3-column Theater, bounded field, bottom timeline, 32px page margin. |
| 820×1180 | Incident Spine; compact horizontal stage strip/view switcher; field above inspector; timeline fixed in normal flow below. 24px margins. |
| 390×844 | Incident Spine; field/view selector; one active primary surface at a time; inspector in flow after selection; sticky bottom timeline controls; 16px margins. No hover, drag, or desktop compression. |
| 3840×2160 | Same information density as desktop; 1600px max instrument rail, larger whitespace and field breathing room only. DPR remains capped; no extra annotations/widgets. |

Tablet has its own explicit reflow because the current nav breakpoint protects 820px overflow. Mobile selection opens the inspector below the field and preserves a `Back to field` focus target. The graph uses vertical Claim → Citation → Evidence chains on mobile.

## 35. Accessibility

- Reading order: Incident Spine → controls/view tabs → Field record list/field equivalent → Inspector → timeline/playback. SVG is labelled; each record has a button/list equivalent in DOM.
- Keyboard: arrow keys may move between ordered field records only when focus is inside the field; Enter/Space selects; Tab reaches conventional controls; Escape clears selection/returns to field. Do not steal page scroll.
- Evidence Graph: claims/evidence are real buttons with `aria-pressed`, association text, visible focus, and a DOM summary of cited targets. SVG connectors are decorative because the relation is spoken/written.
- Announce selected record, as-of sequence, and unavailable reason through a polite live region only on user action. Avoid announcing every playback tick. Use `role=status` for connection/availability and `alert` only for blocking mutation failure.
- Pending approval moves focus to its heading after direct navigation, not on passive data arrival; approve/reject use clear labels and confirm server state through status text.
- At 200% zoom, layout is single column; field supports vertical scrolling or record list fallback, not clipping. Text meets contrast requirements; color never stands alone.
- If a future optional renderer is unavailable/context-lost, show the same DOM/SVG field with a concise status message. Touch targets are at least 44×44px.
- Add an axe-class automated accessibility scan in a later Phase 3/QA implementation alongside existing targeted browser tests; it supplements rather than replaces keyboard and screen-reader review.

## 36. Performance

The selected DOM/SVG system must be fast by construction: virtualize/cluster field annotations above a measured threshold, reuse stable SVG paths, and never schedule an idle RAF. No dynamic shadows, animated noise, or continuous rendering.

The Phase 1 prototype gates remain the ceiling for any future optional renderer; they are deliberately stricter than art references:

| Target | DPR | Preferred / hard triangles | Preferred / soft draw calls | Median authored motion |
|---|---:|---:|---:|---:|
| Desktop | 1.5 | <200k / 250k | <70 / 100 | ≥55 FPS |
| Tablet | 1.25 | <120k / 150k | <50 / 60 | ≥45 FPS |
| Mobile | 1.0–1.25 | <60k / 80k | <35 / 45 | ≥30 FPS |

For a hypothetical future renderer: lazy-load at route/section boundary; keep the shell renderer-free; cap textures at 2048px total resident sources under 16MB preferred; no video textures, dynamic shadows, or per-record shader effects; suspend with `IntersectionObserver`, `visibilitychange`, and `document.hidden`; stop RAF after motion settles; dispose renderer, geometry, materials, textures, observers, and listeners on unmount; provide context-loss static SVG fallback; and enforce zero CLS by reserving the field box. Bundle admission requires a measured route-level budget and no regression to common-shell JS.

## 37. Renderer architecture recommendation

**Current recommendation: DOM/SVG only.** It fits Next/React, retains semantic DOM, avoids a dependency install, and is sufficient for the chosen grammar. Do not add Three.js, React Three Fiber, `@react-three/drei`, GSAP/ScrollTrigger, or Lenis for Phase 3.

If a later, separately approved comprehension experiment proves WebGL necessary, prefer a lazily loaded bounded React Three Fiber adapter over ad hoc global Three.js because it can live inside the existing React lifecycle; use plain Three.js only if the experiment needs a renderer surface R3F measurably impedes. Default to no drei. This is not approval to install either dependency.

## 38. Design tokens

| Group | Tokens |
|---|---|
| Color | Values in §12; `semantic-*`, `focus-ring`, `decision-boundary` = human gold with neutral rule/text redundancy |
| Type | `display`, `section`, `page-title`, `field-title`, `body`, `metadata`, `annotation` values in §14 |
| Space | 4, 8, 12, 16, 24, 32, 48, 64, 96, 128px; default component rhythm 16/24/32 |
| Radius | `mark:4`, `control:6`, `panel:8` px |
| Border | `rule:1px`, `strong:1px`, `frontier/focus/gate:2px` |
| Shadow | `none`, `subtle`, `overlay` values in §13 |
| Motion | `140/180/220/240/300/380/560/700ms`; easings in §16 |
| Field geometry | lane gap 52px desktop/48px tablet/44px mobile; rail 1px; record mark 8–18×8–10px; annotation stem 1px; annotation offset 12px; selected lift 3px; frontier 2px; citation 1px/2px focused; run-cell min width 44px |

## 39. Signature moments

1. **Indexed disturbance:** a real first signal becomes an ordered observation datum. Product reason: establish observation before narrative; source: REAL-INC-003; motion: one 560ms resolve; reduced/mobile: final/static vertical datum; risk: never decorate a missing record.
2. **Claim is not observation:** a claim plate appears in a separate Claims lane. Product reason: preserve inference boundary; source: projection hypothesis; motion: 220ms local annotation; mobile: follows observation list; risk: do not imply validation.
3. **Grounded-looking failure:** REAL-INC-005 shows citation, zero match, V2 structural pass, V3 semantic unsupported. Product reason: teach proof rigor; motion: user-paced 240ms connectors; reduced/mobile: complete vertical chain; risk: V3 only where artifact exists.
4. **Observation frontier scrub:** `AS OF SEQ n` meridian holds historic truth while live notices stay separate. Product reason: forensic time travel; motion: snap + 180ms settle; mobile: sticky cursor label; risk: never dim/leak future facts.
5. **Provenance without losing place:** selection opens a ledger annotation and Inspector while the field stays fixed. Product reason: inspect context; motion: 220/300ms; mobile: in-flow Inspector; risk: selection is not support.
6. **Authority settles:** approval gate quiets movement and foregrounds human choice. Product reason: make system boundary clear; motion: settle only; mobile: in-flow gate; risk: no post-boundary imagery before confirmation.
7. **Verification, not celebration:** paired observations close only with verified recovery. Product reason: distinguish action/outcome; motion: 220ms mark; mobile: sequential ledger; risk: partial/unknown remains visibly partial/unknown.
8. **Enter the instrument:** homepage editorial field aligns with bounded Theater preview. Product reason: route transition has semantic continuity; motion: native-scroll/560ms alignment; mobile: ordinary CTA; risk: no fake shared live state.

## 40. Wireframe compositions

### Homepage desktop hero

```text
ARGUS / 00                                                             [Watch REAL-INC-003]
AI incident investigation for distributed systems
Observe before conclusion. Inspect every boundary.
──────────────────────────────────────────────────────────────────────────────────────
  #001  OB ──■── #002 CX ──⊏── #003 CL ──▭── #004 CK ──[ V2 | V3 ]
                           Proof Ledger: REAL-INC-003 · replay source
```

### Homepage grounding-failure section

```text
04 / THE ERROR THAT LOOKED GROUNDED
CLAIM ▭ failure_mechanism
        └── CITES ──┐
                    └── E-… TOOL PLATE  query_logs(...)  0 matches
        [ V2: structurally valid ]  [ V3: unsupported ]
Reason / validator provenance / explicit limitation                          [Explore Lab]
```

### Theater desktop

```text
INC-… · SHOWCASE REPLAY · AS OF SEQ 14 · RUNNING · STORY [Field|Evidence Graph]
┌ EXECUTION ┐ ┌──────────── CAUSAL FIELD ────────────┐ ┌── EVIDENCE INSPECTOR ──┐
│ live nodes │ │ OB ■  CX ⊏  CL ▭  CK [V2|V3]         │ │ #014 / tool result     │
│ or reason  │ │                 │ AS OF SEQ 14       │ │ source / evidence ID   │
│ unavailable│ │                 │░ not observed      │ │ relation / excerpt      │
└────────────┘ └─────────────────────────────────────┘ └────────────────────────┘
Timeline: |< <  Play  > >|   1x 2x 4x 8x              Step 14 / 23
```

### Theater tablet

```text
Incident spine / source / as-of / lifecycle / mode
[Stages] [Field] [Evidence Graph]
┌──────────────── Causal Field ────────────────┐
└───────────────────────────────────────────────┘
Selected record → Inspector (in flow)
Timeline/playback (in flow)
```

### Theater mobile

```text
INC-… · AS OF SEQ 14                         [•••]
[Field] [Graph] [Stages]
OB #12 ■
CX #13 ⊏
CL #14 ▭  ← selected / frontier
──────────── Inspector: source, status, reason
[ < ][ Play ][ > ][ Latest ]        sticky timeline controls
```

### Evidence Inspector

```text
#014 · TOOL RESULT · AVAILABLE
source / tool / event type
sequence / time / evidence ID
SUMMARY OR BOUNDED EXCERPT
RELATION: CITES / V2 / V3 (when authoritative)
LIMITATION OR UNAVAILABLE REASON
RAW DETAILS (Engineering only)
```

### Approval state

```text
OBSERVATIONS / CLAIMS / CHECKS       ║  HUMAN AUTHORITY REQUIRED  ║  (no later facts)
evidence remains inspectable         ║ proposed action / criteria ║
                                     ║ [Approve] [Reject] reason ║
```

### `/incidents`

```text
CASE ARCHIVE / 05
[All Incidents] [Engineering Evolution] [Fault Classes]
REAL-INC-005  … failure class … SHOWCASE REPLAY  STRUCTURAL: VALID / SEMANTIC: UNSUPPORTED →
REAL-INC-…    …                                                …                         →
```

### `/lab`

```text
ANALYSIS BENCH / evidence and limits
[Grounding] [Models] [Retrieval] [Evaluation] [Failure Analysis]
Question / source  │  comparison table or chart  │  conclusion / limitation ledger
```

### `/architecture`

```text
SYSTEM MAP / documentation-backed
01 ingest → 02 durable event log → 03 projection → 04 Theater
component plates / source annotations / CURRENT ── FUTURE (separate rule)
```

## 41. Component evolution map

| Category | Current components / role |
|---|---|
| Preserve behavior / restyle | `TopNavigation`, `MobileNavigation`, `PageContainer`, `PageHeader`, shell primitives, status primitives, `EvidenceCard`, playback controls, `ApprovalPanel`, `CompletionPanel` |
| Recompose | `InvestigationTheater`, `TimelinePanel`, `ReasoningPanel`, `EvidencePanel`, `IncidentsCorpusShell`, homepage section sequence, Lab shell layouts |
| Extend visually | `EvidenceGraphView`/detail, `NodeGraphPanel`, route explorers, status/unavailable states, Foundation showcase |
| Prototype | SVG/DOM `CausalField`, `ObservationFrontier`, `ProofLedgerAnnotation`, `FieldRecordMark`, `RelationshipOverlay`, `EvidenceInspector` presentation shell |
| Do not touch | reducers; React Query hooks/data ownership; SSE/event transport; API routes/contracts; showcase artifacts/sync/hashes; `IncidentPresentationProjection`; `Maybe`; presentation and Theater stores’ truth boundary; foundation production 404 |
| Possible new presentation component | `IncidentSpine`, `ExecutionRail`, `FieldLegend`, `ApprovalGate`, `RecoveryLedger`, `CausalFieldRecordList` accessible equivalent, `StoryEngineeringDensity` primitives |

## 42. Originality audit

ARGUS is not a reskin of Kage: it has no pilgrimage, world landscape, mist, ritual pacing, or central landmark; its continuity is source-indexed investigation history. It is not Sylva: there is no botanical field, procedural ambience, pollen, pointer ecology, or organism-like response; determinism serves evidentiary comparison. It is not Towers: there is no skyline, cut plane, construction spectacle, weather, or temporal progress metaphor; the frontier is an availability meridian. It is not Sketchbook: there is no physical paper/page metaphor or direct-manipulation illusion; notation is forensic, not tactile. It is not ThreeUI: it does not inherit a generic gallery shell or shader-first identity; UI structure is used only for clear controls.

ARGUS’s own logic is **sequence rail + finite record lanes + Proof Ledger marginalia + an as-of meridian + unique human gate + verification closure**. Each form originates in a product fact, remains text-legible, and avoids aesthetic features that would imply magical reasoning or fabricated causal topology.

## 43. Anti-patterns

Do not introduce: generic AI-copilot chat chrome; neon/cyberpunk grids; a production topology map; force-directed “thought graphs”; embeddings/semantic-space distance; confidence height; citations as arrows/causal vectors; glass card stacks; empty lanes for symmetry; data-as-particles; glow-based states; global hover motion; animated numbers that delay facts; scroll hijacking; fake live telemetry; a fake 14-node replay graph; approval success before server resolution; recovery success before verification; `V3` claims where the report is unavailable; or a replacement source model.

## 44. Phase 3 implementation contract

Phase 3 may safely implement **design-system evolution only**: CSS token migration/adaptation; Geist hierarchy; shell/navigation restyle; rules/surfaces; restrained status/evidence forms; Proof Ledger primitives; citation/check/selection styles; Inspector primitives; exact motion/reduced-motion tokens; Foundation gallery; responsive samples; and automated accessibility scan setup. It may restyle existing components while preserving their rendered data, local state semantics, URLs, tests, and unavailable reasons.

Phase 3 must **not** build the full Causal Field, WebGL, new renderer dependencies, alternative reducer/store, production topology view, new data contracts, changes to reducers/APIs/backend, artifact regeneration, or a change to human approval behavior. Full spatial-field integration belongs to a later phase after the Phase 3 primitives are validated against the source and browser tests.
