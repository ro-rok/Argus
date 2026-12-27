# Argus

An incident-investigation agent, and the tools to check whether it was right.

Argus watches a small microservice system, investigates an alert with metrics,
logs and deploy history, and proposes a cause. Every run can then be taken apart:
what was asked, what came back, which claims the evidence actually supports, and
what had really been broken.

**The honest headline:** the agent often names the right service without evidence
that shows it, and it blamed a service when nothing was wrong. The debugger makes
both visible. See
[the evaluation report](docs/chaos-lab/EVALUATION_REPORT.md).

## What is here

- **Experiments**: three real fault captures from a Docker testbed, four seeded
  simulations and five earlier investigations, each with its evidence.
- **Debugger**: claim-by-claim verdicts, tool inputs and outputs, empty and failed
  queries, execution timeline, model and cost, run comparison, ground truth on request.
- **Chaos Lab**: a deterministic browser simulation of dependency failure, network
  latency, CPU saturation and a false positive.
- **Agent**: LangGraph over FastAPI and a Redis queue, with human approval before
  a (simulated) remediation.

Exploring experiments needs no backend, database or API key.

```mermaid
flowchart LR
  T[Docker testbed + faults] --> B[(experiment bundles)]
  S[Seeded simulator] --> B
  B --> R[Replay providers] --> A[LangGraph agent] --> H[hypothesis + evidence]
  H --> D[Claim audit] --> U[Debugger UI]
  B --> U
```

## Run the site

Node 22+ and pnpm.

```bash
cd frontend && pnpm install && pnpm dev
```

Open `http://localhost:3000/experiments`.

## Using it

1. Pick an experiment. Play the telemetry and read the logs.
2. Open **Investigation**. Select cited evidence to see exactly what it returned.
3. Read the verdicts, then **Reveal ground truth**.
4. **Compare runs** puts two investigations of the same incident side by side.
5. In **Chaos**, configure a fault, generate telemetry and export it to run the
   agent on it locally.

## Develop

Python 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv venv && uv pip install -r requirements.txt -r backend/requirements.txt
```

```bash
.venv/bin/python -m pytest backend/tests -q
```

Tests run offline, with no keys.

```bash
cd frontend && pnpm typecheck && pnpm lint && pnpm test && pnpm test:e2e
```

For live investigation, copy `.env.example` to `.env`, add a Groq key, MongoDB
and Redis, set `ARGUS_LIVE_API_ENABLED=true`, then:

```bash
docker compose up -d
```

```bash
cd backend && ../.venv/bin/uvicorn app.main:app --reload
```

```bash
cd backend && ../.venv/bin/arq app.worker.WorkerSettings
```

The live API is closed unless enabled. Do not expose it without an operator token.

## Documentation

| | |
|---|---|
| [Architecture](docs/chaos-lab/ARCHITECTURE.md) | bundles, replay, simulator, agent, debugger |
| [Experiment guide](docs/chaos-lab/CHAOS_EXPERIMENT_GUIDE.md) | capturing and diagnosing |
| [Models and cost](docs/chaos-lab/MODEL_CONFIGURATION.md) | routing, limits, own key |
| [Evaluation](docs/chaos-lab/EVALUATION_REPORT.md) | results and what they cannot show |
| [Testing](docs/chaos-lab/TEST_REPORT.md) | what was run |
| [Security](docs/chaos-lab/SECURITY_AUDIT.md) | scans, access control, open items |
| [Deployment](docs/chaos-lab/DEPLOYMENT_GUIDE.md) | hosting and cost |
| [Known limitations](docs/chaos-lab/KNOWN_LIMITATIONS.md) | what does not work yet |

The original design is in [docs/design-doc.md](docs/design-doc.md) and the
prototype notebooks are in `notebooks/`.

MIT licence.
