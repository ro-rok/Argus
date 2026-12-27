# Live check against MongoDB (2026-12-27)

The gated investigation, run through the application's real startup and
`InvestigationService`, storing in the live MongoDB (`argus` database, MongoDB
8.0). Models: Groq (the app's own routes) and `gpt-6-luna` (pinned for this run).

**What was live:** MongoDB and the models. **What was not:**

- **Redis.** The configured host no longer resolves, so checkpoints were held in
  memory and the queue was skipped: the service was called directly, not through
  alert ingest and a worker. A pending approval would not survive a restart.
- **Telemetry.** No Docker here, so no running testbed. The metrics and logs were
  a recorded real capture (`exp-20261223-4100811c`), read as at its observation time.
- **Search.** Keyword ranking over the static runbooks; no embedding call.

## Runs

| Incident | Models | Time | Outcome | Action | Events |
|---|---|---|---|---|---|
| `livecheck-20261227-groq` | gpt-oss-20b ×1, gpt-oss-120b ×7 | 307 s | confirmed, payment-service | restart proposed, **never reached approval** | 73 |
| `livecheck-20261227-luna` | gpt-6-luna ×4 | 20 s | confirmed, payment-service | none proposed | 48 |
| `livecheck-20261227-groq2` | gpt-oss-20b ×1, gpt-oss-120b ×6 | 187 s | confirmed, payment-service | reached approval, rejected through the API | 60 |

`payment-service` is the right answer for this capture. Events are stored in
unbroken sequence, the knowledge base was not written (27 chunks before and
after), and no ground truth appears in the stored records.

## Defect found and fixed

The model writes the recovery check's arguments freely. In the first run it left
out `service`, the check failed, and the run ended without asking anyone to
approve the restart. This dates from before this branch. Missing arguments now
default to the alerting service and the 5xx error rate
(`backend/tests/test_recovery_criteria_args.py`); the second Groq run then
reached approval.

The Groq mechanism text was just the class name ("unavailable"), which says
little to a reader.

## Left in your database

Three incidents whose ids start `livecheck-20261227-`, with their events. Nothing
else was changed or deleted. Remove them if you do not want them listed.

Estimated cost of the three runs: $0.0212.
