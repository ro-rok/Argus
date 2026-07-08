"""M8.6 CLI: read-only chaos real-incident evaluation report generation.

Never re-runs a live chaos experiment or ARGUS investigation -- reads
already-persisted M8.1 scenario YAML, M8.4 `ExecutionRecord` JSON, and M8.5
`RealIncidentRunArtifact` JSON only, and writes its output under
`backend/evaluations/chaos/runs/<evaluation_run_id>/`.

Usage:

    python -m evaluations.chaos.cli --scenario-id chaos-001 \\
        --execution-record backend/chaos/artifacts/<execution_id>/execution.json \\
        --real-incident-run backend/chaos/artifacts/real-incidents/<incident_id>/<run_id>/run.json \\
        --run-id <evaluation_run_id>

Either artifact path may be omitted (e.g. to represent a blocked chaos-002/
chaos-003 scenario with no real incident run yet).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from evaluations.chaos.adapter import evaluate_scenario_run
from evaluations.chaos.report import build_summary, persist_run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario-id", required=True)
    parser.add_argument("--execution-record", type=Path, default=None)
    parser.add_argument("--real-incident-run", type=Path, default=None)
    parser.add_argument("--run-id", default=None)
    args = parser.parse_args(argv)

    run_id = args.run_id or f"chaos-eval-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"

    record = evaluate_scenario_run(
        evaluation_run_id=run_id,
        scenario_id=args.scenario_id,
        execution_record_path=args.execution_record,
        real_incident_run_path=args.real_incident_run,
    )
    summary = build_summary(evaluation_run_id=run_id, records=[record])
    paths = persist_run(evaluation_run_id=run_id, records=[record], summary=summary)
    print(f"wrote {paths['report']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
