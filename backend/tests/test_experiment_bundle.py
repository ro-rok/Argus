import json
import os
from datetime import timedelta

import pytest

from app.agent.investigation.run_context import current_run_context, use_run_context
from app.agent.investigation.tools import TOOLS_BY_NAME
from app.providers.observability.metrics.base import MetricProviderEmptyResultError
from argus_lab import bundle
from argus_lab.replay import ExperimentMetricsProvider, run_context_for
from experiment_fixtures import make_bundle, stamp


@pytest.fixture
def root(tmp_path):
    path = tmp_path / "exp-fixture-001"
    make_bundle(path)
    return path


def test_round_trip_verifies(root):
    assert bundle.verify_bundle(root)["experiment_id"] == "exp-fixture-001"


def test_the_agent_view_never_contains_the_answer(tmp_path):
    root = tmp_path / "exp"
    make_bundle(root, extra_log_fields={"ground_truth": "SECRET-ANSWER", "fault_type": "SECRET-ANSWER"})
    assert "SECRET-ANSWER" in (root / "logs.jsonl").read_text()
    assert "SECRET-ANSWER" not in repr(bundle.load_agent_view(root))
    # The private files are not even opened.
    (root / "ground_truth.json").unlink()
    (root / "events.json").unlink()
    assert bundle.load_agent_view(root).log_records


def test_nothing_after_the_observation_time_is_visible(root):
    view = bundle.load_agent_view(root)
    assert view.timestamps[-1] == view.observed_until
    assert max(record["timestamp"] for record in view.log_records) == stamp(9)
    assert len(view.series[0]["errors"]) == len(view.timestamps) == 10


def test_tampering_is_detected(root):
    (root / "logs.jsonl").write_text((root / "logs.jsonl").read_text().replace("connection_error", "200"))
    with pytest.raises(bundle.BundleError, match="hash"):
        bundle.load_agent_view(root)


def test_symlinks_and_foreign_file_names_are_refused(root, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("x")
    (root / "logs.jsonl").unlink()
    os.symlink(secret, root / "logs.jsonl")
    with pytest.raises(bundle.BundleError, match="symlink"):
        bundle.load_agent_view(root)

    manifest = json.loads((root / "manifest.json").read_text())
    manifest["files"]["../secret.txt"] = {"sha256": "", "size_bytes": 1}
    (root / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(bundle.BundleError, match="known bundle files"):
        bundle.load_manifest(root)


def test_unsafe_identifiers_are_refused(tmp_path):
    with pytest.raises(bundle.BundleError):
        make_bundle(tmp_path / "x", experiment_id="../escape")


def test_metrics_aggregate_the_window_with_an_earlier_baseline(root):
    provider = ExperimentMetricsProvider(bundle.load_agent_view(root))
    result = provider.query_metric(
        service="checkout-service", metric_name="error_rate", metric_semantic="error_rate", window_minutes=1
    )
    # Last 12 steps would cover everything; only 10 exist before the cut-off.
    assert (result.value, result.baseline) == (32.0, None)
    narrow = provider.query_metric(
        service="checkout-service", metric_name="latency", metric_semantic="latency", window_minutes=0
    )
    assert narrow.query_provenance["samples"] == 10
    with pytest.raises(MetricProviderEmptyResultError):
        provider.query_metric(service="payment-service", metric_name="latency", metric_semantic="latency", window_minutes=5)


def test_tools_read_the_experiment_and_answer_identically(root):
    context = run_context_for(bundle.load_agent_view(root))
    args = {"service": "checkout-service", "query": "connection_error", "minutes_back": 30}
    with use_run_context(context):
        first = TOOLS_BY_NAME["search_logs"].invoke(args)
        second = TOOLS_BY_NAME["search_logs"].invoke(args)
        deploys = TOOLS_BY_NAME["list_recent_deploys"].invoke({"service": "checkout-service"})
        unknown = TOOLS_BY_NAME["list_recent_deploys"].invoke({"service": "payment-service"})
    assert first == second
    assert (first["match_count"], first["provider_source"]) == (4, "experiment_replay")
    assert [d["version"] for d in deploys["deploys"]] == ["v1"]
    assert unknown["deploys"] == []
    assert current_run_context() is None
    assert context.as_of - bundle.parse_time(stamp(0)) == timedelta(seconds=45)


def test_recorded_investigations_convert_without_inventing_telemetry(tmp_path):
    from argus_lab.convert import convert_all

    paths = convert_all(tmp_path)
    assert len(paths) == 5
    for path in paths:
        manifest = bundle.verify_bundle(path)
        assert (manifest["origin"], manifest["replayable"]) == ("recorded_real_legacy", False)
        assert manifest["telemetry"]["logs"]["available"] is False
        view = bundle.load_agent_view(path)
        assert view.log_records == () and view.series == ()
        assert (path / "diagnoses" / "recorded" / "audit.json").is_file()
