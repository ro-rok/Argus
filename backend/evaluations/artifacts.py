"""M7.2 Phase 7: immutable evaluation-run artifact generation.

Writes exactly three files per completed run under
`backend/evaluations/runs/<evaluation_run_id>/`: `records.json`,
`summary.json`, `report.md`. Every write goes through a write-temp-file,
validate, atomic-replace sequence so a reader can never observe a partially
written file that looks complete.

No live provider or infrastructure is touched here. `build_run_metadata()`
reads only local, already-available information (git, the current process) --
it never makes a network call.
"""

import json
import os
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from evaluations.schemas import NOT_AVAILABLE

DEFAULT_RUNS_DIR = Path(__file__).resolve().parent / "runs"

# Never write these keys (or anything resembling them) into an artifact, even
# if a caller's metadata dict happens to include them by mistake. Deliberately
# specific (not e.g. bare "token" or "uri") so legitimate report content --
# "token usage", "during the traffic spike" -- never false-positives.
_FORBIDDEN_METADATA_SUBSTRINGS = (
    "api_key", "apikey", "_secret", "password", "connection_string",
    "mongodb://", "mongodb+srv://", "redis://",
)


@dataclass(frozen=True)
class RunMetadata:
    evaluation_run_id: str
    timestamp: str
    evaluator_version: str
    dataset_version: str
    manifest_version: str
    corpus_identifier: str
    git_commit_sha: str
    model_provider_identifier: str
    retrieval_index_names: dict
    confidence_policy_identifier: str

    def as_dict(self) -> dict:
        return asdict(self)


def _git_commit_sha(repo_root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(repo_root), capture_output=True, text=True, timeout=5, check=False
        )
        sha = result.stdout.strip()
        return sha if result.returncode == 0 and sha else NOT_AVAILABLE
    except Exception:
        return NOT_AVAILABLE


def build_run_metadata(
    *,
    evaluation_run_id: str,
    timestamp: str,
    evaluator_version: str,
    dataset_version: str,
    manifest_version: str,
    corpus_identifier: str,
    repo_root: Path | None = None,
    model_provider_identifier: str = NOT_AVAILABLE,
    retrieval_index_names: dict | None = None,
    confidence_policy_identifier: str = "deterministic_confidence_v1",
) -> RunMetadata:
    repo_root = repo_root if repo_root is not None else Path(__file__).resolve().parents[2]
    return RunMetadata(
        evaluation_run_id=evaluation_run_id,
        timestamp=timestamp,
        evaluator_version=evaluator_version,
        dataset_version=dataset_version,
        manifest_version=manifest_version,
        corpus_identifier=corpus_identifier,
        git_commit_sha=_git_commit_sha(repo_root),
        model_provider_identifier=model_provider_identifier,
        retrieval_index_names=retrieval_index_names or {"vector_index": NOT_AVAILABLE, "text_index": NOT_AVAILABLE},
        confidence_policy_identifier=confidence_policy_identifier,
    )


def _assert_no_secrets(serialized: str, *, artifact_name: str) -> None:
    lowered = serialized.lower()
    for forbidden in _FORBIDDEN_METADATA_SUBSTRINGS:
        if forbidden in lowered:
            raise ValueError(f"Refusing to write {artifact_name}: serialized content contains forbidden substring {forbidden!r}")


def _atomic_write_text(path: Path, content: str, *, artifact_name: str) -> None:
    """Write-temp-validate-replace: never leaves a partial file at `path`."""
    _assert_no_secrets(content, artifact_name=artifact_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(content, encoding="utf-8", newline="\n")
    # Validate the temp file is exactly what we intended to write before the
    # atomic swap -- catches truncation/encoding issues before they become the
    # committed artifact.
    if temp_path.read_text(encoding="utf-8") != content:
        temp_path.unlink(missing_ok=True)
        raise IOError(f"Temp-file validation failed for {artifact_name}; aborting write")
    os.replace(temp_path, path)


def _atomic_write_json(path: Path, data, *, artifact_name: str) -> None:
    serialized = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True)
    json.loads(serialized)  # validate serialization round-trips before writing
    _atomic_write_text(path, serialized + "\n", artifact_name=artifact_name)


def run_directory(evaluation_run_id: str, *, runs_dir: Path = DEFAULT_RUNS_DIR) -> Path:
    return runs_dir / evaluation_run_id


def write_evaluation_run(
    run_dir: Path,
    *,
    records: list[dict],
    summary: dict,
    metadata: RunMetadata,
    report_markdown: str,
) -> dict[str, Path]:
    """Atomically writes `records.json`, `summary.json`, `report.md` into
    `run_dir`. `records` and `summary` must already be plain-JSON-serializable
    dicts (e.g. via `IncidentEvaluationRecord.model_dump()` /
    `EvaluationRunSummary.model_dump()`)."""
    records_path = run_dir / "records.json"
    summary_path = run_dir / "summary.json"
    report_path = run_dir / "report.md"

    _atomic_write_json(records_path, records, artifact_name="records.json")
    _atomic_write_json(summary_path, {"metadata": metadata.as_dict(), "summary": summary}, artifact_name="summary.json")
    _atomic_write_text(report_path, report_markdown, artifact_name="report.md")

    return {"records": records_path, "summary": summary_path, "report": report_path}
