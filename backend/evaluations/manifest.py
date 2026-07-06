"""Loader and schema for the frozen M7 benchmark manifest.

This module has no dependency on `app.*` -- the manifest is deliberately kept
reachable independently of the production graph, retrieval pipeline, prompts, and
tools (see ARGUS_E2E_EVALUATION_V1.md, "Benchmark contamination isolation").
"""

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

MANIFEST_DIR = Path(__file__).resolve().parent / "manifests"
DEFAULT_MANIFEST_PATH = MANIFEST_DIR / "argus_e2e_manifest_v1.json"

_LABEL_PATTERN = re.compile(r"[a-z0-9_]+")


class ManifestIncident(BaseModel):
    incident_id: str
    service: str
    category: str
    expected_root_cause_label: str
    relevant_runbook_section: str
    label_source_fields: list[str]

    @field_validator("expected_root_cause_label")
    @classmethod
    def _label_is_machine_safe(cls, value: str) -> str:
        if not _LABEL_PATTERN.fullmatch(value):
            raise ValueError(f"expected_root_cause_label must be lowercase snake_case machine-safe: {value!r}")
        return value


class ManifestDerivationPolicy(BaseModel):
    policy_id: str
    description: str
    source_fields: list[str]
    service_slug_table: dict[str, str] = Field(default_factory=dict)


class EvaluationManifest(BaseModel):
    manifest_version: str
    dataset_version: str
    source_dataset: str
    source_dataset_sha256: str
    ground_truth_state: str
    derivation_policy: ManifestDerivationPolicy
    incident_count: int
    incidents: list[ManifestIncident]

    @field_validator("incidents")
    @classmethod
    def _incident_ids_unique(cls, value: list[ManifestIncident]) -> list[ManifestIncident]:
        ids = [entry.incident_id for entry in value]
        if len(ids) != len(set(ids)):
            raise ValueError("manifest incident_id values must be unique")
        return value

    @field_validator("incidents")
    @classmethod
    def _labels_unique(cls, value: list[ManifestIncident]) -> list[ManifestIncident]:
        labels = [entry.expected_root_cause_label for entry in value]
        if len(labels) != len(set(labels)):
            raise ValueError("expected_root_cause_label values must be unique across the manifest")
        return value


def load_manifest(path: Path = DEFAULT_MANIFEST_PATH) -> EvaluationManifest:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    manifest = EvaluationManifest(**data)
    if manifest.incident_count != len(manifest.incidents):
        raise ValueError(
            f"manifest incident_count ({manifest.incident_count}) does not match "
            f"actual incident list length ({len(manifest.incidents)})"
        )
    return manifest


def label_by_incident_id(manifest: EvaluationManifest) -> dict[str, str]:
    return {entry.incident_id: entry.expected_root_cause_label for entry in manifest.incidents}


def all_labels(manifest: EvaluationManifest) -> list[str]:
    return [entry.expected_root_cause_label for entry in manifest.incidents]
