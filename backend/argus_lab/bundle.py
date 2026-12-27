"""The `ARGUS_EXPERIMENT_V1` bundle format.

The important property is the split between what the investigating agent may
read and what only an evaluator may read. `load_agent_view` opens exactly the
files in `AGENT_READABLE`, and keeps only allowlisted fields from them, so
neither a sloppy exporter nor a user-supplied bundle can put the answer in
front of the agent. `ground_truth.json` and `events.json` are never opened on
that path.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = "ARGUS_EXPERIMENT_V1"
MANIFEST = "manifest.json"
AGENT_READABLE = ("alert.json", "logs.jsonl", "metrics.json", "deploys.json")
PRIVATE_FILES = ("events.json", "ground_truth.json")
BUNDLE_FILES = AGENT_READABLE + PRIVATE_FILES
ORIGINS = ("recorded_real", "recorded_real_legacy", "simulated")

LOG_FIELDS = (
    "timestamp", "level", "service", "request_id", "message",
    "event", "method", "path", "status_code", "duration_ms", "dependency", "url", "error",
)
ALERT_FIELDS = ("incident_id", "service", "alert_text", "symptoms", "fired_at", "observed_until")
SERIES_COLUMNS = {
    "http": ("requests", "errors", "duration_ms"),
    "dependency": ("requests", "errors", "duration_ms"),
    "utilization": ("value",),
}
DEPLOY_FIELDS = ("service", "version", "timestamp", "author", "commit_message")

TIME_FORMAT = "%Y-%m-%dT%H:%M:%S"
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TEXT = 4000

EXPERIMENT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
INCIDENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{2,63}$")
SERVICE_NAME = re.compile(r"^[a-z][a-z0-9-]{1,63}$")


class BundleError(ValueError):
    """The directory is not a valid, safe experiment bundle."""


def parse_time(value) -> datetime:
    try:
        return datetime.strptime(value, TIME_FORMAT)
    except (TypeError, ValueError) as error:
        raise BundleError(f"invalid timestamp: {str(value)[:40]!r}") from error


def format_time(value: datetime) -> str:
    return value.strftime(TIME_FORMAT)


def _path(root: Path, name: str) -> Path:
    if name not in BUNDLE_FILES and name != MANIFEST:
        raise BundleError(f"not a bundle file: {name!r}")
    path = root / name
    if path.is_symlink():
        raise BundleError(f"{name} must not be a symlink")
    if not path.resolve().is_relative_to(root.resolve()):
        raise BundleError(f"{name} resolves outside the bundle")
    return path


def _read(root: Path, name: str) -> bytes:
    path = _path(root, name)
    if not path.is_file():
        raise BundleError(f"missing bundle file: {name}")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise BundleError(f"{name} is larger than {MAX_FILE_BYTES} bytes")
    return path.read_bytes()


def _json(data: bytes, name: str):
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BundleError(f"{name} is not valid JSON") from error


def _digest(data: bytes) -> dict:
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def load_manifest(root: Path) -> dict:
    manifest = _json(_read(Path(root), MANIFEST), MANIFEST)
    if not isinstance(manifest, dict) or manifest.get("schema_version") != SCHEMA_VERSION:
        raise BundleError(f"manifest.schema_version must be {SCHEMA_VERSION}")
    if not EXPERIMENT_ID.fullmatch(str(manifest.get("experiment_id", ""))):
        raise BundleError("manifest.experiment_id is not a safe identifier")
    if manifest.get("origin") not in ORIGINS:
        raise BundleError(f"manifest.origin must be one of {ORIGINS}")
    files = manifest.get("files")
    if not isinstance(files, dict) or not set(files) <= set(BUNDLE_FILES):
        raise BundleError("manifest.files must list only known bundle files")
    return manifest


def _verified(root: Path, manifest: dict, name: str) -> bytes:
    expected = manifest["files"].get(name)
    if expected is None:
        raise BundleError(f"{name} is not listed in the manifest")
    data = _read(root, name)
    if _digest(data) != expected:
        raise BundleError(f"{name} does not match its manifest hash")
    return data


def verify_bundle(root: Path) -> dict:
    """Checks every listed file and returns the manifest."""
    root = Path(root)
    manifest = load_manifest(root)
    missing = [name for name in AGENT_READABLE if name not in manifest["files"]]
    if missing:
        raise BundleError(f"manifest does not list {missing}")
    for name in manifest["files"]:
        _verified(root, manifest, name)
    return manifest


def _encode(value) -> bytes:
    return (json.dumps(value, indent=1, sort_keys=True) + "\n").encode("utf-8")


def write_bundle(
    root: Path,
    *,
    manifest: dict,
    alert: dict,
    logs: list[dict],
    metrics: dict,
    deploys: list[dict],
    events: list[dict],
    ground_truth: dict | None,
) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    lines = "".join(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n" for record in logs)
    contents = {
        "alert.json": _encode(alert),
        "logs.jsonl": lines.encode("utf-8"),
        "metrics.json": (json.dumps(metrics, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"),
        "deploys.json": _encode({"records": deploys}),
        "events.json": _encode({"events": events}),
    }
    if ground_truth is not None:
        contents["ground_truth.json"] = _encode(ground_truth)
    full = {**manifest, "schema_version": SCHEMA_VERSION, "files": {n: _digest(d) for n, d in contents.items()}}
    for name, data in contents.items():
        _path(root, name).write_bytes(data)
    _path(root, MANIFEST).write_bytes(_encode(full))
    load_manifest(root)
    return full


def unpack(export: Path, out_root: Path) -> Path:
    """Writes a single-file export (`{"files": {name: text}}`, as the browser
    playground downloads it) to a bundle directory and verifies it."""
    export = Path(export)
    if export.stat().st_size > MAX_FILE_BYTES:
        raise BundleError("export is too large")
    document = _json(export.read_bytes(), export.name)
    files = document.get("files") if isinstance(document, dict) else None
    if not isinstance(files, dict) or MANIFEST not in files or not set(files) <= {*BUNDLE_FILES, MANIFEST}:
        raise BundleError("export must hold only bundle files, including the manifest")
    if not all(isinstance(text, str) for text in files.values()):
        raise BundleError("export file contents must be text")
    manifest = _json(files[MANIFEST].encode("utf-8"), MANIFEST)
    experiment_id = str(manifest.get("experiment_id", "") if isinstance(manifest, dict) else "")
    if not EXPERIMENT_ID.fullmatch(experiment_id):
        raise BundleError("manifest.experiment_id is not a safe identifier")
    target = Path(out_root) / experiment_id
    if target.exists():
        raise BundleError(f"{target} already exists")
    target.mkdir(parents=True)
    for name, text in files.items():
        _path(target, name).write_bytes(text.encode("utf-8"))
    verify_bundle(target)
    return target


@dataclass(frozen=True)
class AgentView:
    """Everything an investigation of this experiment may see."""

    alert: dict
    observed_until: datetime
    log_records: tuple[dict, ...]
    timestamps: tuple[datetime, ...]
    series: tuple[dict, ...]
    deploys: tuple[dict, ...]


def _clean(value):
    """Scalars only, with bounded strings."""
    if isinstance(value, str):
        return value[:MAX_TEXT]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return None


def _alert(raw) -> dict:
    if not isinstance(raw, dict):
        raise BundleError("alert.json must be an object")
    alert = {key: raw.get(key) for key in ALERT_FIELDS}
    if not INCIDENT_ID.fullmatch(str(alert["incident_id"] or "")):
        raise BundleError("alert.incident_id is not a safe identifier")
    if not SERVICE_NAME.fullmatch(str(alert["service"] or "")):
        raise BundleError("alert.service is not a service name")
    alert["alert_text"] = str(alert["alert_text"] or "")[:MAX_TEXT]
    alert["symptoms"] = [str(item)[:500] for item in (alert["symptoms"] or [])][:20]
    return alert


def _series(raw: dict, length: int, keep: int) -> dict:
    kind = raw.get("kind")
    if kind not in SERIES_COLUMNS or not SERVICE_NAME.fullmatch(str(raw.get("service", ""))):
        raise BundleError("metrics series has an unknown kind or service")
    series = {"service": raw["service"], "kind": kind}
    if kind == "dependency":
        series["dependency"] = str(raw.get("dependency", ""))[:64]
    for column in SERIES_COLUMNS[kind]:
        values = raw.get(column)
        if not isinstance(values, list) or len(values) != length:
            raise BundleError(f"metrics column {column!r} does not match the timestamps")
        if not all(v is None or (isinstance(v, (int, float)) and not isinstance(v, bool)) for v in values):
            raise BundleError(f"metrics column {column!r} must be numeric")
        series[column] = tuple(values[:keep])
    return series


def load_agent_view(root: Path) -> AgentView:
    root = Path(root)
    manifest = load_manifest(root)
    alert = _alert(_json(_verified(root, manifest, "alert.json"), "alert.json"))
    until = parse_time(alert["observed_until"])

    records = []
    for line in _verified(root, manifest, "logs.jsonl").decode("utf-8").splitlines():
        if not line.strip():
            continue
        raw = _json(line.encode("utf-8"), "logs.jsonl")
        if not isinstance(raw, dict):
            raise BundleError("logs.jsonl lines must be objects")
        record = {key: _clean(raw[key]) for key in LOG_FIELDS if key in raw}
        if parse_time(record.get("timestamp")) <= until:
            records.append(record)

    metrics = _json(_verified(root, manifest, "metrics.json"), "metrics.json")
    times = [parse_time(value) for value in metrics.get("timestamps", [])]
    if times != sorted(times):
        raise BundleError("metrics timestamps must be in order")
    keep = sum(1 for value in times if value <= until)
    series = tuple(_series(item, len(times), keep) for item in metrics.get("series", []))

    raw_deploys = _json(_verified(root, manifest, "deploys.json"), "deploys.json").get("records", [])
    deploys = tuple(
        {key: _clean(item.get(key)) for key in DEPLOY_FIELDS}
        for item in raw_deploys
        if parse_time(item.get("timestamp")) <= until
    )
    return AgentView(alert, until, tuple(records), tuple(times[:keep]), series, deploys)


def load_ground_truth(root: Path) -> dict | None:
    """For evaluators and the public reveal only. Never call this while an
    investigation is running."""
    root = Path(root)
    manifest = load_manifest(root)
    if "ground_truth.json" not in manifest["files"]:
        return None
    return _json(_verified(root, manifest, "ground_truth.json"), "ground_truth.json")
