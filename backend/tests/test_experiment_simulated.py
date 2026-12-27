"""The committed simulated and captured bundles load and replay."""

import json
from pathlib import Path

import pytest

from app.agent.investigation.run_context import use_run_context
from app.agent.investigation.tools import TOOLS_BY_NAME
from argus_lab import bundle
from argus_lab.replay import run_context_for

EXPERIMENTS = Path(__file__).resolve().parents[2] / "experiments"
SIMULATED = sorted(EXPERIMENTS.glob("sim-*"))
CAPTURED = sorted(EXPERIMENTS.glob("exp-*"))


@pytest.mark.parametrize("root", SIMULATED + CAPTURED, ids=lambda p: p.name)
def test_committed_bundles_verify_and_replay(root):
    manifest = bundle.verify_bundle(root)
    assert manifest["origin"] == ("simulated" if root in SIMULATED else "recorded_real")
    view = bundle.load_agent_view(root)
    service = view.alert["service"]
    with use_run_context(run_context_for(view)):
        metric = TOOLS_BY_NAME["query_metrics"].invoke({"service": service, "metric": "error_rate", "minutes_back": 1})
        logs = TOOLS_BY_NAME["search_logs"].invoke({"service": service, "query": "", "minutes_back": 5})
    assert metric["provider_source"] == "experiment_replay" and logs["match_count"] > 0


def test_a_playground_export_unpacks_only_bundle_files(tmp_path):
    source = SIMULATED[0]
    files = {path.name: path.read_text(encoding="utf-8") for path in source.iterdir() if path.is_file()}
    export = tmp_path / "export.json"
    export.write_text(json.dumps({"files": files}))
    target = bundle.unpack(export, tmp_path / "out")
    assert bundle.verify_bundle(target)["experiment_id"] == source.name

    export.write_text(json.dumps({"files": {**files, "../evil.py": "x"}}))
    with pytest.raises(bundle.BundleError, match="only bundle files"):
        bundle.unpack(export, tmp_path / "again")
