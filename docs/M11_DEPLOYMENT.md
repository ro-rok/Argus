# M11: GitHub-Connected Deployment to Vercel and Render

> Since this was written the live investigation API is closed by default and the
> default models and retrieval changed. See `docs/chaos-lab/DEPLOYMENT_GUIDE.md`.

Deployment is performed by connecting this GitHub repository directly
through the Vercel and Render **dashboards**. No CLI deploys, no platform
APIs, no `vercel.json`/`render.yaml`/Dockerfiles were added — Vercel
auto-detects the Next.js app and Render's dashboard forms collect the few
commands this document specifies.

This document is written to be followed step by step while clicking through
the dashboards. It does not claim any deployment has happened — see
"Deployment status" at the bottom, which must be updated honestly as each
real step completes.

**M11 correction pass:** ARGUS is currently a low-traffic portfolio/demo
application, so the initial Render deployment runs the FastAPI API and the
ARQ worker as two supervised OS child processes inside **one** Render Web
Service, instead of two separately-scaled Render services. The two
standalone commands (`uvicorn app.main:app ...` and
`arq app.worker.WorkerSettings`) remain valid and unchanged, so ARGUS can
be split into two independently-scaled Render services later with zero
application changes — only a dashboard reconfiguration.

## Architecture

```
GitHub repository
  ├─▶ Vercel  ── Next.js frontend (frontend/)
  └─▶ Render  ── ONE Web Service (backend/)
        ├── FastAPI API process   (uvicorn app.main:app)
        └── ARQ worker process    (arq app.worker.WorkerSettings)
        supervised by backend/scripts/run_render_service.py

Existing external infrastructure (not managed by this deployment):
  MongoDB Atlas · Redis · Groq · OpenAI
```

Browser traffic path (unchanged by this milestone):

```
Browser
  → Vercel same-origin Next.js Route Handler (app/api/argus/*, app/api/health)
  → server-to-server fetch()
  → Render FastAPI backend
```

SSE path:

```
Browser EventSource
  → same-origin Vercel Route Handler (app/api/argus/incidents/{id}/events)
  → streaming server-to-server proxy (lib/api/proxy.ts::proxySse)
  → Render FastAPI SSE endpoint (GET /incidents/{id}/events)
  → Mongo durable event log
```

**Verified by reading the source, not assumed:** `frontend/lib/api/investigations.ts`
builds `investigationEventStreamUrl()` as a same-origin relative path
(`/api/argus/incidents/{id}/events`); `frontend/lib/investigation/event-stream.ts`
passes that relative URL straight into `new EventSource(url)`. Every other
browser call goes through `lib/api/investigations.ts`'s `requestJson()`,
which also only ever calls relative `/api/argus/*` paths. Client components
(`start-investigation-form.tsx`, `incidents-list.tsx`,
`live-investigation-theater.tsx`) import only the boolean
`isApiBaseUrlConfigured()` from `lib/env/client.ts`, never the raw
`NEXT_PUBLIC_ARGUS_API_BASE_URL` value — so nothing in the browser ever
constructs a cross-origin request to Render. See "CORS decision" below. None
of this changes with the single-Render-service correction: the FastAPI
process is still the one thing Render exposes publicly; the ARQ worker
process has no HTTP surface of its own, exactly as it had none as a
separate Render Background Worker.

## Prerequisites

- A Vercel account and a Render account, created by the user (not by this
  assistant) through their respective websites.
- The GitHub repository accessible to both Vercel and Render (via their
  standard GitHub App installation flow in each dashboard).
- An existing MongoDB Atlas cluster, connection string in hand.
- An existing Redis instance (managed, reachable from Render — e.g. Render
  Key Value, Upstash, or another managed Redis), connection string in hand.
- A Groq API key (console.groq.com). No OpenAI key is needed with the default retrieval mode.
- Nothing in this repository is committed or pushed by this preparation —
  the user commits and pushes when ready.

## Vercel dashboard configuration

Service: Next.js frontend, repository root subdirectory `frontend`.

1. Open the Vercel dashboard → **Add New… → Project**.
2. **Import** the ARGUS GitHub repository.
3. In **Configure Project**, set **Root Directory** to `frontend`.
4. Framework Preset: Vercel auto-detects **Next.js** from
   `frontend/package.json`'s `next` dependency and `next.config.ts` — confirm
   it shows "Next.js", do not override it.
5. Confirm **Install Command**: Vercel auto-detects pnpm from
   `frontend/pnpm-lock.yaml` (lockfile version `9.0`) and runs
   `pnpm install` (`--frozen-lockfile` in CI-equivalent mode). Leave this on
   the auto-detected default — do not override to npm/yarn.
6. Confirm **Build Command**: leave on the auto-detected default, which runs
   the `build` script in `frontend/package.json` — `next build`
   (`pnpm build`).
7. Confirm **Output Directory**: leave on the Next.js default (`.next`) —
   do not override.
8. **Node.js Version**: this repo's CI (`.github/workflows/ci.yml`) uses
   Node 22. `frontend/package.json` has no `engines` field, so Vercel uses
   its own project-level default. In **Project Settings → General → Node.js
   Version**, explicitly select **22.x** to match CI and the local dev
   environment.
9. **Environment Variables**: add the variable listed below under "Frontend
   environment variables". Add it to all three Vercel environments
   (Production, Preview, Development) if you want preview deployments to
   also reach a backend; at minimum add it to Production.
10. Click **Deploy**.
11. After the build finishes, record the real production URL Vercel assigns
    (e.g. `https://argus-xxxx.vercel.app`, or your configured custom
    domain).

No `vercel.json` is required — everything above is auto-detected from the
repository, and this deployment prep deliberately did not add one.

## Render dashboard configuration (single Web Service: API + worker)

Service type: **Web Service** (only one Render service for the backend —
do not also create a Render Background Worker; the worker runs as a
supervised child process inside this same service). Repository root
subdirectory `backend`.

1. Render dashboard → **New → Web Service**.
2. Connect the ARGUS GitHub repository.
3. **Root Directory**: `backend`.
4. **Language/Runtime**: Python 3. Render reads `backend/.python-version`
   (`3.13`, matching this repo's CI pin in `.github/workflows/ci.yml`) to
   select the exact interpreter — no separate `PYTHON_VERSION` environment
   variable is needed.
5. **Build Command**:
   ```
   pip install -r requirements.txt -r backend/requirements.txt
   ```
   (`backend/requirements.txt` alone is insufficient — the backend's own
   dependencies, e.g. `langgraph`, `langchain-groq`, `langchain-openai`,
   `pymongo`, `arq`, are actually split across the repo-root
   `requirements.txt` and `backend/requirements.txt`; both are required.
   Paths are relative to the repository root regardless of the Root
   Directory setting for the Build Command field on Render. Unchanged from
   the prior two-service preparation.)
6. **Start Command**:
   ```
   python scripts/run_render_service.py
   ```
   (Runs relative to the Root Directory, so this resolves to
   `backend/scripts/run_render_service.py`.) This is the new combined
   launcher — see "Combined launcher" below for what it does and why a bare
   `uvicorn ... & arq ...` shell one-liner was deliberately not used. It
   reads `$PORT` itself (Render's injected environment variable) and passes
   it to the FastAPI child; no hardcoded port anywhere.
7. **Health Check Path**: `/health` (unchanged). This is the minimal
   endpoint added in `backend/app/main.py` (`{"status": "ok"}`,
   process-liveness only — it does not probe Mongo/Redis/Groq/OpenAI, so it
   never claims an external dependency is healthy). The previously-existing
   `GET /incidents/__argus_health_probe__` probe (used by the frontend's own
   `app/api/health/route.ts`) intentionally returns 404, which is honest for
   the frontend's purposes but would **fail** Render's own health check
   (Render requires a 2xx/3xx response) — hence the dedicated `/health`
   route.
8. **Environment Variables**: add every variable listed below under "Render
   environment variables" — this one service now needs the full combined
   set (see also "Secret classification").
9. Deploy, then check the **Logs** tab for evidence that **both** processes
   started cleanly: a uvicorn startup line and an arq worker startup line
   (Redis connectivity, job polling), with no exceptions from either.
10. Record the real Render-assigned URL (e.g.
    `https://argus-xxxx.onrender.com`).

Do not give the frontend (Vercel) any of the backend's Mongo, Redis, Groq,
or OpenAI credentials — the frontend's only backend-facing variable is
`NEXT_PUBLIC_ARGUS_API_BASE_URL`, which is not a secret.

### Combined launcher

`backend/scripts/run_render_service.py` supervises the FastAPI and ARQ
processes as two separate OS child processes (not threads, not asyncio
tasks inside the FastAPI event loop — LangGraph investigation execution
still only ever runs inside the ARQ worker's job handler or, for approval
resume, inside the FastAPI process's own request handler, exactly as
before this correction).

Why not `uvicorn ... & arq ...`: if the worker child dies, a bare
shell-backgrounded command leaves uvicorn (and therefore Render's HTTP
health check) green while submitted investigations sit queued forever with
no visible failure. The launcher instead ties both processes' fates
together:

- Starts the FastAPI child (`python -m uvicorn app.main:app --host 0.0.0.0
  --port $PORT`) and the ARQ child (`python -m arq app.worker.WorkerSettings`).
- Installs `SIGTERM`/`SIGINT` handlers that terminate both children — this
  is how Render's own restart/redeploy signal reaches both processes.
- Polls both children; if either exits for any reason other than this
  launcher's own shutdown, it terminates the sibling immediately and exits
  nonzero, so Render's process supervisor treats the whole service as
  crashed and restarts it — instead of leaving a half-dead deployment
  running behind a passing health check.
- Waits for both children to exit before the launcher itself exits (a
  bounded 15-second grace period, then `kill()` as a last resort) so no
  child is orphaned on a clean shutdown.

The two standalone commands remain valid, unmodified deployment entry
points in their own right:

```
uvicorn app.main:app --host 0.0.0.0 --port $PORT
arq app.worker.WorkerSettings
```

`run_render_service.py` is a third, additional entry point — splitting
ARGUS into two Render services later means pointing each service's Start
Command at one of the two commands above; no code changes.

## Frontend environment variables (Vercel)

| Variable | Required | Value | Secret |
|---|---|---|---|
| `NEXT_PUBLIC_ARGUS_API_BASE_URL` | Yes | The real Render URL (Step 10 of the Render section above), e.g. `https://argus-xxxx.onrender.com` — no trailing slash | No |

Read in `frontend/lib/env/client.ts`. Consumed **server-side** by the Route
Handler proxies under `app/api/argus/*` and `app/api/health` (to build the
upstream `fetch()`/`EventSource`-source URL), and **client-side** only as a
boolean via `isApiBaseUrlConfigured()` — the raw value itself is never used
in browser-issued requests. See the CORS decision below for why this
remains safe with no backend CORS middleware.

## Render environment variables

One Render Web Service now contains both the API and worker processes, so
it needs the full combined set below (this is unchanged from the prior
two-service preparation's union of both services' variables — only the
number of Render services holding them changed, not the variables
themselves):

| Variable | Required | Value | Secret |
|---|---|---|---|
| `ARGUS_ENV` | Required | `production` | No |
| `ARGUS_E2E_FAILURE_INJECTION_ENABLED` | Required (production safety) | `false` | No |
| `MONGODB_URI` | Required | real Atlas connection string | **Yes** |
| `MONGODB_DATABASE` | Required or defaulted | `argus` (code default) | No |
| `REDIS_URL` | Required | real managed Redis URL | **Yes** |
| `GROQ_API_KEY` | Required (at least one Groq key slot) | real key | **Yes** |
| `GROQ_API_KEY_2` | Optional fallback | real key or unset | **Yes** |
| `GROQ_API_KEY_3` | Optional fallback | real key or unset | **Yes** |
| `ARGUS_MODEL_DIAGNOSIS` / `_FALLBACK` | Optional (has code default) | `openai/gpt-oss-120b` / `qwen/qwen3.8-27b` | No |
| `ARGUS_MODEL_LIGHT` / `_FALLBACK` | Optional (has code default) | `openai/gpt-oss-20b` / `openai/gpt-oss-120b` | No |
| `ARGUS_LIVE_API_ENABLED` | Optional, default off | `false` unless you want live investigation | No |
| `ARGUS_OPERATOR_TOKEN` | Required when the live API is enabled | a long random string | **Yes** |
| `ARGUS_MAX_ACTIVE_INVESTIGATIONS` / `ARGUS_INGEST_PER_HOUR` | Optional | `2` / `10` | No |
| `ARGUS_RETRIEVAL_MODE` | Optional | `lexical` (no paid call) | No |
| `OPENAI_API_KEY` | Only for `hybrid_openai` retrieval | leave unset | **Yes** |
| `OPENAI_EMBEDDING_MODEL` | Optional (has code default) | `text-embedding-3-small` | No |
| `SEMANTIC_GROUNDING_V3_ENABLED` | Optional, experimental gate, default off | `false` | No |
| `METRICS_PROVIDER` / `LOG_PROVIDER` / `PROMETHEUS_URL` / `TESTBED_LOG_SOURCE` | Not required for this deployment | leave at code defaults (`mock`/`mock`/…) | No |

**Why both the FastAPI and ARQ processes need the same Groq/OpenAI/Mongo/
Redis configuration:** `POST /incidents/{id}/approve` runs
`InvestigationService.approve()` → `graph.invoke(Command(resume=...))`
synchronously inside the FastAPI process (`app/services/investigation.py`),
not via the job queue — that resumed graph execution can call the LLM and
the retrieval embedder exactly like the ARQ worker's initial run does. The
LangGraph Redis checkpoint saver
(`app/agent/investigation/graph.py::build_checkpointer`) is also
constructed at **import time** in both processes; since they are still two
separate OS processes (now siblings under one launcher instead of two
Render services), each independently imports this module. With this
correction they read `REDIS_URL` from the same Render service's
environment, so this specific cross-process mismatch risk is structurally
gone as long as this one service's environment variables are set once —
but `REDIS_URL` remains a hard requirement, not a soft "recommended"
setting: without it, each process still falls back independently to its
own in-memory, non-durable checkpointer, and approval resume would never
find the worker's checkpoint even though both run on the same machine.

## Secret classification

**Secret (never print, never commit):** `MONGODB_URI`, `REDIS_URL`,
`GROQ_API_KEY`, `GROQ_API_KEY_2`, `GROQ_API_KEY_3`, `OPENAI_API_KEY`.

**Not secret:** `ARGUS_ENV`, `ARGUS_E2E_FAILURE_INJECTION_ENABLED`,
`MONGODB_DATABASE`, `GROQ_PRIMARY_MODEL`, `GROQ_FALLBACK_MODEL`,
`OPENAI_EMBEDDING_MODEL`, `SEMANTIC_GROUNDING_V3_ENABLED`,
`METRICS_PROVIDER`, `LOG_PROVIDER`, `PROMETHEUS_URL`, `TESTBED_LOG_SOURCE`,
`NEXT_PUBLIC_ARGUS_API_BASE_URL` (it is, by definition, a public
client-readable URL).

**Development-only:** the local defaults baked into code — `REDIS_URL`
falling back to `redis://localhost:6379[/0]`, `PROMETHEUS_URL` falling back
to `http://localhost:9090`, `frontend`'s `DEFAULT_LOCAL_API_BASE_URL`
(`http://localhost:8000`). None of these are used if the corresponding
production variable above is set correctly.

**Test-only:** none of the variables above are test-only — the backend test
suite instead force-clears `MONGODB_URI`/`REDIS_URL` and forces
`METRICS_PROVIDER=LOG_PROVIDER=mock` itself in `backend/tests/conftest.py`,
independent of whatever `.env` an operator's shell has.

**Currently unused (found in the repo but not read by any deployed
process):** `JWT_SECRET` (present in the repo-root `.env.example` for the
Milestone-1 notebook prototype and in two evaluation scripts' redaction
allowlists only — grepped across `backend/app`, it is never read by
`app/main.py`, `app/worker.py`, or any route/service). Not included in
`backend/.env.example`; do not add it to the Render service.

**Not required for this deployment:** `SEMANTIC_GROUNDING_JUDGE_MODEL` (an
optional override read only inside `semantic_judge.py`, itself gated behind
the off-by-default `SEMANTIC_GROUNDING_V3_ENABLED`), `OPENAI_FRONTIER_MODEL`
(read only by `backend/evaluations/model_validation/providers.py`, an
offline evaluation script, not the deployed API/worker path).

## CORS decision

**Outcome A: no backend CORS required. Unchanged by this correction.**

All browser traffic, including SSE, uses same-origin Vercel Route Handlers
(`frontend/app/api/argus/*`, `frontend/app/api/health`) which make
server-to-server requests to Render (`frontend/lib/api/proxy.ts`). This was
verified by reading the source (not assumed): every browser-issued request
in this frontend targets a relative `/api/argus/*` path
(`frontend/lib/api/investigations.ts::requestJson`,
`investigationEventStreamUrl`), and `backend/app/main.py` has zero
`CORSMiddleware` registered (grepped across the whole `backend/` tree — no
match). `NEXT_PUBLIC_ARGUS_API_BASE_URL` is technically browser-readable
(it's `NEXT_PUBLIC_`-prefixed) but is only ever consulted client-side as a
boolean (`isApiBaseUrlConfigured()`); no client component uses its actual
value to construct a request. Consolidating the API and worker onto one
Render service changes nothing about this — the FastAPI process is the
only thing Render exposes publicly, exactly as before.

No CORS environment variable was added. No `CORSMiddleware` was added. No
`allow_origins=["*"]`. No broad production wildcard. Nothing about the
existing origin boundary was weakened.

This verdict is provisional on real deployed evidence: if the deployed SSE
falsification test (below) finds the Vercel proxy actually breaks the
streaming contract, re-open this decision per the "SSE fallback decision"
this milestone's spec defines — do not switch to Outcome B (direct
browser→Render CORS) preemptively or merely because the two services have
different hostnames. Not part of this correction pass.

## SSE architecture: unchanged

```
Browser EventSource
  → Vercel same-origin Route Handler
  → Render FastAPI SSE endpoint
  → Mongo durable event log
```

No SSE implementation, event contract, reconnect logic, `Last-Event-ID`
handling, or `after_sequence` handling changed in this correction pass.
Real deployed SSE remains an M11 validation item after deployment — see the
checklist below.

### SSE verification checklist (run against the real deployed URLs — not
proven by local behavior)

Through the real Vercel production URL, for a real submitted incident:

- [ ] `Content-Type: text/event-stream` on the response
- [ ] Named events (`event: <type>`, not bare `message` frames) arrive
      incrementally — not buffered until the stream closes
- [ ] `Cache-Control: no-cache` and `Connection: keep-alive` preserved
      end-to-end (see `proxySse` and `stream_investigation_events`'s
      response headers)
- [ ] `X-Accel-Buffering: no` preserved end-to-end
- [ ] Event `sequence` order is monotonic and preserved
- [ ] `Last-Event-ID` request header forwarding works (reconnect resumes
      from the right cursor)
- [ ] `?after_sequence=` query param forwarding works
- [ ] Reconnection after a transient drop resumes without lost or
      duplicated-and-unhandled events (client dedupes by `event_id`)
- [ ] `investigation.completed` closes the stream
- [ ] `investigation.failed` closes the stream
- [ ] `investigation.escalated` closes the stream

If any box fails, classify the failure exactly (Vercel buffering / Vercel
duration limit / Render buffering / proxy header loss / stream body
buffering / network disconnect / application defect / unknown) before
changing any architecture — see the SSE fallback decision in this
milestone's spec.

## Mongo checklist (existing Atlas deployment — nothing recreated here)

- [ ] `MONGODB_URI` configured on the Render Web Service
- [ ] `MONGODB_DATABASE` set (`argus` unless changed)
- [ ] Atlas Network Access permits connections from Render (Render's
      outbound IPs are not static on most plans — allow `0.0.0.0/0` with a
      real Atlas database user + strong password, i.e. rely on
      authentication, not IP allowlisting, unless a static-IP/VPC add-on is
      in use)
- [ ] `incidents` collection reachable; indexes created automatically at
      startup by `MongoIncidentRepository.ensure_indexes()` (`incident_id`
      unique, `created_at`, `status`, `service`) — created independently by
      both the FastAPI child (`app/main.py`'s lifespan) and the ARQ worker
      child (`app/worker.py::startup`), which is harmless (idempotent) now
      that both run inside the same service
- [ ] `investigation_events` collection reachable; indexes created
      automatically at startup by
      `build_mongo_investigation_event_repository(...).ensure_indexes()`
      (`(incident_id, sequence)` unique, `event_id` unique)
- [ ] `knowledge_chunks` collection reachable; standard indexes
      (`doc_id` unique, `service`, `source_type`) created automatically by
      `MongoKnowledgeRepository.ensure_indexes()`
- [ ] `knowledge_vector_index_v2` (Atlas Search vector index) exists and is
      queryable — the app attempts to auto-create it on first startup via
      `create_search_index()`, but this can fail silently (logged as a
      warning, not a startup crash) depending on the Atlas tier/plan;
      confirm in the Atlas UI under **Search** that it shows `queryable`
- [ ] `knowledge_text_index` (Atlas Search text index) exists and is
      queryable, same caveat as above

## Redis checklist (existing Redis service — nothing recreated here)

- [ ] `REDIS_URL` configured on the Render Web Service (read independently
      by both the FastAPI and ARQ children, so setting it once here covers
      both)
- [ ] FastAPI child can enqueue
      (`ArqInvestigationQueue.enqueue_investigation` via
      `POST /alerts/ingest`)
- [ ] ARQ worker child can dequeue and run `run_investigation_job`
- [ ] `RedisSaver` (LangGraph checkpoint saver,
      `app/agent/investigation/graph.py::build_checkpointer`) can read and
      write against this instance from both children
- [ ] Approval resume (`POST /incidents/{id}/approve` on the FastAPI child)
      finds and resumes the exact checkpoint the ARQ worker child wrote

## GitHub auto-deploy notes

- Document which branch each service watches (this repository's
  default/production branch is `main`) and whether auto-deploy on push is
  enabled — set this explicitly for both services (Vercel frontend, the
  single Render Web Service) rather than leaving it implicit.
- Render offers an option to wait for GitHub status checks (this repo's
  `.github/workflows/ci.yml`) before auto-deploying — enable it if available
  on the plan in use, so a red CI run on `main` cannot auto-deploy a broken
  service. This matters more now, not less: a bad deploy takes down the API
  and worker together, since they are one Render service.
- Vercel deploys every push to every branch as a Preview by default and
  promotes `main` to Production; this is expected and requires no extra
  configuration.
- No Git history is modified, no commits are made, and nothing is pushed by
  this preparation work.

## Production safety settings

- `ARGUS_ENV=production` on the Render service — required so
  `environment_explicitly_configured` is `True` and the E2E
  failure-injection allowlist (`{"development", "test", "staging"}`)
  structurally excludes `"production"` (`app/services/investigation.py`).
- `ARGUS_E2E_FAILURE_INJECTION_ENABLED=false` on the Render service.
- The E2E forced-failure sentinel string is deliberately not reproduced in
  this document, per this milestone's own instruction not to include it in
  deployment materials.

## Deployment order

1. Commit and push the accepted M11 repository changes (this document, the
   two `.env.example` files, `backend/.python-version`, the `/health`
   endpoint, `backend/scripts/run_render_service.py`) — done by the user,
   when ready; not committed by this preparation work.
2. Create one Render Web Service.
3. Configure all backend environment variables (see "Render environment
   variables" above).
4. Deploy the combined API-plus-worker service.
5. Verify logs show both FastAPI and the ARQ worker started.
6. Verify `/health` returns successfully.
7. Record the real Render public URL.
8. Set `NEXT_PUBLIC_ARGUS_API_BASE_URL` in Vercel to that URL.
9. Deploy the Vercel frontend.
10. Verify normal frontend proxy connectivity (`/`, `/incidents`, incident
    detail, `app/api/health` reporting `"live"`).
11. Submit one real investigation.
12. Prove the embedded ARQ worker dequeues and processes it.
13. Verify real deployed SSE incrementally through Vercel, against the
    checklist above.
14. Verify approval and checkpoint resume, if the scenario reaches one.
15. Verify terminal state reaches the browser and reload reconstructs
    durable history.
16. Measure deployed Lighthouse per the procedure below.
17. Produce the final M11 deployment verdict.

## Post-deployment smoke test

Through the real Vercel production URL:

- `/`, `/incidents`, `/incidents/REAL-INC-005`, `/investigate`, `/lab`,
  `/architecture`, `/engineering` all load.
- `app/api/health` reports `"live"` (proves the Render service is reachable
  from Vercel, not just that Vercel itself is up).
- Incident list loads real data.
- A new live investigation can be submitted and returns a real
  `incident_id` with `202 Accepted`.
- The embedded ARQ worker child picks up and processes the job (visible in
  the single Render service's logs and via advancing
  `investigation_events`).
- The browser receives incremental named SSE events (see the SSE
  checklist).
- If the scenario reaches a human approval gate, it appears in the UI, the
  decision reaches the backend, the same LangGraph checkpoint resumes, and
  the terminal state reaches the browser with the stream closing cleanly.
- Reloading the page reconstructs durable history from the event log
  (`after_sequence`/replay), not from in-memory client state.

## Lighthouse measurement procedure

Run Lighthouse (consistent methodology — same device/network throttling
profile every run) against the deployed production URL for: Home,
Incidents, Investigate, `REAL-INC-005`, Lab. Record Performance,
Accessibility, Best Practices, SEO for each; additionally record FCP, LCP,
TBT, CLS, Speed Index for Home. Compare against the latest accepted local
performance-pass baseline using the same methodology — do not compare
incompatible throttling methods as equivalent, and do not claim Vercel
changed performance unless the deployed numbers actually show it.

## Rollback guidance

- **Vercel**: use the dashboard's Deployments list to instantly promote a
  prior successful deployment back to Production — no rebuild required.
- **Render**: use the dashboard's Deploys tab on the Web Service to
  redeploy a prior successful commit; Render keeps deploy history.
  Because the API and worker are now one service, a rollback restores both
  processes to the same commit atomically — there is no longer a way for
  them to end up on mismatched versions of the investigation graph/event
  schema, which was a real risk in the prior two-service preparation.
- No infrastructure (Atlas, Redis) is destroyed or recreated by any
  rollback above.

## Operational limitation: health check vs. worker supervision

Render's HTTP health check (`GET /health`) only proves the FastAPI process
is responding — it says nothing about the ARQ worker child by itself. The
combined launcher (`backend/scripts/run_render_service.py`) is what
actually covers the worker: if the ARQ child exits unexpectedly, the
launcher terminates the FastAPI child too and exits nonzero, which turns a
silent worker death into a visible whole-service crash that Render
restarts. Without the launcher, a dead worker behind a live `/health`
response would leave submitted investigations queued forever with no
externally visible signal — this is precisely the failure mode a bare
`cmd1 & cmd2` shell launcher would not catch.

A residual gap the launcher does not attempt to close: if Render sends
`SIGKILL` to the launcher itself (e.g. after its own shutdown grace period
elapses), the two children could be orphaned, since a killed process cannot
run cleanup code. The launcher's `SIGTERM`/`SIGINT` handling covers Render's
normal restart/redeploy signal; `SIGKILL` orphaning is an inherent OS
limitation, not something addressed by this correction, and is not expected
to occur under Render's default graceful-shutdown behavior.

## Known limitations (carried, not reopened by this milestone)

- Long-evidence virtualization has not been stress-tested at scale.
- The Evidence Graph contains a known forced-reflow candidate.
- Viewport-gated hydration was not implemented.
- Real deployed SSE remains unproven until actual deployment validation
  runs (see "Deployment status" below).
- Reverse-proxy buffering and timeout behavior remain unverified until
  deployment.

## Deployment status

**Repository preparation: complete.** `frontend/.env.example`,
`backend/.env.example`, `backend/.python-version`, the `/health` endpoint,
the combined launcher (`backend/scripts/run_render_service.py`) with its
focused supervision tests, and this document are ready.

**Deployment itself has NOT occurred.** No Vercel project or Render Web
Service has been created through this session. Deployed SSE has **not**
been verified — it cannot be, until real URLs exist. M11 does not close on
repository preparation alone; see this milestone's closing criteria
(Vercel and the single Render service actually deployed, the embedded
worker processes a real investigation, SSE delivers incrementally through
the real deployed path, approval/checkpoint resume works where reached,
terminal state reaches the browser, reload reconstructs durable state,
deployed Lighthouse results are recorded, remaining limitations
documented).

Suggested commit message once these changes are reviewed and accepted:

```
Prepare single-service Render deployment for ARGUS
```
