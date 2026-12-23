# Phase 9: Investigation workspace screens

Five screens that make ARGUS work as an investigation workspace and not only
as a narrative showcase. Every value shown is read from an existing data
path: the live backend (`GET /incidents`, `GET /incidents/{id}`, the SSE
event stream) or the accepted showcase package. No backend, schema, or
permission changes were made, and no endpoint was added.

## Screens and routes

| # | Screen | Route | Status |
|---|--------|-------|--------|
| 1 | Dashboard | `/dashboard` | New route, added to primary nav and the command palette |
| 2 | Investigate (create and search) | `/investigate` | Rebuilt: search/filter panel plus the existing creation form |
| 3 | Investigation workspace | `/incidents/[id]`, `/investigate/[id]` | Extended: briefing strip, sticky tab bar, progressive narrative |
| 4 | Evidence analysis | `/incidents/[id]?view=evidence` | New Theater view |
| 5 | Findings report | `/incidents/[id]?view=report` | New Theater view |
| 6 | Approvals queue | `/approvals` | New route |
| 7 | Timeline ledger | `/incidents/[id]?view=timeline` | New Theater view |
| 8 | Compare investigations | `/compare?a=&b=` | New route |
| 9 | Services | `/services`, `/services/[service]` | New routes |
| 10 | Forensic review | `/incidents/[id]?view=forensics` | New Theater view |

Dashboard, Approvals, Services and Compare share a workspace
sub-navigation. Approvals, Services and Compare are also in the command
palette ("Workspace" group) and the mobile menu; the top bar is unchanged.

### 1. Dashboard
- Live status counts (in progress, awaiting approval, escalated, failed). Each
  one is a link to the matching filtered search. When the backend is
  unreachable they show "—" with the reason, never `0`.
- Accepted corpus figures: accepted count, evaluator pass count, fault classes.
- "Needs attention": live investigations awaiting a human decision first,
  then those still running.
- "Recent live investigations", newest first.
- "Accepted replays", each with the evaluator verdict and, where an accepted
  falsification report exists, the V3 semantic status of its mechanism claim.

### 2. Investigate
- One index over live investigations and the accepted corpus
  (`lib/workspace/investigation-index.ts`).
- Free-text search with AND semantics, plus source, status, and service
  filters. Filters live in the URL (`?q=&source=&status=&service=`); the
  query is debounced.
- Per-browser recent searches (localStorage, never sent anywhere), and `/`
  to focus the search field.
- Empty, loading (skeleton), no-match, and backend-unavailable states.
- Creation uses the unchanged `StartInvestigationForm`, which submits only
  the fields `POST /alerts/ingest` accepts. The lifecycle explanation is
  disclosed on demand.

### 3. Workspace
- A briefing strip answering the first five questions: root cause, failure
  mechanism, confidence, human decision, evidence. Claims carry a "Model
  claim" qualifier, and V3 semantic status appears beside the mechanism.
  The strip sits outside the spine `<header>`, so the lifecycle label stays
  the single authoritative one.
- Tabs: Investigation, Evidence (with count), Evidence Graph, Report. They
  follow WAI-ARIA tabs semantics with Arrow/Home/End, are sticky under the
  top navigation, and are deep-linkable via `?view=`.
- Long replay narratives are clamped to two lines with a "Read full summary"
  toggle. The text stays in the DOM.

### 4. Evidence analysis
- Coverage: totals, tool versus context, cited-by-a-claim, zero-match results.
- A filterable list (kind, text, cited only) and a viewer showing the
  observed content, provenance (class, offset, tool arguments, match count),
  and the claims that cite this item.
- Observation and interpretation are labelled separately ("Observed fact" or
  "Retrieved context", versus "Model interpretation"). A citation is always
  described with the existing `CITATION_MEANING`, never as support.
- When claim-level data is unavailable (live sources), citations are
  *unknown*, never "none".

### 5. Findings report
- Numbered sections: executive summary, causal assessment (claims, evidence
  refs, V2 and V3 verdicts), confidence, human decision and proposed action,
  outcome and recovery, evaluation against ground truth (replays only),
  evidence references, timeline, and known limitations.
- Live sources also show the backend's own supported, contradicted, and
  missing lists, plus the model-generated postmortem, labelled as model output.
- Report status is shown as "Derived, not reviewed", because ARGUS has no
  report review workflow. The only human decision reported is the real
  remediation approval.
- Exports are entirely client-side: Copy as Markdown, Download `.md`, and
  Print / Save as PDF. A print stylesheet swaps the dark tokens for a light,
  high-contrast set.
- When the timeline is scrubbed, a banner says the report reflects an
  earlier sequence and offers "Show latest".

### 6. Approvals queue
- Every live investigation at `pending_approval`, oldest first, plus the
  recently decided ones (`approval_decision` set).
- The review panel shows the gate question, hypothesis and confidence
  (labelled as model interpretation), proposed action and recovery criteria
  as rows, evidence counts, and a "Read before deciding" block when
  contradicted claims or missing evidence exist.
- Decisions go through the existing `useApproveIncident` mutation (the real
  `POST /incidents/{id}/approve`). There is a confirm step, and the copy says
  plainly that action execution is simulated in this backend build
  (`execute_action` in `nodes.py`). Nothing is optimistic: an item leaves
  the queue only after the backend confirms. 401/403, 409, and unreachable
  errors each have their own message.

### 7. Timeline ledger
- Every timeline record, filterable by actor, phase, text, and "with
  evidence only", with expandable detail (node, provenance; raw payload in
  Engineering mode) and evidence chips that open the Evidence view.
- "View as of here" moves the same playback cursor the Investigation view
  uses, so the whole Theater re-renders at that point.

### 8. Compare
- Two accepted replays side by side: overview, ARGUS claims, evaluation
  dimensions, grounding, and evidence counts. Rows that differ are marked,
  and "Differences only" can hide the rest. The A/B pair and filter live in
  the URL. Limited to accepted replays, since live runs carry no evaluated
  dimensions.

### 9. Services
- A directory of every service seen in live investigations or the accepted
  corpus, including services that appear only as an ARGUS-asserted root
  cause. Each service page lists its investigations and how ARGUS's claims
  named it, labelled as claims rather than ground truth.

### 10. Forensic review
- The accepted post-run forensic package for a replay: questions with
  verbatim Yes/No answers in a neutral colour (a "Yes" is often the bad
  outcome), analyst notes, every other finding kept verbatim, and source
  provenance including the SHA-256.
- Withheld while the timeline is scrubbed to an earlier point, following
  the same temporal-integrity rule the Theater uses for terminal outcomes.

## Design research

The Refero MCP was **not connected** in the session that produced this work
(confirmed from the session connector list), so no Refero references were
retrieved. The references below are public product documentation and
teardowns that were actually retrieved:

| Reference | Pattern adapted | Where |
|---|---|---|
| [incident.io: timeline](https://incident.io/changelog/tell-the-full-story-with-your-incident-timeline), [timeline curation](https://incident.io/blog/timeline-curation) | The timeline reads as a story, not a log; one curated timeline per incident | Report timeline section; workspace tabs |
| [Datadog: incident timeline](https://docs.datadoghq.com/service_management/incident_management/investigate/timeline/) | The timeline as the primary record of work done | Report sections ordered around the record |
| [Rootly: incident timeline](https://docs.rootly.com/incidents/incident-timeline/incident-timeline) | Filterable, exportable chronological feed | Evidence filters; Markdown export |
| [AWS Incident Manager: incident details](https://docs.aws.amazon.com/incident-manager/latest/userguide/tracking.html) | An overview tab with key facts and recent events; full detail on separate tabs | Briefing strip plus tabbed workspace |
| [Linear: custom views](https://linear.app/docs/custom-views), [filters](https://linear.app/docs/filters), [display options](https://linear.app/docs/display-options) | Filters narrow a list; views are durable and shareable | URL-backed filters on Investigate; dashboard metrics link to filtered views |
| [Perplexity citations teardown](https://aiuxplayground.com/teardowns/perplexity/citations) | Every claim links to its source; the source panel stays beside the answer | Claim → evidence refs (E1…) in the report; evidence viewer beside the list |

No product's branding or layout was copied. The visual language is ARGUS's
own: the existing dark tokens, mono metadata, hairline rules, and the frozen
semantic palette in `lib/design/semantics.ts`.

## Fixes made along the way

- **Type scale was silently dropped app-wide.** `cn()` (tailwind-merge) read
  the custom `text-page-title` / `text-meta` / … utilities as text colours
  and removed them whenever a `text-text-*` colour followed. Every
  `PageTitle` and `MetaLabel` rendered at 16px as a result.
  `lib/utils.ts` now registers the type scale with
  `extendTailwindMerge`.
- **`?view=` deep links were stripped from the URL.** The store-to-URL
  effect in `use-evidence-graph-url-state.ts` wrote back the pre-hydration
  view on the hydration commit (and again under StrictMode's effect
  replay). It now reads the live store state via `getState()`.

## Known limitations

- Claim-level citations and grounding exist only for showcase replays. For
  live investigations the Evidence view shows citations as unavailable, and
  the report falls back to the hypothesis text plus the backend's
  supported, contradicted, and missing lists.
- The live list has no server-side search or pagination
  (`GET /incidents` returns everything), so search runs client-side.
- Dark is still the only theme. Print uses a light token set.
