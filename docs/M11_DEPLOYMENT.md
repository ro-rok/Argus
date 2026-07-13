# M11: GitHub-Connected Deployment to Vercel and Render

Deployment is performed by connecting this GitHub repository directly
through the Vercel and Render **dashboards**. No CLI deploys, no platform
APIs, no `vercel.json`/`render.yaml`/Dockerfiles were added — Vercel
auto-detects the Next.js app and Render's dashboard forms collect the few
commands this document specifies.

This document is written to be followed step by step while clicking through
the dashboards. It does not claim any deployment has happened — see
"Deployment status" at the bottom, which must be updated honestly as each
real step completes.

## Architecture

```
GitHub repository
  ├─▶ Vercel  ── Next.js frontend (frontend/)
  ├─▶ Render  ── FastAPI web service (backend/, `app.main:app`)
  └─▶ Render  ── ARQ background worker (backend/, `app.worker.WorkerSettings`)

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
constructs a cross-origin request to Render. See "CORS decision" below.

## Prerequisites

- A Vercel account and a Render account, created by the user (not by this
  assistant) through their respective websites.
- The GitHub repository accessible to both Vercel and Render (via their
  standard GitHub App installation flow in each dashboard).
- An existing MongoDB Atlas cluster, connection string in hand.
- An existing Redis instance (managed, reachable from Render — e.g. Render
  Key Value, Upstash, or another managed Redis), connection string in hand.
- A Groq API key (console.groq.com) and an OpenAI API key (platform.openai.com).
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

## Render API dashboard configuration (FastAPI web service)

Service type: **Web Service**, repository root subdirectory `backend`.

1. Render dashboard → **New → Web Service**.
2. Connect the same ARGUS GitHub repository.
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
   Directory setting for the Build Command field on Render.)
6. **Start Command**:
   ```
   uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```
   (Runs relative to the Root Directory, so `app.main:app` resolves inside
   `backend/`.) `app/main.py` binds no hardcoded port anywhere in the
   repository — `$PORT` is Render's injected environment variable and is
   required.
7. **Health Check Path**: `/health`. This is a new, minimal endpoint added
   in `backend/app/main.py` for this milestone (`{"status": "ok"}`,
   process-liveness only — it does not probe Mongo/Redis/Groq/OpenAI, so it
   never claims an external dependency is healthy). The previously-existing
   `GET /incidents/__argus_health_probe__` probe (used by the frontend's own
   `app/api/health/route.ts`) intentionally returns 404 for its "the process
   answered" semantics, which is honest for the frontend's purposes but
   would **fail** Render's own health check (Render requires a 2xx/3xx
   response) — hence the new dedicated `/health` route instead of reusing it.
8. **Environment Variables**: add every variable listed below under "Render
   API environment variables" (see also "Secret classification").
9. Deploy, then check the **Logs** tab for a clean startup (Mongo/Redis
   connection, index creation) with no exceptions.
10. Record the real Render-assigned API URL (e.g.
    `https://argus-api-xxxx.onrender.com`).

## Render worker dashboard configuration (ARQ background worker)

Service type: **Background Worker**, repository root subdirectory `backend`.
Required — ARGUS cannot run real live investigations from the API service
alone. `POST /alerts/ingest` only enqueues a job
(`app/services/jobs.py::ArqInvestigationQueue.enqueue_investigation`); the
LangGraph investigation itself (`run_investigation_job` in
`app/worker.py`) only executes inside a process running
`WorkerSettings` via `arq`.

1. Render dashboard → **New → Background Worker**.
2. Connect the same ARGUS GitHub repository.
3. **Root Directory**: `backend`.
4. **Language/Runtime**: Python 3, same `.python-version` pin as the API
   service.
5. **Build Command**: identical to the API service —
   ```
   pip install -r requirements.txt -r backend/requirements.txt
   ```
6. **Start Command**:
   ```
   arq app.worker.WorkerSettings
   ```
7. **Environment Variables**: the worker needs the **same**
   `MONGODB_URI`/`MONGODB_DATABASE`/`REDIS_URL`/Groq/OpenAI configuration as
   the API service (see below) — copy them, do not diverge. Background
   Workers have no public URL and no health-check path field on Render; do
   not add one.
8. Deploy, then check the **Logs** tab for `arq` startup confirming Redis
   connectivity and job polling, with no exceptions.

Do not give the frontend (Vercel) any of the worker's or API's Mongo,
Redis, Groq, or OpenAI credentials — the frontend's only backend-facing
variable is `NEXT_PUBLIC_ARGUS_API_BASE_URL`, which is not a secret.

## Frontend environment variables (Vercel)

| Variable | Required | Value | Secret |
|---|---|---|---|
| `NEXT_PUBLIC_ARGUS_API_BASE_URL` | Yes | The real Render API service URL (Step 10 of the Render API section above), e.g. `https://argus-api-xxxx.onrender.com` — no trailing slash | No |

Read in `frontend/lib/env/client.ts`. Consumed **server-side** by the Route
Handler proxies under `app/api/argus/*` and `app/api/health` (to build the
upstream `fetch()`/`EventSource`-source URL), and **client-side** only as a
boolean via `isApiBaseUrlConfigured()` — the raw value itself is never used
in browser-issued requests. See the CORS decision below for why this
remains safe with no backend CORS middleware.

## Render API environment variables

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
| `GROQ_PRIMARY_MODEL` | Optional (has code default) | `llama-3.3-70b-versatile` | No |
| `GROQ_FALLBACK_MODEL` | Optional (has code default) | `openai/gpt-oss-120b` | No |
| `OPENAI_API_KEY` | Required — the real investigation graph always calls `OpenAIEmbeddings` for retrieval (`app/agent/investigation/retrieval.py`), on both the worker's investigation run and the API's own approval-resume path | real key | **Yes** |
| `OPENAI_EMBEDDING_MODEL` | Optional (has code default) | `text-embedding-3-small` | No |
| `SEMANTIC_GROUNDING_V3_ENABLED` | Optional, experimental gate, default off | `false` | No |
| `METRICS_PROVIDER` / `LOG_PROVIDER` / `PROMETHEUS_URL` / `TESTBED_LOG_SOURCE` | Not required for this deployment | leave at code defaults (`mock`/`mock`/…) | No |

**Why the API service also needs Groq/OpenAI/Mongo/Redis, not just the
worker:** `POST /incidents/{id}/approve` runs
`InvestigationService.approve()` → `graph.invoke(Command(resume=...))`
synchronously inside the API process (`app/services/investigation.py`), not
via the job queue. That resumed graph execution can call the LLM and the
retrieval embedder exactly like the worker's initial run does. The
LangGraph Redis checkpoint saver (`app/agent/investigation/graph.py::build_checkpointer`)
is also constructed at **import time** in both processes — if `REDIS_URL`
is missing, each process silently falls back to its own separate
in-memory, non-durable checkpointer, and approval resume would then never
find the worker's checkpoint. `REDIS_URL` must be set and identical across
both Render services from first deploy — this is not a soft "recommended"
setting.

## Render worker environment variables

Identical set to the Render API service above (`MONGODB_URI`,
`MONGODB_DATABASE`, `REDIS_URL`, Groq keys/models, `OPENAI_API_KEY`,
`OPENAI_EMBEDDING_MODEL`, `ARGUS_ENV=production`,
`ARGUS_E2E_FAILURE_INJECTION_ENABLED=false`). Do not let the two services'
values diverge — `app/worker.py::startup()` and `app/main.py`'s lifespan
build independent Mongo/checkpoint connections that must agree on database
and Redis instance for the durable event log and approval-resume
checkpoint to be shared correctly.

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
`backend/.env.example`; do not add it to either Render service.

**Not required for this deployment:** `SEMANTIC_GROUNDING_JUDGE_MODEL` (an
optional override read only inside `semantic_judge.py`, itself gated behind
the off-by-default `SEMANTIC_GROUNDING_V3_ENABLED`), `OPENAI_FRONTIER_MODEL`
(read only by `backend/evaluations/model_validation/providers.py`, an
offline evaluation script, not the deployed API/worker path).

## CORS decision

**Outcome A: no backend CORS required.**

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
value to construct a request.

No CORS environment variable was added. No `CORSMiddleware` was added. No
`allow_origins=["*"]`. No broad production wildcard. Nothing about the
existing origin boundary was weakened.

This verdict is provisional on real deployed evidence: if Phase 15's
deployed SSE falsification test (below) finds the Vercel proxy actually
breaks the streaming contract, re-open this decision per the "SSE fallback
decision" this milestone's spec defines — do not switch to Outcome B
(direct browser→Render CORS) preemptively or merely because the two
services have different hostnames.

## SSE verification checklist (run against the real deployed URLs — not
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

- [ ] `MONGODB_URI` configured in the Render API service
- [ ] `MONGODB_URI` configured in the Render worker service (same value)
- [ ] `MONGODB_DATABASE` matches on both services (`argus` unless changed)
- [ ] Atlas Network Access permits connections from Render (Render's
      outbound IPs are not static on most plans — allow `0.0.0.0/0` with a
      real Atlas database user + strong password, i.e. rely on
      authentication, not IP allowlisting, unless a static-IP/VPC add-on is
      in use)
- [ ] `incidents` collection reachable; indexes created automatically at
      startup by `MongoIncidentRepository.ensure_indexes()` (`incident_id`
      unique, `created_at`, `status`, `service`)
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

- [ ] `REDIS_URL` configured in the Render API service
- [ ] `REDIS_URL` configured in the Render worker service (**same
      instance** — not just the same connection string format)
- [ ] API can enqueue (`ArqInvestigationQueue.enqueue_investigation` via
      `POST /alerts/ingest`)
- [ ] Worker can dequeue and run `run_investigation_job`
- [ ] `RedisSaver` (LangGraph checkpoint saver,
      `app/agent/investigation/graph.py::build_checkpointer`) can read and
      write against this same instance from both processes
- [ ] Approval resume (`POST /incidents/{id}/approve` on the API) finds and
      resumes the exact checkpoint the worker wrote — this only works if
      both services share one Redis instance, per the note in "Render API
      environment variables" above

## GitHub auto-deploy notes

- Document, per dashboard, which branch each service watches (this
  repository's default/production branch is `main`) and whether auto-deploy
  on push is enabled — set this explicitly for all three services (Vercel
  frontend, Render API, Render worker) rather than leaving it implicit.
- Render offers an option to wait for GitHub status checks (this repo's
  `.github/workflows/ci.yml`) before auto-deploying — enable it if available
  on the plan in use, so a red CI run on `main` cannot auto-deploy a broken
  API/worker.
- Vercel deploys every push to every branch as a Preview by default and
  promotes `main` to Production; this is expected and requires no extra
  configuration.
- No Git history is modified, no commits are made, and nothing is pushed by
  this preparation work.

## Production safety settings

- `ARGUS_ENV=production` on both Render services — required so
  `environment_explicitly_configured` is `True` and the E2E
  failure-injection allowlist (`{"development", "test", "staging"}`)
  structurally excludes `"production"` (`app/services/investigation.py`).
- `ARGUS_E2E_FAILURE_INJECTION_ENABLED=false` on both Render services.
- The E2E forced-failure sentinel string is deliberately not reproduced in
  this document, per this milestone's own instruction not to include it in
  deployment materials.

## Deployment order

1. Prepare and commit the accepted M11 repository changes (this document,
   the two `.env.example` files, `backend/.python-version`, the `/health`
   endpoint) — done by the user, when ready; not committed by this
   preparation work.
2. Deploy the Render FastAPI API service.
3. Deploy the Render ARQ worker service.
4. Verify both services' startup logs (Mongo connection + index creation,
   Redis/ARQ connection, no exceptions).
5. Record the real Render API URL.
6. Configure Vercel's `NEXT_PUBLIC_ARGUS_API_BASE_URL` to that real URL.
7. Deploy the Vercel frontend.
8. Record the real Vercel production URL.
9. Verify normal frontend proxy calls (`/`, `/incidents`, incident detail).
10. Verify real deployed SSE against the checklist above.
11. Run one deployed live success flow (submit an alert, watch it complete).
12. Run one deployed failure/terminal-path check only if safely justified
    (never using the E2E sentinel in production).
13. Measure deployed Lighthouse per the procedure below.
14. Produce the final M11 deployment verdict.

## Post-deployment smoke test

Through the real Vercel production URL:

- `/`, `/incidents`, `/incidents/REAL-INC-005`, `/investigate`, `/lab`,
  `/architecture`, `/engineering` all load.
- `app/api/health` reports `"live"` (proves the Render API is reachable
  from Vercel, not just that Vercel itself is up).
- Incident list loads real data.
- A new live investigation can be submitted and returns a real
  `incident_id` with `202 Accepted`.
- The worker picks up and processes the job (visible in Render worker
  logs and via advancing `investigation_events`).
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
- **Render**: use the dashboard's Deploys tab on each service (API, worker)
  to redeploy a prior successful commit; Render keeps deploy history per
  service.
- Because the API and worker share Mongo/Redis state, prefer rolling back
  both Render services together rather than leaving them on mismatched
  versions of the investigation graph/event schema.
- No infrastructure (Atlas, Redis) is destroyed or recreated by any
  rollback above.

## Known limitations (carried, not reopened by this milestone)

- Long-evidence virtualization has not been stress-tested at scale.
- The Evidence Graph contains a known forced-reflow candidate.
- Viewport-gated hydration was not implemented.
- Real deployed SSE remains unproven until actual deployment validation
  runs (see "Deployment status" below).

## Deployment status

**Repository preparation: complete.** `frontend/.env.example`,
`backend/.env.example`, `backend/.python-version`, the new `/health`
endpoint and its focused test, and this document are ready.

**Deployment itself has NOT occurred.** No Vercel project, Render API
service, or Render worker service has been created through this session.
Deployed SSE has **not** been verified — it cannot be, until real URLs
exist. M11 does not close on repository preparation alone; see this
milestone's closing criteria (Vercel/Render actually deployed, worker
processes a real investigation, SSE delivers incrementally through the
real deployed path, approval/checkpoint resume works where reached,
terminal state reaches the browser, reload reconstructs durable state,
deployed Lighthouse results are recorded, remaining limitations
documented).

Suggested commit message once these changes are reviewed and accepted:

```
Prepare ARGUS for Vercel and Render deployment
```
