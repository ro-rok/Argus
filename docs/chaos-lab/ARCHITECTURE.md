# Architecture

Argus investigates incidents in a small microservice system and then makes the
investigation inspectable: what was asked, what came back, and whether each claim
follows from it.

## The two paths

```mermaid
flowchart LR
  subgraph public["Public site (static, no model calls)"]
    B[Browser] --> F[Next.js]
    F --> P[(public/experiments)]
    B --> S[Simulator in the browser]
  end
  subgraph operator["Operator only (closed by default)"]
    F2[Next.js /api/argus proxy] -->|Bearer token| A[FastAPI]
    A --> Q[(Redis / ARQ)] --> W[Worker: LangGraph]
    W --> M[(MongoDB)]
    W --> G[Groq]
  end
  subgraph lab["Run locally or in CI"]
    T[Docker testbed] --> C[capture] --> E[(experiments/)]
    E --> D[diagnose] --> E
    D --> G
    E --> J[judge] --> O[OpenAI]
  end
  E -->|sync:experiments| P
```

Recorded exploration needs no backend, database or key. That is what a visitor sees.

## Experiment bundle: `ARGUS_EXPERIMENT_V1`

A directory. `manifest.json` lists every other file with its SHA-256 and size.

| File | Read by the agent | Contents |
|---|---|---|
| `alert.json` | yes | incident id, service, alert text, symptoms, `fired_at`, `observed_until` |
| `logs.jsonl` | yes | request and dependency-call records, allowlisted fields only |
| `metrics.json` | yes | per-service and per-dependency series on a fixed step |
| `deploys.json` | yes | deploy history |
| `events.json` | **never** | injection, signal, removal, recovery, cleanup |
| `ground_truth.json` | **never** | injected fault and expected components |
| `diagnoses/<id>/` | n/a | hypothesis, evidence, trace, audit, evaluation, judge output |

`origin` is one of `recorded_real`, `recorded_real_legacy` (rebuilt from an older
investigation record, so it has no raw telemetry) and `simulated`.

The loader (`backend/argus_lab/bundle.py`) opens only the four agent-readable
files, keeps only allowlisted fields, rejects symlinks, paths that resolve outside
the bundle, unsafe identifiers, oversized files and digest mismatches. The split
is enforced by the loader, not by trusting whoever wrote the bundle.

## Replay

`backend/argus_lab/replay.py` implements the metrics, logs and deploy providers
over a bundle, installed for one run through a `ContextVar`
(`app/agent/investigation/run_context.py`), so concurrent runs cannot see each
other's data.

- The same query on the same bundle always returns the same result.
- Nothing after `observed_until` exists.
- A baseline comes only from telemetry before the queried window. If the window
  covers the whole capture there is no baseline, and the audit says so.
- There is no postmortem or recovery data in the view.

## Simulator (`argus-sim-1`)

`frontend/lib/experiments/simulate.ts` simulates each request of the four-service
chain once. Log lines and metric series are both derived from those requests, so
they cannot disagree, and a search cannot produce a match that was not generated.
It is seeded (mulberry32): the same configuration produces the same bytes. It
runs in the browser and, unchanged, under Node
(`frontend/scripts/generate-sim-bundles.mjs`). Everything it produces is labelled
`SIMULATED: generated telemetry`.

Scenarios: dependency failure, network latency, CPU saturation, and a healthy
false positive. It models these four shapes. It does not model queues, retries,
connection pools, garbage collection or partial network loss.

## Investigation

```mermaid
flowchart TD
  triage --> retrieve[retrieve runbooks, BM25] --> plan --> gather[gather evidence]
  gather --> hypothesis[structured causal hypothesis] --> verify[validate evidence]
  verify -->|insufficient, under 3 rounds| gather
  verify --> confidence --> action[decide action] --> approval[human approval, simulated]
  approval --> postmortem
```

Tools: `query_metrics`, `search_logs`, `list_recent_deploys`. `gpt-oss` returns
one tool call per reply, so within a round it is asked again, up to four calls;
a reply that only repeats earlier calls ends the round.

## Debugger

`backend/argus_lab/audit.py` (`ARGUS_CLAIM_AUDIT_V1`) gives each claim one verdict
using only what can be decided without judgement:

| Verdict | Meaning |
|---|---|
| Supported | cited observations show the named component misbehaving |
| Unsupported | cited items are empty, failed or runbook text, or show nothing wrong |
| Contradicted | a short-window reading says the opposite |
| Insufficient evidence | nothing citable either way |
| Needs semantic judgment | wording the rules cannot decide, such as a mechanism |

It never declares a mechanism correct. An optional semantic judge (`judge.py`,
or the visitor's own key in the browser) covers the last row and is shown beside
the deterministic verdict, never in place of it.

The evaluation logic exists once, in Python. The browser renders stored audits
and does not reimplement them, so a simulation generated in the browser is
audited only after `unpack` and `diagnose` are run locally.

## Where things live

| Path | Role |
|---|---|
| `backend/app/` | API, worker, agent graph, providers |
| `backend/argus_lab/` | bundles, replay, capture, diagnose, audit, judge |
| `backend/app/providers/llm/routing.py` | model registry, limits, spend ledger |
| `backend/app/api/access.py` | who may use the live API |
| `testbed/`, `backend/chaos/` | the four services and the fault controller |
| `frontend/components/experiments/` | library, playback, debugger, Chaos Lab |
| `experiments/` | the bundles; `frontend/public/experiments/` is their published copy |
