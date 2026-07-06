"""M7.4 comparison benchmark: immutable, whole-run-atomic bundle writer.

A completed comparison run is a five-file unit
(`records.json`/`v1_summary.json`/`structured_summary.json`/
`paired_analysis.json`/`comparison_report.md`), staged in a private sibling
directory and made visible with exactly one atomic `os.rename()` -- the same
stage-validate-atomic-rename discipline `evaluations.artifacts` already uses
for the frozen V1 baseline bundle, and `evaluations.errata` for erratum
addenda.

Deliberately a **separate directory** (`comparisons/<run_id>/`, never
`runs/` or `errata/`) with its own, different expected-file set -- a
comparison bundle is not V1-shaped and must never be confused with, or
accidentally validated against, the frozen baseline's three-file contract.
`_validate_staged()` additionally refuses to ever persist
`is_baseline`/`baseline_locked=True` and requires the report to document the
same-25 (not-a-holdout) limitation -- a comparison run must never present
itself as a replacement baseline or an unbiased evaluation.
"""

import json
import os
import re
import shutil
import uuid
from pathlib import Path

DEFAULT_COMPARISONS_DIR = Path(__file__).resolve().parent / "comparisons"

_RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_EXPECTED_ARTIFACT_NAMES = {"records.json", "v1_summary.json", "structured_summary.json", "paired_analysis.json", "comparison_report.md"}


class ComparisonRunAlreadyExistsError(Exception):
    """Raised when a final comparison-run directory for this run_id already
    exists. Never compare-and-overwrite, append, or delete."""


class ComparisonRunValidationError(Exception):
    """Raised when the staged comparison run fails validation. The staging
    directory is removed and the final directory is never created."""


def comparison_run_directory(run_id: str, *, comparisons_dir: Path = DEFAULT_COMPARISONS_DIR) -> Path:
    return comparisons_dir / run_id


def _validate_run_id(run_id: str) -> None:
    if not run_id or not _RUN_ID_PATTERN.fullmatch(run_id):
        raise ComparisonRunValidationError(f"run_id {run_id!r} is not a safe path component")


def _atomic_write_json(path: Path, data) -> None:
    serialized = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True)
    json.loads(serialized)  # validate round-trip before writing
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp-{uuid.uuid4().hex}")
    tmp.write_text(serialized + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp-{uuid.uuid4().hex}")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _validate_staged(staging_dir: Path, *, expected_run_id: str) -> None:
    actual = {p.name for p in staging_dir.iterdir()}
    if actual != _EXPECTED_ARTIFACT_NAMES:
        raise ComparisonRunValidationError(f"staging directory contains {sorted(actual)}, expected exactly {sorted(_EXPECTED_ARTIFACT_NAMES)}")

    for name in ("records.json", "v1_summary.json", "structured_summary.json", "paired_analysis.json"):
        try:
            json.loads((staging_dir / name).read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ComparisonRunValidationError(f"{name} is not valid JSON: {error}") from error

    v1_summary_doc = json.loads((staging_dir / "v1_summary.json").read_text(encoding="utf-8"))
    summary = v1_summary_doc.get("summary", {})
    if summary.get("evaluation_run_id") != expected_run_id:
        raise ComparisonRunValidationError("v1_summary.json summary.evaluation_run_id does not match the comparison run id")
    if summary.get("is_baseline") or summary.get("baseline_locked"):
        raise ComparisonRunValidationError(
            "A comparison run must never be persisted with is_baseline/baseline_locked=True -- it is a paired "
            "comparison against the historical baseline, never a replacement baseline."
        )

    report_text = (staging_dir / "comparison_report.md").read_text(encoding="utf-8")
    if not report_text.strip():
        raise ComparisonRunValidationError("comparison_report.md must be non-empty text")
    lowered = report_text.lower()
    if "same-25" not in lowered and "same 25" not in lowered:
        raise ComparisonRunValidationError("comparison_report.md must document the same-25 (not-an-unbiased-holdout) limitation")


def write_comparison_run(
    comparisons_dir: Path,
    *,
    run_id: str,
    records_payload: list[dict],
    v1_summary_payload: dict,
    structured_summary_payload: dict,
    paired_analysis_payload: dict,
    report_markdown: str,
) -> dict[str, Path]:
    _validate_run_id(run_id)
    final_dir = comparisons_dir / run_id
    if final_dir.exists():
        raise ComparisonRunAlreadyExistsError(f"comparison run {run_id!r} already exists at {final_dir}")

    comparisons_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = comparisons_dir / f".{run_id}.staging-{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=False)

    try:
        _atomic_write_json(staging_dir / "records.json", records_payload)
        _atomic_write_json(staging_dir / "v1_summary.json", v1_summary_payload)
        _atomic_write_json(staging_dir / "structured_summary.json", structured_summary_payload)
        _atomic_write_json(staging_dir / "paired_analysis.json", paired_analysis_payload)
        _atomic_write_text(staging_dir / "comparison_report.md", report_markdown)
        _validate_staged(staging_dir, expected_run_id=run_id)
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    try:
        os.rename(staging_dir, final_dir)
    except FileExistsError as error:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise ComparisonRunAlreadyExistsError(f"comparison run {run_id!r} already exists at {final_dir}") from error
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    return {
        "records": final_dir / "records.json",
        "v1_summary": final_dir / "v1_summary.json",
        "structured_summary": final_dir / "structured_summary.json",
        "paired_analysis": final_dir / "paired_analysis.json",
        "comparison_report": final_dir / "comparison_report.md",
    }
