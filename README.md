# Argus

An incident-investigation agent, and the tools to check whether it was right.

Argus takes an alert from a small microservice system, investigates it with
metrics, logs, deploy history and runbooks, and either names a cause or says why
it cannot. Every run can then be taken apart: what was asked, what came back,
which claims the evidence supports, and what had really been broken.

![Scrolling the ARGUS homepage: the answer to one recorded run, then the evidence it cites, then all 22 steps](docs/screenshots/homepage.gif)

## What it does

- **Evidence-gated conclusions.** Each investigation ends as one of: confirmed
  cause, plausible hypothesis, insufficient evidence, contradictory evidence, or
  no fault established.
- **Checks in code, not only in prompts.** A cause is not confirmed on the
  strength of an empty search, a failed tool call, an unrelated runbook or a
  stray log line.
- **Dependency-aware.** It can follow a failure from the service that alerted to
  the one that caused it.
- **Human approval.** A remediation is offered only for a confirmed cause, waits
  for a person, and is simulated.
- **A debugger.** Claim-by-claim verdicts, tool inputs and outputs, timeline,
  cost, run comparison, and ground truth on request.
- **Chaos Lab.** Browser simulations of dependency failure, network latency, CPU
  saturation and a false positive.

Exploring the recorded experiments needs no backend, database or API key.

```mermaid
flowchart LR
  T[Docker testbed + faults] --> B[(Experiment bundles)]
  S[Seeded simulator] --> B
  B --> R[Replay providers] --> A[LangGraph agent] --> G[Evidence gate]
  G --> D[Claim audit] --> U[Debugger UI]
  B --> U
```

## Screenshots

**Every claim checked against its evidence.** A recorded run in the debugger,
with supported and unsupported claims side by side.

![Claims from a recorded investigation, each marked supported or unsupported](docs/screenshots/investigation.png)

**Five recorded incidents, step by step.**

![Five incidents as rows of steps, from detection to outcome](docs/screenshots/incidents.png)

**Architecture you can inspect.**

![The architecture page: the investigation flow beside the system's components](docs/screenshots/architecture.png)

## Results

Eight held-out simulated cases, same model (`gpt-6-luna`), same scorer:

| | Earlier design | Evidence-gated |
|---|---|---|
| Right root service (of 6 fault cases) | 0 | 5 |
| Healthy systems blamed (of 2) | 2 | 0 |
| Confident and wrong (of 8) | 6 | 0 |

Read this with care: the cases are simulated, each ran once, and the author of
the fix also wrote them. A later pass on eight new cases showed no further gain
in accuracy. Naming the exact failure mechanism is still the weakest part.

Full numbers and failures:
[evaluation report](docs/reliability-upgrade/EVALUATION_REPORT.md).

## Stack

Python, FastAPI, LangGraph, MongoDB, Redis (ARQ), Next.js, TypeScript. Models run
on Groq; OpenAI models are optional and used for local evaluation.

## Run the site

Node 22+ and pnpm.

```bash
cd frontend && pnpm install && pnpm dev
```

Open `http://localhost:3000`.

## Develop

Python 3.13 and [uv](https://docs.astral.sh/uv/). Run these from the repository
root.

```bash
uv venv && uv pip install -r requirements-dev.txt
```

```bash
.venv/bin/python -m pytest backend/tests -q
```

```bash
cd frontend && pnpm typecheck && pnpm lint && pnpm test && pnpm test:e2e
```

## Run a live investigation

Copy `.env.example` to `.env`. Add a Groq key, MongoDB and Redis, then set
`ARGUS_LIVE_API_ENABLED=true` and `ARGUS_OPERATOR_TOKEN`. Requests send
`Authorization: Bearer <token>`.

```bash
docker compose up -d
```

```bash
cd backend && ../.venv/bin/uvicorn app.main:app --reload
```

```bash
cd backend && ../.venv/bin/arq app.worker.WorkerSettings
```

The live API is closed unless enabled.

## Deploy

**Frontend:** deploy `frontend/` and set `NEXT_PUBLIC_ARGUS_SHOWCASE=true` for a
public site with only the homepage, experiments, Chaos Lab and architecture page.

**API:** from `backend/`, with `MONGODB_URI` set:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Without Redis the API starts but cannot take new investigations; leave
`REDIS_URL` unset. With Redis, `python scripts/run_render_service.py` runs the
API and the worker together.

## Documentation

| | |
|---|---|
| [Architecture](docs/chaos-lab/ARCHITECTURE.md) | bundles, replay, simulator, agent, debugger |
| [Experiment guide](docs/chaos-lab/CHAOS_EXPERIMENT_GUIDE.md) | capturing and diagnosing |
| [Evaluation](docs/reliability-upgrade/EVALUATION_REPORT.md) | results and what they cannot show |
| [Live check](docs/reliability-upgrade/LIVE_CHECK.md) | a run stored in MongoDB |
| [Testing](docs/reliability-upgrade/TEST_REPORT.md) | what was run |
| [Security](docs/reliability-upgrade/SECURITY_AUDIT.md) | scans, access control, open items |
| [Known limitations](docs/reliability-upgrade/KNOWN_LIMITATIONS.md) | what does not work yet |

The original design is in [docs/design-doc.md](docs/design-doc.md) and the
prototype notebooks are in `notebooks/`.

MIT licence.
