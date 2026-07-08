"""M8.4 chaos controller CLI.

    python -m chaos.cli --scenario-id chaos-001 --dry-run
    python -m chaos.cli --scenario-id chaos-002 --max-duration-seconds 60

Never invokes ARGUS (no call to the alert-ingestion endpoint, no ARQ worker,
no LangGraph import) -- this is the deterministic chaos controller only,
per M8.4 scope.
"""

from __future__ import annotations

import argparse
import json
import sys

from chaos.controller.docker_client import RealDockerClient
from chaos.controller.execution_record import ARTIFACTS_DIR
from chaos.controller.providers import build_log_provider, build_metrics_provider
from chaos.controller.runner import ChaosController, UnknownScenarioIdError, resolve_scenario
from chaos.registry import load_all_scenarios


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ARGUS M8.4 deterministic chaos controller")
    parser.add_argument("--scenario-id", help="Scenario to run (see --list-scenarios)")
    parser.add_argument("--list-scenarios", action="store_true", help="Print known scenario_ids and exit")
    parser.add_argument("--dry-run", action="store_true", help="Validate safety + build the plan; make zero Docker calls")
    parser.add_argument("--max-duration-seconds", type=int, default=None, help="Hard cap, bounded by the scenario's own max_duration_seconds")
    parser.add_argument("--expected-signal-timeout-seconds", type=float, default=None)
    parser.add_argument("--recovery-timeout-seconds", type=float, default=None)
    parser.add_argument("--poll-interval-seconds", type=float, default=5.0)
    parser.add_argument("--metrics-provider", default=None, choices=["mock", "prometheus"])
    parser.add_argument("--log-provider", default=None, choices=["mock", "structured"])
    parser.add_argument("--artifacts-dir", default=None, help=f"default: {ARTIFACTS_DIR}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    scenarios = load_all_scenarios()

    if args.list_scenarios:
        for scenario_id in sorted(scenarios):
            print(scenario_id)
        return 0

    if not args.scenario_id:
        print("error: --scenario-id is required (or pass --list-scenarios)", file=sys.stderr)
        return 2

    try:
        scenario = resolve_scenario(args.scenario_id, scenarios=scenarios)
    except UnknownScenarioIdError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    docker = RealDockerClient()
    metrics_provider = build_metrics_provider(provider_name=args.metrics_provider)
    log_provider = build_log_provider(provider_name=args.log_provider)
    controller = ChaosController(docker=docker, metrics_provider=metrics_provider, log_provider=log_provider)

    kwargs = {}
    if args.artifacts_dir:
        from pathlib import Path

        kwargs["artifacts_dir"] = Path(args.artifacts_dir)

    record = controller.run(
        scenario,
        dry_run=args.dry_run,
        max_duration_seconds=args.max_duration_seconds,
        expected_signal_timeout_seconds=args.expected_signal_timeout_seconds,
        recovery_timeout_seconds=args.recovery_timeout_seconds,
        poll_interval_seconds=args.poll_interval_seconds,
        **kwargs,
    )

    print(json.dumps(record.model_dump(mode="json"), indent=2, sort_keys=True))
    print(f"\nexecution_id={record.execution_id} final_status={record.final_status}", file=sys.stderr)

    return 0 if record.final_status in ("completed", "dry_run_completed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
