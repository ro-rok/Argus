# Evaluation report: ARGUS_HELDOUT_V1

2026-12-26. Protocol, cases and scorer were committed (`23a11f0`) before the
diagnosis was changed. Scores: `backend/evaluations/heldout/results/scores.json`.
Deviations: `backend/evaluations/heldout/ERRATA.md`.

## Set-up

- 8 cases, all **simulated**: 6 with a fault (one of them with logs and metrics
  withheld, so it cannot be answered) and 2 healthy.
- **A** is the earlier investigation, **B** the evidence-gated one. Same bundles,
  same scorer. B also has two baseline-comparison tools, so A against B measures
  the whole design.
- Rows compare designs when the model is the same, and models when the design is.

## Results

| | A, Luna | A, Terra | B, Luna | B, Terra | B, gpt-oss-120b |
|---|---|---|---|---|---|
| Right root service | 0/6 | 0/6 | **5/6** | 4/6 | 4/6 |
| Right symptom service | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| Right mechanism (frozen rule) | 0/6 | 0/6 | 3/6 | 2/6 | 3/6 |
| Right, with supporting evidence | 0/6 | 0/6 | 5/6 | 4/6 | 3/6 |
| Healthy cases blamed | 2/2 | 0/2 | 0/2 | 0/2 | 1/2 |
| Abstained when it should | 0/3 | 3/3 | 3/3 | 3/3 | 2/3 |
| Abstained when it should not | 2/5 | 5/5 | 0/5 | 1/5 | 1/5 |
| Confident and wrong | 6/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| Unsupported claims (rules) | 6/30 | 0/0 | 0/27 | 0/24 | 0/27 |
| Causal claims the judge accepted | 7/14 | none to judge | 11/13 | not judged | not judged |
| Tool calls completed | 33/47 | 36/45 | 55/55 | 56/56 | 83/83 |
| Model calls | 81 | 81 | 30 | 30 | 49 |
| Tokens (in + out) | 147,562 | 140,543 | 59,883 | 58,538 | 135,519 |
| Estimated cost | $0.0317 | $0.2558 | $0.0103 | $0.0959 | $0.0543 |
| Mean seconds per case | 41 | 73 | 13 | 22 | 155 |

The gpt-oss time includes waiting for the free tier's token limit. Every run
retrieved runbook text. Costs are list-price estimates, not bills.

The "of 6" rows include the unanswerable case, where abstaining is correct: B on
Luna named the right service on all 5 answerable faults.

## Configuration A on gpt-oss-120b

Four cases were attempted and one finished (heldout-01: right service, 27 model
calls, 16 minutes). The other three never produced a run: one request was larger
than the free tier's 8,000 tokens a minute (HTTP 413), and two exceeded the
10-minute rate-limit wait. They are kept in `results/failures.jsonl` and were not
retried. One run is too little to compare with B on this model.

The record there has the account's organisation id replaced by `org_[redacted]`.

## Luna against Terra

- On B they agreed on every case but one. On the CPU case Luna gave a hedged,
  correct service; Terra abstained.
- Terra cost about nine times as much and was not better here.
- On A, the stronger model stopped being wrong by giving no answer: it wrote
  "Undetermined" (once, a two-service path, which the frozen rule counts as no
  answer). A larger model alone did not fix the earlier design.

## Repeats

Three B cases were run twice with Luna (heldout-02, -04, -08). Each gave the same
outcome status and service both times. Mechanism wording differed.

## What still goes wrong

- **Mechanism.** The weakest measure. Some misses are the scorer's (four correct
  wordings it does not match, `ERRATA.md`). Real misses: on the CPU case no model
  identified CPU saturation from latency alone.
- **gpt-oss-120b** blamed a healthy service once (as a hypothesis, not confirmed),
  abstained on an answerable latency case as contradictory, and named the wrong
  service, hedged, on the unanswerable case. None could trigger remediation.

## How much to believe this

- Eight cases from one simulator, one run each. These are observations, not rates.
- The same author built the cases and the fix. Freezing the set stops tuning to
  the cases; it does not remove that shared view of what a fault looks like.
- The judge (`gpt-6.1-terra`, escalating to `gpt-6.2-sol`) is from the same vendor
  as Luna. Its column is weaker evidence than the deterministic ones.
- Abstaining scores well on the healthy and unanswerable cases, so read those
  rows next to "abstained when it should not".
- The earlier delivery's figures (5/6 root, 2/5 supported, 1/12 causal) used
  different cases and cannot be compared with this table.

## Development checks, not held out

The gated investigation on Luna named the right service on three real captures and
one simulation from `experiments/`. Its rules were developed against these.
