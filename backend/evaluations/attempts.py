"""M7 final integrity closure, Fix 4: correct retry lineage and atomic
whole-attempt commits.

Replaces the earlier M7 post-baseline integrity pass's flat-file retry-lineage
helpers (`live_runner._attempts_path` / `_next_attempt_number` /
`_record_retry_lineage`), which had two defects:

1. Retry lineage recorded a *reconstructed* thread ID
   (`f"eval-{run_id}-{incident_id}"`) instead of the actual random thread ID
   the graph was invoked with (`outcome.audit.thread_id`) -- the two are not
   equal, since every incident/attempt gets a fresh
   `eval-<run_id>-<incident_id>-<random>` thread ID
   (`live_runner._run_and_score_one_incident`).
2. Record, audit, error-detail, and retry-lineage entries were written as
   separate, independently-atomic file writes -- a crash between any two of
   them could leave a partially-committed retry (e.g. a new record with the
   *previous* attempt's stale error-detail sidecar still present).

New per-incident layout under `incidents_dir`:

    incidents/INC-002/
        current.json                    <- latest attempt's record (mirrors old flat {incident_id}.json)
        current.boundary_audit.json      <- latest attempt's audit
        current.error_detail.json        <- latest attempt's error detail, ABSENT if the latest attempt succeeded
        attempts/1/{record.json, boundary-audit.json, error-detail.json?, attempt-metadata.json}
        attempts/2/{...}

Each `attempts/{n}/` directory is staged in a private sibling temp directory
and made visible with exactly one `os.rename()` -- whole-attempt-atomic: a
crash mid-staging leaves no partial `attempts/{n}/` directory and never
touches `current.*` or any prior attempt. Only after that rename succeeds are
the `current.*` pointer files updated (and `current.error_detail.json`
deleted if the new attempt succeeded, so a successful retry never leaves a
stale failure sidecar behind).
"""

import json
import os
import shutil
import uuid
from pathlib import Path

from evaluations.metric_schemas import StrictEvaluationModel


class AttemptMetadata(StrictEvaluationModel):
    attempt_number: int
    invocation_id: str
    thread_id: str
    retry_reason: str
    prior_record_hash: str | None
    prior_audit_hash: str | None
    prior_error_detail_hash: str | None
    resulting_record_hash: str
    resulting_audit_hash: str
    resulting_error_detail_hash: str | None
    timestamp: str


def incident_directory(incidents_dir: Path, incident_id: str) -> Path:
    return incidents_dir / incident_id


def attempts_directory(incidents_dir: Path, incident_id: str) -> Path:
    return incident_directory(incidents_dir, incident_id) / "attempts"


def _current_record_path(incidents_dir: Path, incident_id: str) -> Path:
    return incident_directory(incidents_dir, incident_id) / "current.json"


def _current_audit_path(incidents_dir: Path, incident_id: str) -> Path:
    return incident_directory(incidents_dir, incident_id) / "current.boundary_audit.json"


def _current_error_detail_path(incidents_dir: Path, incident_id: str) -> Path:
    return incident_directory(incidents_dir, incident_id) / "current.error_detail.json"


def _record_json_hash(payload: dict) -> str:
    import hashlib

    serialized = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp-{uuid.uuid4().hex}")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def has_current_attempt(incidents_dir: Path, incident_id: str) -> bool:
    return _current_record_path(incidents_dir, incident_id).exists()


def load_current_record_payload(incidents_dir: Path, incident_id: str) -> dict | None:
    path = _current_record_path(incidents_dir, incident_id)
    return _read_json(path) if path.exists() else None


def load_current_audit_payload(incidents_dir: Path, incident_id: str) -> dict | None:
    path = _current_audit_path(incidents_dir, incident_id)
    return _read_json(path) if path.exists() else None


def load_current_error_detail_payload(incidents_dir: Path, incident_id: str) -> dict | None:
    path = _current_error_detail_path(incidents_dir, incident_id)
    return _read_json(path) if path.exists() else None


def next_attempt_number(incidents_dir: Path, incident_id: str) -> int:
    """Attempt 1 is the original run this retry would supersede; a never-
    retried incident's next attempt is therefore 2."""
    attempts_dir = attempts_directory(incidents_dir, incident_id)
    if not attempts_dir.is_dir():
        return 2
    existing = [int(p.name) for p in attempts_dir.iterdir() if p.is_dir() and p.name.isdigit()]
    return (max(existing) if existing else 1) + 1


def load_attempt_metadata_history(incidents_dir: Path, incident_id: str) -> list[AttemptMetadata]:
    attempts_dir = attempts_directory(incidents_dir, incident_id)
    if not attempts_dir.is_dir():
        return []
    numbers = sorted(int(p.name) for p in attempts_dir.iterdir() if p.is_dir() and p.name.isdigit())
    history = []
    for n in numbers:
        meta_path = attempts_dir / str(n) / "attempt-metadata.json"
        if meta_path.exists():
            history.append(AttemptMetadata(**_read_json(meta_path)))
    return history


def commit_attempt(
    incidents_dir: Path,
    incident_id: str,
    *,
    attempt_number: int,
    record_payload: dict,
    audit_payload: dict,
    error_detail_payload: dict | None,
    retry_reason: str,
    invocation_id: str,
    timestamp: str,
) -> AttemptMetadata:
    """Stages the full attempt (record + audit + optional error-detail +
    attempt-metadata) in a private sibling temp directory, then makes it
    visible with exactly one `os.rename()` -- whole-attempt-atomic. Only
    after that succeeds does it update the `current.*` pointer files,
    deleting `current.error_detail.json` if this attempt succeeded (no error
    payload), so a successful retry never leaves a stale failure sidecar.

    Raises whatever the staging step raises (e.g. a forced test exception) --
    on any failure before the rename, the staging directory is removed and
    neither `attempts/{n}/` nor any `current.*` file is touched.
    """
    prior_record_payload = load_current_record_payload(incidents_dir, incident_id)
    prior_audit_payload = load_current_audit_payload(incidents_dir, incident_id)
    prior_error_detail_payload = load_current_error_detail_payload(incidents_dir, incident_id)

    resulting_record_hash = _record_json_hash(record_payload)
    resulting_audit_hash = _record_json_hash(audit_payload)
    resulting_error_detail_hash = _record_json_hash(error_detail_payload) if error_detail_payload is not None else None

    metadata = AttemptMetadata(
        attempt_number=attempt_number,
        invocation_id=invocation_id,
        thread_id=audit_payload["thread_id"],
        retry_reason=retry_reason,
        prior_record_hash=_record_json_hash(prior_record_payload) if prior_record_payload is not None else None,
        prior_audit_hash=_record_json_hash(prior_audit_payload) if prior_audit_payload is not None else None,
        prior_error_detail_hash=_record_json_hash(prior_error_detail_payload) if prior_error_detail_payload is not None else None,
        resulting_record_hash=resulting_record_hash,
        resulting_audit_hash=resulting_audit_hash,
        resulting_error_detail_hash=resulting_error_detail_hash,
        timestamp=timestamp,
    )

    attempts_dir = attempts_directory(incidents_dir, incident_id)
    final_attempt_dir = attempts_dir / str(attempt_number)
    if final_attempt_dir.exists():
        raise FileExistsError(f"attempt {attempt_number} for incident {incident_id!r} already exists at {final_attempt_dir}")

    staging_dir = attempts_dir / f".{attempt_number}.staging-{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=False)
    try:
        _atomic_write_json(staging_dir / "record.json", record_payload)
        _atomic_write_json(staging_dir / "boundary-audit.json", audit_payload)
        if error_detail_payload is not None:
            _atomic_write_json(staging_dir / "error-detail.json", error_detail_payload)
        _atomic_write_json(staging_dir / "attempt-metadata.json", metadata.model_dump(mode="json"))
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    os.rename(staging_dir, final_attempt_dir)

    # Only after the attempt itself is durably committed do we update the
    # `current.*` pointers -- a crash before this point leaves the previous
    # current attempt completely intact.
    _atomic_write_json(_current_record_path(incidents_dir, incident_id), record_payload)
    _atomic_write_json(_current_audit_path(incidents_dir, incident_id), audit_payload)
    error_sidecar_path = _current_error_detail_path(incidents_dir, incident_id)
    if error_detail_payload is not None:
        _atomic_write_json(error_sidecar_path, error_detail_payload)
    else:
        error_sidecar_path.unlink(missing_ok=True)

    return metadata
