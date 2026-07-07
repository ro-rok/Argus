"""Loader/validator for scenario YAML files.

Deliberately small: load every YAML file in scenarios/, validate each
against ChaosScenario, reject duplicate scenario_id values, return a dict.
No run-tracking and no immutable-artifact staging -- that machinery belongs
to backend/evaluations/ (M7's benchmark-run engine), not here. M8.1 is a
frozen contract layer, not a re-run of M7's engine.
"""

from pathlib import Path

import yaml

from chaos.schemas import ChaosScenario

SCENARIOS_DIR = Path(__file__).resolve().parent / "scenarios"


class DuplicateScenarioIdError(ValueError):
    """Raised when two scenario YAML files declare the same scenario_id --
    the registry never silently overwrites one with the other."""


def load_scenario(path: Path) -> ChaosScenario:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    return ChaosScenario(**data)


def load_all_scenarios(directory: Path = SCENARIOS_DIR) -> dict[str, ChaosScenario]:
    scenarios: dict[str, ChaosScenario] = {}
    sources: dict[str, Path] = {}
    for path in sorted(directory.glob("*.yaml")):
        scenario = load_scenario(path)
        if scenario.scenario_id in scenarios:
            raise DuplicateScenarioIdError(
                f"duplicate scenario_id {scenario.scenario_id!r}: {path} conflicts with "
                f"{sources[scenario.scenario_id]}"
            )
        scenarios[scenario.scenario_id] = scenario
        sources[scenario.scenario_id] = path
    return scenarios
