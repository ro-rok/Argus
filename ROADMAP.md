# Roadmap — from this notebook to the deployed app

Work through these in order. Each one is scoped to be a single, focused Claude Code
session — don't ask it to "build the whole app," ask it for one milestone at a time
and review before moving on. Paste the prompt under each milestone into Claude Code
once the previous milestone is working.

Reference the full design doc (`argus-capstone-design-doc.md`) alongside all of
these — paste it into Claude Code's context at the start of each session, or keep
it in the repo (e.g. `docs/design-doc.md`) so Claude Code can read it directly.

---

### M1 — Notebook prototype (this scaffold)
Validate the core mechanics: synthetic data, embedding + retrieval, a simplified
3-node LangGraph agent. Done when `01_prototype_agent.ipynb` runs top to bottom
and the agent's hypothesis is at least plausible against the ground truth.

### M2 — Expand the graph to the full design
Still in the notebook — don't scaffold the backend yet, this is still about getting
the AI logic right where iteration is fast.

> **Prompt:** "Using the attached design doc's Agent Design section (§9) as the
> spec, expand the LangGraph graph in `notebooks/01_prototype_agent.ipynb` from
> the current 3-node version to the full graph: Triage → Retrieve Context → Plan
> Investigation → Gather Evidence (with a real tool-calling loop, capped at 3
> iterations) → Hypothesize → Self-Verify → conditional Action-Required branch →
> Human Approval Gate (using `interrupt()`) → Execute/Report → Draft Postmortem →
> Update Knowledge Base. Implement 2-3 of the tools from §10 as mocked Python
> functions returning fake-but-plausible data (metrics query, log search, GitHub
> deploys) so the loop has something real to call. Keep everything in the notebook
> for now."

### M3 — Scaffold the FastAPI backend
Move validated notebook code into a real app structure.

> **Prompt:** "Scaffold a FastAPI backend at `backend/` matching the System
> Architecture (§7) and API Design (§15) sections of the attached design doc.
> Move the LangGraph graph, state schema, and tool functions from
> `notebooks/01_prototype_agent.ipynb` into `backend/app/agent/`. Implement the
> `/alerts/ingest`, `/incidents`, `/incidents/{id}`, and `/incidents/{id}/approve`
> endpoints from §15. For now, run the graph synchronously inside the request
> (no task queue yet — that's the next milestone) so I can test it end to end
> quickly."

### M4 — Async task queue + WebSocket streaming
> **Prompt:** "Add an ARQ-based background task queue so `/alerts/ingest` enqueues
> the investigation instead of running it inline, per §7 of the design doc. Add a
> `/ws/incidents/{id}` WebSocket endpoint that streams each LangGraph node's
> output as it completes, so a client can watch the investigation happen live."

### M5 — Real MongoDB Atlas Vector Search
Replace the notebook's in-memory cosine-similarity retrieval with the real thing.

> **Prompt:** "Replace the in-memory retrieval from the notebook with real hybrid
> retrieval per §11 of the design doc: create a MongoDB Atlas Vector Search index
> on a `chunks` collection (embeddings via OpenAI `text-embedding-3-small`,
> config-flag-abstracted per §11 so a local `fastembed` provider can be swapped in
> later), combine with an Atlas Search text index via reciprocal rank fusion, and
> add metadata pre-filtering by `service_name`/`doc_type`. Write an ingestion
> script that chunks and embeds the hardcoded runbooks from the notebook into
> Atlas."

### M6 — Multi-model fallback router
> **Prompt:** "Implement the model router from §20 of the design doc: try
> `llama-3.3-70b-versatile`, fall back to a second and third Groq model on a 429
> (reading the retry-after header), and only fall back to OpenAI as an absolute
> last resort. Wire this in underneath the existing LangGraph agent calls — it
> should be a drop-in replacement for however the notebook currently calls Groq,
> not a second agent."

### M7 — Next.js frontend
> **Prompt:** "Scaffold a Next.js frontend at `frontend/` per §16 of the design
> doc: a Dashboard listing incidents, and an Incident Detail page that connects to
> `/ws/incidents/{id}` and renders the investigation timeline live as nodes
> complete, with approve/reject buttons that call `/incidents/{id}/approve` when
> the graph is paused at the human-approval interrupt."

### M8 — Phase B: real chaos-engineering testbed
This is the one that turns the project from "RAG over documents" into "real
observability + real faults" — see §6 of the design doc.

> **Prompt:** "Set up Google's 'Online Boutique' microservices demo via Docker
> Compose locally, instrument it with Prometheus for metrics, and write a small
> chaos script that can kill a container or inject latency into one service. Wire
> the metrics-query and log-search tools from the agent to hit this real stack
> instead of returning mocked data."

### M9 — Demo & Showcase mode
> **Prompt:** "Implement the Demo & Showcase architecture from §17: capture 3-5
> real investigation runs from the Phase B chaos experiments as JSON transcripts,
> bundle them as static frontend assets, and build a 'Guided Replay' view that
> replays a transcript through the same Incident Detail timeline component with
> realistic per-step timing, with zero backend calls. Then add an opt-in 'Live
> Trigger' button, rate-limited per session, that runs a real investigation
> instead."

### M10 — Deploy
> **Prompt:** "Set up deployment per §18 of the design doc: a `render.yaml`
> Blueprint defining the FastAPI web service and the ARQ background worker, a
> Vercel config for the Next.js frontend, a GitHub Actions workflow that runs
> lint + tests + the eval suite on every PR and deploys on merge to main, and a
> checklist of environment variables to set in the Render/Vercel dashboards."

---

After M10, the eval harness (§13) and the resume-bullet placeholders (§23 of the
design doc) are the last things worth doing before calling this resume-ready —
you need real numbers from real eval runs, not estimates.
