# Running experiments

## The testbed

`gateway` calls `product-catalog-service` and `checkout-service`; checkout calls
`payment-service`. Docker Compose runs them with Prometheus and a load generator.
See `testbed/README.md`.

| Scenario | Fault | Alert service | How it is injected |
|---|---|---|---|
| `chaos-001` | `payment-service` stops | checkout | SIGKILL on the container |
| `chaos-002` | 9 s delay on `POST /charge` | checkout | `tc netem`; needs `sch_netem` |
| `chaos-003` | CPU pressure on the catalog | product-catalog | bounded `stress-ng` |

## One capture

`python -m argus_lab capture` runs: start the testbed, warm up, inject, wait for
the expected signals in Prometheus, record the alert, remove the fault, wait for
recovery, export, tear down and check that nothing is left. Each step is written
to `events.json`. A capture whose signal or recovery was not observed says so in
`manifest.outcome` and is not presented as complete.

On your machine (Docker required):

```bash
cd backend && ../.venv/bin/python -m argus_lab capture chaos-001 ../captured --diagnostics ../diagnostics
```

On GitHub Actions: `.github/workflows/chaos-capture.yml` runs on pushes to
`dev/**` that change capture code, or from the Actions tab. It has read-only
permissions, no secrets, pinned actions, a 25 minute timeout, and calls no model.

Then verify a downloaded bundle before trusting it:

```bash
cd backend && ../.venv/bin/python -m argus_lab verify ../captured/*
```

## Observed results

Three captures from GitHub run `51436900302`, committed under `experiments/`:

| Bundle | Scenario | Outcome | Recovery observed after | Total | Log lines |
|---|---|---|---|---|---|
| `exp-20261223-4100811c` | chaos-001 | complete | 181 s | 480 s | 3457 |
| `exp-20261223-a68d857c` | chaos-002 | complete | 105 s | 450 s | 2405 |
| `exp-20261223-7541bd61` | chaos-003 | complete | 60 s | 328 s | 2701 |

These are single runs. They show each fault can be injected, observed, removed
and recovered from once, not that recovery times are stable. The earlier 150 s
recovery timeout would have failed chaos-001.

An earlier chaos-003 capture was discarded: its alert text said "without CPU
pressure", which gave the agent the answer. Capture now strips calibration notes
from alert text and a test enforces it.

## Diagnosing a bundle (paid)

```bash
export ARGUS_SPEND_LEDGER="$PWD/backend/evaluations/spend/ledger.jsonl"
```

```bash
cd backend && ../.venv/bin/python -m argus_lab diagnose ../experiments/<bundle> <run-id>
```

`judge <bundle> <run-id>` writes the requests; adding `--run` sends them to
OpenAI. Both stop before `ARGUS_BUDGET_USD` (default 1.50) would be exceeded. A
run id is never overwritten.

## From the Chaos Lab

Export the JSON from the page, then `python -m argus_lab unpack <export> <out>`
and `diagnose` it as above.

## Safety

The controller acts only on the testbed's own containers. Nothing public can
reach Docker, a shell or a container: the site has no endpoint for it.
