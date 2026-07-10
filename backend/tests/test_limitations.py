"""M9.5: known-limitations document tests."""

import importlib.util
import json
from pathlib import Path

from evaluations.showcase.limitations_schema import LIMITATIONS_CONTRACT_VERSION

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_OUTPUT_PATH = REPO_ROOT / "docs" / "ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md"
JSON_OUTPUT_PATH = REPO_ROOT / "showcase" / "limitations.json"


def _load_build_limitations_module():
    """backend/scripts/ is a script directory, not an importable package
    (no __init__.py, matching the rest of backend/scripts/'s existing
    standalone-CLI convention) -- load it directly by file path instead."""
    spec = importlib.util.spec_from_file_location(
        "build_limitations", REPO_ROOT / "backend" / "scripts" / "build_limitations.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_limitations_document = _load_build_limitations_module().build_limitations_document

REQUIRED_SLUGS = {
    "lexical-query-vocabulary-gap",
    "structural-grounding-not-semantic-entailment",
    "m7-comparison-set-not-unbiased-holdout",
    "historical-artifact-contracts-differ",
    "model-provider-latency-and-rate-limits",
    "confidence-calibration-bounded-by-corpus",
    "chaos-testbed-scope-is-controlled",
    "public-demo-defaults-to-frozen-replay",
    "list-recent-deploys-lacks-real-provider",
    "legacy-vs-v3-evaluator-contracts-differ",
    "model-validation-is-shadow-not-baseline",
    "gpt-oss-frontier-depend-on-provider-availability",
    # M9.6 additions
    "chaos-testbed-lacks-cpu-utilization-metric",
    "gpt-oss-live-mode-experimental",
    "gpt-5-5-shadow-only",
    # M9.7 additions
    "semantic-grounding-v3-opt-in-only",
    "semantic-judge-false-rejection-and-provider-dependency",
}


def test_document_validates():
    document = build_limitations_document()
    assert document.contract_version == LIMITATIONS_CONTRACT_VERSION
    assert document.limitation_count == 17
    assert len(document.limitations) == 17


def test_all_required_topics_present():
    document = build_limitations_document()
    assert {entry.slug for entry in document.limitations} == REQUIRED_SLUGS


def test_every_entry_has_all_required_prose_fields_nonempty():
    document = build_limitations_document()
    for entry in document.limitations:
        for field_name in ("limitation", "evidence", "current_mitigation", "why_accepted", "future_engineering_path"):
            assert getattr(entry, field_name).strip(), f"{entry.slug}.{field_name} is empty"
        assert entry.relevant_artifacts


def test_is_deterministic_across_rebuilds():
    first = build_limitations_document().model_dump_json()
    second = build_limitations_document().model_dump_json()
    assert first == second


def test_markdown_and_json_outputs_exist_and_are_in_sync():
    assert DOC_OUTPUT_PATH.is_file(), "run backend/scripts/build_limitations.py"
    assert JSON_OUTPUT_PATH.is_file(), "run backend/scripts/build_limitations.py"
    persisted_json = json.loads(JSON_OUTPUT_PATH.read_text(encoding="utf-8"))
    fresh = build_limitations_document().model_dump(mode="json")
    assert persisted_json == fresh

    doc_text = DOC_OUTPUT_PATH.read_text(encoding="utf-8")
    for entry in fresh["limitations"]:
        assert entry["title"] in doc_text, f"{entry['slug']}'s title missing from the markdown doc"


def test_no_generic_ai_disclaimer_language():
    """This must read as an ARGUS-specific engineering document, not a
    generic AI-safety boilerplate list."""
    doc_text = DOC_OUTPUT_PATH.read_text(encoding="utf-8").lower()
    forbidden_generic_phrases = [
        "ai can make mistakes",
        "always verify important information",
        "this model may produce inaccurate",
        "use at your own risk",
    ]
    for phrase in forbidden_generic_phrases:
        assert phrase not in doc_text
