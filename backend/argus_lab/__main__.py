"""`python -m argus_lab <command>` from `backend/`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from argus_lab.bundle import BundleError, unpack, verify_bundle


def _diagnose(bundle: Path, diagnosis_id: str, model: str | None, mode: str) -> int:
    from contextlib import nullcontext

    from app.providers.llm import routing
    from argus_lab.diagnose import diagnose

    if not os.getenv("ARGUS_SPEND_LEDGER"):
        print("Set ARGUS_SPEND_LEDGER to a file so paid calls are counted against the budget.")
        return 1
    with routing.pin_model(model) if model else nullcontext():
        routes = {task: list(routing.models_for(task)) for task in (routing.DIAGNOSIS, routing.LIGHT)}
        provider = routing.model_spec(model).provider if model else "groq"
        result = diagnose(bundle, diagnosis_id, model_info={"provider": provider, "pinned": model, "routes": routes}, mode=mode)
    hypothesis = result["hypothesis"]["hypothesis"] or {}
    print(json.dumps({
        "structured_status": result["hypothesis"]["structured_status"],
        "outcome": (result["hypothesis"].get("outcome") or {}).get("status"),
        "root_cause": (hypothesis.get("root_cause_component") or {}).get("value"),
        "mechanism": (hypothesis.get("failure_mechanism") or {}).get("value"),
        "verdicts": {c["field"]: c["verdict"] for c in result["audit"]["claims"]},
        "usage": result["trace"]["usage"],
        "spent_total_usd": round(routing.SpendLedger().total(), 6),
    }, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="argus_lab")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify", help="check bundle integrity").add_argument("bundles", nargs="+", type=Path)
    legacy = commands.add_parser("convert-legacy", help="rebuild the bundles of the recorded investigations")
    legacy.add_argument("out", type=Path)
    run = commands.add_parser("capture", help="run a fault experiment on the Docker testbed")
    run.add_argument("scenario")
    run.add_argument("out", type=Path)
    run.add_argument("--baseline-seconds", type=int, default=90)
    run.add_argument("--hold-seconds", type=int, default=60)
    run.add_argument("--diagnostics", type=Path)
    unpacked = commands.add_parser("unpack", help="turn a playground export into a bundle directory")
    unpacked.add_argument("export", type=Path)
    unpacked.add_argument("out", type=Path)
    live = commands.add_parser("diagnose", help="investigate a bundle with a hosted model (paid)")
    live.add_argument("bundle", type=Path)
    live.add_argument("diagnosis_id")
    live.add_argument("--model", help="use only this model, with no fallback")
    live.add_argument("--mode", choices=["gated", "baseline"], default="gated")
    judged = commands.add_parser("judge", help="prepare, and with --run send, the semantic judge requests (paid)")
    judged.add_argument("bundle", type=Path)
    judged.add_argument("diagnosis_id")
    judged.add_argument("--run", action="store_true")
    args = parser.parse_args(argv)

    if args.command == "judge":
        from argus_lab.judge import build_requests, run_judge

        folder = args.bundle / "diagnoses" / args.diagnosis_id
        document = build_requests(folder)
        if document is None:
            print("Nothing needs semantic judgment.")
            return 0
        if not args.run:
            print(f"Prepared {len(document['requests'])} requests.")
            return 0
        if not os.getenv("ARGUS_SPEND_LEDGER"):
            print("Set ARGUS_SPEND_LEDGER to a file so paid calls are counted against the budget.")
            return 1
        result = run_judge(folder)
        print(json.dumps({"claims": {c["field"]: c["status"] for c in result["claims"]},
                          "estimated_cost_usd": result["estimated_cost_usd"]}, indent=1))
        return 0

    if args.command == "diagnose":
        return _diagnose(args.bundle, args.diagnosis_id, args.model, args.mode)

    if args.command == "unpack":
        try:
            print(unpack(args.export, args.out))
        except BundleError as error:
            print(f"FAILED  {args.export}: {error}")
            return 1
        return 0

    if args.command == "capture":
        from argus_lab.capture import capture

        path, manifest = capture(
            args.scenario, args.out, baseline_seconds=args.baseline_seconds, hold_seconds=args.hold_seconds,
            diagnostics_dir=args.diagnostics,
        )
        print(json.dumps({"bundle": str(path), "outcome": manifest["outcome"]}, indent=1))
        return 0 if manifest["outcome"]["status"] == "complete" else 2

    if args.command == "convert-legacy":
        from argus_lab.convert import convert_all

        for path in convert_all(args.out):
            print(path)
        return 0

    failures = 0
    for path in args.bundles:
        try:
            manifest = verify_bundle(path)
            print(f"ok      {path} ({manifest['origin']}, {len(manifest['files'])} files)")
        except BundleError as error:
            failures += 1
            print(f"FAILED  {path}: {error}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
