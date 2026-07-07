"""M8.1 contamination-boundary tests.

The production ARGUS agent (backend/app/) must never import the chaos
package, and must never be able to read chaos injection commands, fault
type, ground-truth causal dimensions, expected root cause, or scenario
evaluator expectations. Only the chaos controller and a future chaos
evaluator may access those fields -- production code only ever sees
`AgentVisibleAlert` via `chaos.schemas.to_agent_visible_alert()`.

The import check is AST-based, not a substring grep, mirroring
backend/tests/test_evaluation_contract.py::
test_production_app_package_never_imports_the_evaluations_package exactly:
a code comment merely mentioning "chaos" is not a violation, but an actual
`import chaos` / `from chaos import ...` statement is.
"""

import ast
from pathlib import Path

from chaos.registry import load_all_scenarios
from chaos.schemas import to_agent_visible_alert

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = REPO_ROOT / "backend" / "app"


def test_production_app_package_never_imports_the_chaos_package():
    offenders = []
    for path in APP_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name == "chaos" or alias.name.startswith("chaos.") for alias in node.names):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
            elif isinstance(node, ast.ImportFrom):
                if node.module and (node.module == "chaos" or node.module.startswith("chaos.")):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"production code must never import the chaos package: {offenders}"


def test_production_app_package_never_references_chaos_scenario_paths_or_filenames():
    needles = ["backend/chaos", "chaos/scenarios", "chaos-001", "chaos-002", "chaos-003"]
    offenders = []
    for path in APP_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if any(needle in text for needle in needles):
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"production code must never reference chaos scenario files by path/name: {offenders}"


# ---------------------------------------------------------------------------
# Agent-visible projection: must exclude every ground-truth / injection field
# ---------------------------------------------------------------------------


def test_agent_visible_projection_excludes_fault_type_and_injection_fields():
    scenarios = load_all_scenarios()
    for scenario in scenarios.values():
        projection = to_agent_visible_alert(scenario)
        serialized = projection.model_dump_json()
        assert scenario.fault_type not in serialized
        for key, value in scenario.injection_spec.model_dump(mode="json").items():
            if key == "fault_type":
                continue
            assert str(value) not in serialized, f"{scenario.scenario_id}: injection field {key}={value!r} leaked into projection"


def test_agent_visible_projection_excludes_ground_truth_causal_dimensions():
    scenarios = load_all_scenarios()
    for scenario in scenarios.values():
        projection = to_agent_visible_alert(scenario)
        serialized = projection.model_dump_json()
        gt = scenario.ground_truth_causal_dimensions
        for field_name in (
            "affected_component",
            "failure_mechanism",
            "triggering_change_or_condition",
            "dependency_or_resource",
            "causal_consequence",
        ):
            assert field_name not in serialized
            assert getattr(gt, field_name) not in serialized


def test_agent_visible_projection_excludes_recovery_spec_fields():
    scenarios = load_all_scenarios()
    for scenario in scenarios.values():
        projection = to_agent_visible_alert(scenario)
        serialized = projection.model_dump_json()
        assert "recovery_spec" not in serialized
        assert "recovery_metric_semantic" not in serialized
        assert scenario.recovery_spec.description not in serialized
        assert str(scenario.recovery_spec.recovery_threshold_value) not in serialized


def test_agent_visible_projection_contains_only_allow_listed_fields():
    scenarios = load_all_scenarios()
    for scenario in scenarios.values():
        projection = to_agent_visible_alert(scenario)
        assert set(projection.model_dump().keys()) == {"scenario_id", "alerting_service", "human_alert_description"}


def test_agent_visible_projection_uses_observed_alert_service_not_target_service():
    scenarios = load_all_scenarios()
    for scenario_id in ("chaos-001", "chaos-002"):
        scenario = scenarios[scenario_id]
        assert scenario.target_service != scenario.observed_alert_service
        projection = to_agent_visible_alert(scenario)
        assert projection.alerting_service == scenario.observed_alert_service
        assert projection.alerting_service != scenario.target_service
