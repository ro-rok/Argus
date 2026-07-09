"""M9.4: ARGUS_SHOWCASE_PACKAGE_V1 -- schemas for the demo-safe static
showcase package (`showcase/`). Every generated file in the package
declares a contract version, source-artifact identity/hash, demo-safe
status, and schema version, per M9.4's requirements.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SHOWCASE_PACKAGE_CONTRACT_VERSION = "ARGUS_SHOWCASE_PACKAGE_V1"
INCIDENT_SUMMARY_SCHEMA_VERSION = "ARGUS_SHOWCASE_INCIDENT_SUMMARY_V1"
EVIDENCE_APPENDIX_SCHEMA_VERSION = "ARGUS_SHOWCASE_EVIDENCE_APPENDIX_V1"
FORENSIC_PACKAGE_SCHEMA_VERSION = "ARGUS_SHOWCASE_FORENSIC_PACKAGE_V1"
CORPUS_SUMMARY_SCHEMA_VERSION = "ARGUS_SHOWCASE_CORPUS_SUMMARY_V1"
COMPARISON_SCHEMA_VERSION = "ARGUS_SHOWCASE_COMPARISON_V1"
MODEL_VALIDATION_SECTION_SCHEMA_VERSION = "ARGUS_SHOWCASE_MODEL_VALIDATION_SECTION_V1"
PACKAGE_MANIFEST_SCHEMA_VERSION = "ARGUS_SHOWCASE_MANIFEST_V1"


class IncidentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = INCIDENT_SUMMARY_SCHEMA_VERSION
    incident_id: str
    scenario_id: str
    title: str
    subtitle: str
    final_status: str | None
    argus_incident_final_status: str | None
    overall_pass: bool | None
    dimension_matches: dict
    services: list[str]
    tags: list[str]
    source_hashes: dict[str, str]
    demo_safe: bool
    known_limitations: list[str]


class EvidenceAppendixEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    kind: Literal["tool_evidence", "retrieved_context"]
    tool_name: str | None = None
    tool_args_scrubbed: dict | None = None
    summary: str
    detail: str | None = None
    provenance_class: str


class EvidenceAppendix(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = EVIDENCE_APPENDIX_SCHEMA_VERSION
    incident_id: str
    demo_safe: bool
    entries: list[EvidenceAppendixEntry]


class ForensicPackage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = FORENSIC_PACKAGE_SCHEMA_VERSION
    incident_id: str
    forensic_run_id: str
    source_path: str
    source_sha256: str
    demo_safe: bool
    findings: dict


class CorpusSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = CORPUS_SUMMARY_SCHEMA_VERSION
    total_candidate_documents: int
    phase_b_eligible_documents: int
    phase_b_excluded_documents: int
    m6_static_documents: int
    demo_safe: bool


class IncidentEvolutionEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str
    causal_contract_version: str
    root_cause_component_correct: bool | None
    failure_mechanism_correct: bool | None
    overall_pass: bool | None
    connection_failure_evidence_returned: bool | None
    tool_query_contract_status: str


class IncidentEvolutionComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = COMPARISON_SCHEMA_VERSION
    demo_safe: bool
    narrative: str
    entries: list[IncidentEvolutionEntry]


MULTI_SCENARIO_COMPARISON_SCHEMA_VERSION = "ARGUS_SHOWCASE_MULTI_SCENARIO_COMPARISON_V1"


class MultiScenarioComparisonEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fault_class: str
    scenario_id: str
    incident_id: str
    production_model: str
    symptom_component: str | None
    root_cause_component: str | None
    failure_mechanism: str | None
    v3_overall_result: bool | None
    grounding_result: bool | None
    evidence_coverage: dict
    replay_path: str


class MultiScenarioComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = MULTI_SCENARIO_COMPARISON_SCHEMA_VERSION
    demo_safe: bool
    narrative: str
    entries: list[MultiScenarioComparisonEntry]


class ModelValidationSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = MODEL_VALIDATION_SECTION_SCHEMA_VERSION
    status: Literal["present", "skipped"]
    skip_reason: str | None = None
    demo_safe: bool = True


class PackageManifestEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    sha256: str
    size_bytes: int


class PackageManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SHOWCASE_PACKAGE_CONTRACT_VERSION
    schema_version: str = PACKAGE_MANIFEST_SCHEMA_VERSION
    demo_safe: bool
    incident_ids: list[str]
    model_validation_status: Literal["present", "skipped"]
    known_limitations_count: int
    package_files: list[PackageManifestEntry] = Field(default_factory=list)
