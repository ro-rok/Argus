"""M9.7 Phase G/H: runs the frozen `ARGUS_SEMANTIC_GROUNDING_EVAL_SET_V1`
case set through the real, unmodified V2 structural and V3 semantic
grounding validators and persists the results + summary metrics +
V2-vs-V3 comparison artifact.

Performs real live OpenAI calls for every case whose evidence is not
resolved by a deterministic guard (see the printed `semantic_judge_
invocation_rate`). Never touches any REAL-INC-* artifact, the frozen M7
baseline, or any protected contract module.

Usage:
    python backend/scripts/run_semantic_grounding_evaluation.py [--run-id ID]
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.semantic_grounding.runner import compute_summary, persist_run, run_all  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--no-judge", action="store_true", help="Disable the semantic judge (deterministic-guard-only mode).")
    args = parser.parse_args(argv)

    run_id = args.run_id or f"semantic-grounding-eval-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"

    print(f"Running frozen semantic-grounding case set (judge_enabled={not args.no_judge})...")
    results = run_all(judge_enabled=not args.no_judge)
    summary = compute_summary(results)
    run_dir = persist_run(results, summary, run_id)

    print(f"\nWrote results to {run_dir.relative_to(Path.cwd()) if run_dir.is_relative_to(Path.cwd()) else run_dir}")
    print(f"case_count={summary.case_count}")
    print(f"overall_accuracy={summary.overall_accuracy:.3f}")
    print(f"false_support_rate={summary.false_support_rate:.3f} ({summary.false_support_count} cases)")
    print(f"false_rejection_rate={summary.false_rejection_rate:.3f} ({summary.false_rejection_count} cases)")
    print(f"contradiction_detection_accuracy={summary.contradiction_detection_accuracy}")
    print(f"deterministic_guard_coverage={summary.deterministic_guard_coverage:.3f}")
    print(f"semantic_judge_invocation_rate={summary.semantic_judge_invocation_rate:.3f}")
    print(f"judge_model_id={summary.judge_model_id}")
    print("\nconfusion_matrix:")
    for cell in summary.confusion_matrix:
        print(f"  expected={cell.expected:22s} actual={cell.actual:22s} count={cell.count}")

    for r in results:
        marker = "OK  " if r.v3_matches_expected else "MISS"
        print(f"{marker} {r.case_id:8s} {r.assertion_field:22s} expected={r.expected_result:22s} v2={r.v2_result:20s} v3={r.v3_result}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
