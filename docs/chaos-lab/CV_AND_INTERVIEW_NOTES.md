# CV and interview notes

Use only what you can demonstrate and explain. Nothing here claims users,
production traffic or an accuracy improvement.

## CV bullets

- Built an incident-investigation agent (LangGraph, FastAPI, Redis/ARQ,
  MongoDB, Next.js) with human-approved, simulated remediation.
- Built a fault-injection lab on a four-service Docker testbed that captures
  dependency failure, network latency and CPU saturation experiments on GitHub
  Actions with observed injection, removal, recovery and cleanup.
- Designed a versioned experiment format that keeps ground truth unreadable by
  the agent, with deterministic replay of metrics, logs and deploys.
- Built a claim-level debugger that separates what evidence shows from what a
  model asserted.
- Found answers leaked into the project's own prompt and alert text, removed
  them, labelled the affected results and added regression tests.
- Added model routing with per-model rate limits, a spend ledger with a hard cap
  and pinned-model evaluations.

## Stories worth telling

**The pass that was not real.** One investigation passed every dimension. The
prompt contained a worked example that described that exact scenario. I labelled
the result contaminated, versioned the prompt and added a leakage test. Later the
same class of bug appeared again: an alert said "without CPU pressure".

**A model migration that quietly removed evidence.** Moving to a model that makes
one tool call per reply cut each investigation to three observations. Nothing
failed; only reading the traces showed it. The fix asks again within a round; one
later run made six observations. Its effect on accuracy has not been measured.

**Deterministic checks first.** An LLM judge alone would have been easier. Rules
that can only say "this cites nothing observed" are cheap, reproducible and
impossible to talk round; judgement is used only for what is left.

## Questions to expect

| Question | Short answer |
|---|---|
| How accurate is it? | Right service in 5 of 6 faulty cases, run once each, plus a false positive on the healthy one; evidence for the answer is often missing |
| Is the data real? | Three captures are real on a testbed; simulations are labelled |
| Why not a real e-commerce demo? | Four services are enough to separate symptom from cause and fit a CI runner |
| How do you stop answer leakage? | Allowlisted agent view, private files never opened, tests on alert and prompt text |
| What would you do next? | Held-out cases, more evidence per claim, traces, per-user auth |

## Be ready to say what you did with AI assistance

Much of this was built with a coding agent. Read the loader, the audit rules, the
routing module and the simulator until you can defend their design choices.
