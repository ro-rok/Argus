"""M8.5 live smoke run: drives ONE real ARGUS investigation (REAL-INC-001)
against a real chaos-001 fault on the real M8.2 testbed, through a genuinely
separate ARGUS API process and ARQ worker process, using real Prometheus
metrics and real structured testbed logs.

Not a pytest suite -- a standalone orchestration script, mirroring
`backend/scripts/m5_smoke_test.py`'s shape. Run with the repo venv active
and the required live env vars set (MONGODB_URI, REDIS_URL, GROQ_API_KEY,
OPENAI_API_KEY -- see backend/.env.example):

    .venv/bin/python backend/scripts/m8_5_real_incident_smoke.py

Sequencing (see backend/chaos/real_incident/ for the reusable, offline-
testable pieces this script only orchestrates):
  1. Refuse anything but chaos-001 (chaos.real_incident.guard) -- M8.4 found
     chaos-002/003's literal latency thresholds structurally unreachable on
     this testbed; that blocker is not silently tuned here.
  2. Start the M8.2 testbed, run its preflight.
  3. Start the ARGUS API and ARQ worker as separate OS processes, with
     METRICS_PROVIDER=prometheus/LOG_PROVIDER=structured in their
     environment only (never this orchestrator's own process).
  4. Drive chaos-001 via the real M8.4 ChaosController. Its new
     `on_alert_ready` hook (backend/chaos/controller/runner.py) fires while
     the fault is still genuinely live: builds the agent-visible alert from
     the M8.1 safe projection only, POSTs it to the real `/alerts/ingest`
     endpoint, polls the real incident to a terminal/pending-approval state,
     optionally approves (safe: ARGUS action execution is always simulated
     against SIMULATED_INFRA_STATE, never real infra -- see
     app/agent/investigation/nodes.py::execute_report_node), and polls to a
     terminal state. Restoration then runs automatically, from the
     controller's own `finally` block, exactly as in every M8.4 run.
  5. Re-run testbed preflight, validate the real evidence
     (chaos.real_incident.{provider_source,evidence_validation,
     grounding_check,chaos_match}), persist a typed run artifact, and shut
     everything down.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
TESTBED_DIR = REPO_ROOT / "testbed"
VENV_BIN = REPO_ROOT / ".venv" / "bin"
PYTHON = VENV_BIN / "python"
UVICORN = VENV_BIN / "uvicorn"
ARQ = VENV_BIN / "arq"

sys.path.insert(0, str(BACKEND_DIR))

from chaos.controller.docker_client import RealDockerClient  # noqa: E402
from chaos.controller.execution_record import ExecutionRecord  # noqa: E402
from chaos.controller.providers import build_log_provider, build_metrics_provider  # noqa: E402
from chaos.controller.runner import ChaosController, resolve_scenario  # noqa: E402
from chaos.real_incident import guard  # noqa: E402
from chaos.real_incident.alert_builder import build_chaos_001_alert_ingest_payload  # noqa: E402
from chaos.real_incident.chaos_execution_classification import classify_chaos_execution_outcome  # noqa: E402
from chaos.real_incident.chaos_match import evaluate_chaos_001_match  # noqa: E402
from chaos.real_incident.evidence_trace import (  # noqa: E402
    build_causal_prompt_trace,
    build_evidence_trace,
    build_retrieved_context_trace,
)
from chaos.real_incident.evidence_validation import validate_all_evidence_ids  # noqa: E402
from chaos.real_incident.grounding_check import evaluate_grounding  # noqa: E402
from chaos.real_incident.provider_source import summarize_provider_sources  # noqa: E402
from chaos.real_incident.schemas import (  # noqa: E402
    ApprovalResult,
    EvidenceIdValidationSummaryModel,
    EvidenceSummary,
    GroundingResultModel,
    ChaosMatchSummaryModel,
    LogExcerpt,
    ProcessSeparation,
    ProviderMode,
    ProviderSourceSummaryModel,
    RealIncidentRunArtifact,
    RestorationResult,
    save_run_artifact,
)
from chaos.schemas import to_agent_visible_alert  # noqa: E402

SCENARIO_ID = guard.FIRST_ACCEPTANCE_SCENARIO_ID  # "chaos-001"
INCIDENT_ID = "REAL-INC-001"

HOST = "127.0.0.1"
PORT = 8156
BASE_URL = f"http://{HOST}:{PORT}"

API_LOG = BACKEND_DIR / "scripts" / "_m8_5_api.log"
WORKER_LOG = BACKEND_DIR / "scripts" / "_m8_5_worker.log"

REQUIRED_LIVE_ENV_VARS = ("MONGODB_URI", "REDIS_URL", "GROQ_API_KEY", "OPENAI_API_KEY")

ALERT_INGEST_POLL_TIMEOUT_SECONDS = 240.0
APPROVAL_POLL_TIMEOUT_SECONDS = 180.0


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _print(message: str) -> None:
    print(f"[m8.5] {message}", flush=True)


def _generate_run_id() -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"run-{timestamp}-{uuid.uuid4().hex[:8]}"


def _assert_required_env_vars_present() -> None:
    missing = [name for name in REQUIRED_LIVE_ENV_VARS if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"required live env vars not set (values never printed): {missing}")


# ---------------------------------------------------------------------------
# Testbed lifecycle
# ---------------------------------------------------------------------------


def _start_testbed() -> None:
    result = subprocess.run(["./scripts/start.sh"], cwd=TESTBED_DIR, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"testbed start.sh failed (exit={result.returncode}): {result.stderr[-2000:]}")


def _stop_testbed() -> None:
    subprocess.run(["./scripts/stop.sh"], cwd=TESTBED_DIR, capture_output=True, text=True, timeout=120)


def _run_testbed_preflight() -> bool:
    result = subprocess.run(["python3", "scripts/preflight.py"], cwd=TESTBED_DIR, capture_output=True, text=True, timeout=180)
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
    return result.returncode == 0


def _run_testbed_preflight_with_startup_grace(*, max_attempts: int = 3, delay_seconds: float = 8.0) -> bool:
    """Immediately after a fresh `docker compose up`, the load-generator may
    not yet have completed its first request cycle through every service --
    `testbed/scripts/preflight.py`'s `http_requests_total` check has no
    retry of its own for that specific narrow race (confirmed transient by
    hand: an immediate rerun with no code change passes). This wrapper is
    the orchestrator's own defensive retry around a known start-up timing
    race, not a change to the M8.2 preflight script itself -- it is only
    used before fault injection, never for the post-restore preflight,
    where the testbed has already been serving continuous load for minutes
    and a failure is real, not transient."""
    for attempt in range(1, max_attempts + 1):
        if _run_testbed_preflight():
            return True
        if attempt < max_attempts:
            _print(f"Pre-run preflight attempt {attempt}/{max_attempts} failed; retrying in {delay_seconds}s (known load-generator start-up race) ...")
            time.sleep(delay_seconds)
    return False


# ---------------------------------------------------------------------------
# ARGUS API/worker process lifecycle
# ---------------------------------------------------------------------------


def _build_provider_env() -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "METRICS_PROVIDER": "prometheus",
            "LOG_PROVIDER": "structured",
            "PROMETHEUS_URL": "http://localhost:9090",
            "TESTBED_LOG_SOURCE": str(TESTBED_DIR),
        }
    )
    return env


def _http_json(method: str, path: str, body: dict | None = None, timeout: float = 15.0):
    url = f"{BASE_URL}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _wait_for_api(timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            _http_json("GET", "/incidents", timeout=3.0)
            return
        except Exception as exc:  # noqa: BLE001 -- polling loop, retries until deadline
            last_error = exc
            time.sleep(0.5)
    raise RuntimeError(f"ARGUS API did not become ready within {timeout}s: {last_error}")


def _poll_incident(incident_id: str, want_statuses: set[str], timeout: float, interval: float = 3.0) -> dict:
    deadline = time.time() + timeout
    last: dict | None = None
    while time.time() < deadline:
        _, body = _http_json("GET", f"/incidents/{incident_id}")
        last = body
        if body.get("status") in want_statuses:
            return body
        time.sleep(interval)
    seen = last.get("status") if last else None
    raise TimeoutError(f"incident {incident_id} did not reach {want_statuses} within {timeout}s (last seen status={seen})")


def _terminate_process(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def _tail_log(path: Path, *, max_lines: int = 20) -> list[str]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return lines[-max_lines:]


# ---------------------------------------------------------------------------
# The on_alert_ready hook: everything that happens while the fault is live
# ---------------------------------------------------------------------------


def _run_argus_investigation_while_fault_is_live(scenario, hook_state: dict) -> None:
    """Runs entirely inside `ChaosController.run()`'s on_alert_ready hook --
    the fault is genuinely still injected while this executes. Never raises:
    any failure here is recorded into `hook_state["hook_error"]` so the
    chaos controller's restoration (always run from its own `finally` block)
    is never affected by an ARGUS-side problem."""
    try:
        agent_visible_alert = to_agent_visible_alert(scenario)
        payload = build_chaos_001_alert_ingest_payload(agent_visible_alert, incident_id=INCIDENT_ID)
        hook_state["alert_payload_sent"] = payload

        _print(f"Submitting real alert to {BASE_URL}/alerts/ingest for {INCIDENT_ID} ...")
        status_code, ingest_response = _http_json("POST", "/alerts/ingest", payload)
        hook_state["ingest_status_code"] = status_code
        hook_state["ingest_response"] = ingest_response
        if status_code != 202:
            hook_state["hook_error"] = f"alert ingest returned {status_code}: {ingest_response}"
            return

        _print("Polling incident for pending_approval/terminal state (worker investigating) ...")
        pre_approval = _poll_incident(
            INCIDENT_ID,
            {"pending_approval", "completed", "escalated", "failed"},
            timeout=ALERT_INGEST_POLL_TIMEOUT_SECONDS,
        )
        _print(f"Pre-approval status: {pre_approval.get('status')}")

        if pre_approval.get("status") == "pending_approval":
            proposed_action = pre_approval.get("proposed_action") or {}
            _print(f"Human approval requested for proposed_action={proposed_action!r}; auto-approving (execution is simulated only).")
            status_code2, approve_response = _http_json(
                "POST",
                f"/incidents/{INCIDENT_ID}/approve",
                {
                    "decision": "approved",
                    "reason": (
                        "m8-5-real-incident-smoke: safe automated approval -- ARGUS action execution "
                        "always mutates only SIMULATED_INFRA_STATE (app/agent/investigation/tools.py), "
                        "never real testbed infrastructure, regardless of observability provider mode."
                    ),
                },
                timeout=60,
            )
            hook_state["approval_result"] = {
                "requested": True,
                "decision": "approved",
                "reason": "safe_simulated_execution_only",
                "response_status_code": status_code2,
            }
        else:
            hook_state["approval_result"] = {
                "requested": False,
                "decision": None,
                "reason": None,
                "response_status_code": None,
            }

        _print("Polling incident for terminal state ...")
        final_incident = _poll_incident(
            INCIDENT_ID,
            {"completed", "escalated", "failed"},
            timeout=APPROVAL_POLL_TIMEOUT_SECONDS,
        )
        _print(f"Final ARGUS incident status: {final_incident.get('status')}")
        hook_state["final_incident"] = final_incident
    except Exception as exc:  # noqa: BLE001 -- must never let an ARGUS-side failure block fault restoration
        hook_state["hook_error"] = f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# Post-hoc evaluation of the completed incident
# ---------------------------------------------------------------------------


def _evaluate_final_incident(final_incident: dict) -> dict:
    state = final_incident.get("state") or {}
    evidence = final_incident.get("evidence") or state.get("evidence") or []
    retrieved_chunks = state.get("retrieved_chunks") or []
    structured_causal_hypothesis = state.get("structured_causal_hypothesis")

    tool_call_counts: dict[str, int] = {}
    failed_calls = 0
    for entry in evidence:
        tool_call_counts[entry.get("tool", "unknown")] = tool_call_counts.get(entry.get("tool", "unknown"), 0) + 1
        if entry.get("status") == "failed":
            failed_calls += 1

    evidence_summary = EvidenceSummary(
        total_evidence_entries=len(evidence),
        tool_call_counts=tool_call_counts,
        failed_tool_calls=failed_calls,
    )

    provider_source_summary = summarize_provider_sources(evidence)
    evidence_id_validation = validate_all_evidence_ids(
        incident_id=INCIDENT_ID, evidence=evidence, retrieved_chunks=retrieved_chunks
    )
    grounding_result = evaluate_grounding(state)
    chaos_match = evaluate_chaos_001_match(structured_causal_hypothesis, grounding_valid=grounding_result.grounding_valid)

    # M8.8 Part B: real-run traceability -- bounded, scrubbed excerpts of
    # what the agent actually saw, so a future forensic pass never again
    # needs a live database lookup (see chaos.real_incident.evidence_trace).
    evidence_trace = build_evidence_trace(evidence)
    retrieved_context_trace = build_retrieved_context_trace(retrieved_chunks)
    causal_prompt_trace = build_causal_prompt_trace(state)

    return {
        "structured_causal_hypothesis": structured_causal_hypothesis,
        "evidence_summary": evidence_summary,
        "provider_source_summary": provider_source_summary,
        "evidence_id_validation_summary": evidence_id_validation,
        "grounding_result": grounding_result,
        "chaos_match_summary": chaos_match,
        # M8.8 Part A: additive Causal Contract V3 output, when present.
        "structured_causal_hypothesis_v3": state.get("structured_causal_hypothesis_v3"),
        "structured_causal_status_v3": state.get("structured_causal_status_v3"),
        # M8.8 Part B: bounded, scrubbed real-run traceability.
        "evidence_trace": evidence_trace,
        "retrieved_context_trace": retrieved_context_trace,
        "causal_prompt_trace": causal_prompt_trace,
    }


def _decide_final_status(*, argus_status: str | None, provider_source_ok: bool, evidence_id_ok: bool) -> str:
    if argus_status in ("completed", "escalated") and provider_source_ok and evidence_id_ok:
        return "completed"
    if argus_status is not None:
        return "partial"
    return "failed"


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------


def main() -> int:
    guard.assert_scenario_allowed_for_m8_5_first_acceptance(SCENARIO_ID)
    _assert_required_env_vars_present()

    run_id = _generate_run_id()
    started_at = _now_iso()
    safe_error_classifications: list[str] = []

    testbed_started = False
    api_proc: subprocess.Popen | None = None
    worker_proc: subprocess.Popen | None = None
    api_log_f = worker_log_f = None

    scenario_contract_version = "ARGUS_CHAOS_SCENARIO_V1"
    process_separation: ProcessSeparation | None = None
    provider_mode = ProviderMode(
        metrics_provider="prometheus",
        log_provider="structured",
        prometheus_url="http://localhost:9090",
        testbed_log_source=str(TESTBED_DIR),
    )
    preflight_before_pass = False
    preflight_after_pass = False
    chaos_execution_id: str | None = None
    execution_record_final_status: str | None = None
    controller_safe_error_classifications: list[str] = []
    fault_restoration_attempted = False
    fault_restoration_succeeded = False
    alert_payload_sent: dict | None = None
    final_incident: dict | None = None
    approval_result: ApprovalResult | None = None
    evaluation: dict = {}

    try:
        _print(f"Starting M8.2 testbed for {INCIDENT_ID} / {SCENARIO_ID} (run_id={run_id}) ...")
        _start_testbed()
        testbed_started = True

        _print("Running pre-run testbed preflight ...")
        preflight_before_pass = _run_testbed_preflight_with_startup_grace()
        if not preflight_before_pass:
            safe_error_classifications.append("testbed_preflight_failed")
            raise RuntimeError("pre-run testbed preflight failed; refusing to inject a fault against an unhealthy testbed")

        env = _build_provider_env()

        _print(f"Starting ARGUS API process on {BASE_URL} ...")
        API_LOG.parent.mkdir(parents=True, exist_ok=True)
        api_log_f = open(API_LOG, "w", encoding="utf-8")
        api_proc = subprocess.Popen(
            [str(PYTHON), "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(PORT)],
            cwd=str(BACKEND_DIR),
            env=env,
            stdout=api_log_f,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_for_api(timeout=30.0)
        except Exception:
            safe_error_classifications.append("api_process_failed_to_start")
            raise
        _print(f"API ready (pid={api_proc.pid}).")

        _print("Starting ARGUS ARQ worker process ...")
        worker_log_f = open(WORKER_LOG, "w", encoding="utf-8")
        worker_proc = subprocess.Popen(
            [str(ARQ), "app.worker.WorkerSettings"],
            cwd=str(BACKEND_DIR),
            env=env,
            stdout=worker_log_f,
            stderr=subprocess.STDOUT,
        )
        time.sleep(3.0)  # let the worker's startup() (Mongo connect) finish before enqueueing
        if worker_proc.poll() is not None:
            safe_error_classifications.append("worker_process_failed_to_start")
            raise RuntimeError(f"worker process exited early with code {worker_proc.returncode}; see {WORKER_LOG}")

        assert api_proc.pid != worker_proc.pid, "API and worker must be genuinely separate OS processes"
        process_separation = ProcessSeparation(api_pid=api_proc.pid, worker_pid=worker_proc.pid)
        _print(f"Worker ready (pid={worker_proc.pid}). API pid={api_proc.pid} -- genuinely separate OS processes.")

        docker = RealDockerClient()
        metrics_provider = build_metrics_provider(provider_name="prometheus", prometheus_url="http://localhost:9090")
        log_provider = build_log_provider(provider_name="structured", log_source=str(TESTBED_DIR))
        controller = ChaosController(docker=docker, metrics_provider=metrics_provider, log_provider=log_provider)
        scenario = resolve_scenario(SCENARIO_ID)

        hook_state: dict = {}

        def _on_alert_ready(scenario_obj, execution_record: ExecutionRecord) -> None:
            _run_argus_investigation_while_fault_is_live(scenario_obj, hook_state)

        _print(f"Running {SCENARIO_ID} against the real testbed via the real M8.4 chaos controller ...")
        execution_record = controller.run(scenario, dry_run=False, on_alert_ready=_on_alert_ready)
        chaos_execution_id = execution_record.execution_id
        scenario_contract_version = execution_record.scenario_contract_version
        execution_record_final_status = execution_record.final_status
        controller_safe_error_classifications = list(execution_record.safe_error_classifications)
        fault_restoration_attempted = bool(execution_record.restoration_status and execution_record.restoration_status.attempted)
        fault_restoration_succeeded = bool(execution_record.restoration_status and execution_record.restoration_status.succeeded)
        if not fault_restoration_succeeded:
            safe_error_classifications.append("restoration_failed")
        # The precise chaos_recovery_poll_timeout vs. chaos_execution_failed
        # decision needs preflight_after_pass, computed further below --
        # see classify_chaos_execution_outcome() call after the try/finally.

        if "hook_error" in hook_state:
            _print(f"ARGUS-side investigation error (fault already restored): {hook_state['hook_error']}")
            safe_error_classifications.append("argus_investigation_failed")

        alert_payload_sent = hook_state.get("alert_payload_sent")
        final_incident = hook_state.get("final_incident")
        if hook_state.get("approval_result") is not None:
            approval_result = ApprovalResult(**hook_state["approval_result"])

        _print("Running post-run testbed preflight ...")
        preflight_after_pass = _run_testbed_preflight()
        if not preflight_after_pass:
            safe_error_classifications.append("post_run_preflight_failed")

        if final_incident is not None:
            evaluation = _evaluate_final_incident(final_incident)
            if not evaluation["provider_source_summary"].all_real_no_mock:
                safe_error_classifications.append("provider_evidence_missing_or_mock")
            if not evaluation["evidence_id_validation_summary"].all_valid:
                safe_error_classifications.append("evidence_id_validation_failed")
            if not evaluation["grounding_result"].grounding_valid:
                safe_error_classifications.append("grounding_invalid")
            if not evaluation["chaos_match_summary"].overall_real_incident_pass:
                safe_error_classifications.append("chaos_match_failed")
        else:
            safe_error_classifications.append("argus_incident_never_reached_terminal_state")

    except Exception as exc:  # noqa: BLE001 -- top-level orchestration guard; always persist an honest artifact
        _print(f"Run failed: {type(exc).__name__}: {exc}")
        if not safe_error_classifications:
            safe_error_classifications.append("unknown_error")
    finally:
        _print("Shutting down worker/API processes ...")
        _terminate_process(worker_proc)
        _terminate_process(api_proc)
        if api_log_f is not None:
            api_log_f.close()
        if worker_log_f is not None:
            worker_log_f.close()
        if testbed_started:
            _print("Stopping M8.2 testbed ...")
            _stop_testbed()

    argus_status = final_incident.get("status") if final_incident else None
    provider_source_ok = bool(evaluation.get("provider_source_summary") and evaluation["provider_source_summary"].all_real_no_mock)
    evidence_id_ok = bool(evaluation.get("evidence_id_validation_summary") and evaluation["evidence_id_validation_summary"].all_valid)
    final_status = _decide_final_status(argus_status=argus_status, provider_source_ok=provider_source_ok, evidence_id_ok=evidence_id_ok)

    # M8.5.1: decided last, once preflight_after_pass and the controller's
    # own safe_error_classifications are both known, so a benign post-
    # restore recovery-poll timeout (fault injected, ARGUS investigated,
    # restoration succeeded, post-run preflight passed) is never conflated
    # with a real chaos-execution failure. See chaos_execution_classification.py.
    chaos_outcome_classification = classify_chaos_execution_outcome(
        execution_record_final_status=execution_record_final_status,
        restoration_succeeded=fault_restoration_succeeded,
        preflight_after_pass=preflight_after_pass,
        controller_safe_error_classifications=controller_safe_error_classifications,
    )
    if chaos_outcome_classification is not None:
        safe_error_classifications.append(chaos_outcome_classification)

    artifact = RealIncidentRunArtifact(
        run_id=run_id,
        incident_id=INCIDENT_ID,
        scenario_id=SCENARIO_ID,
        scenario_contract_version=scenario_contract_version,
        chaos_execution_id=chaos_execution_id,
        started_at=started_at,
        completed_at=_now_iso(),
        process_separation=process_separation,
        provider_mode=provider_mode,
        alert_payload_sent=alert_payload_sent,
        argus_incident_final_status=argus_status,
        structured_causal_hypothesis=evaluation.get("structured_causal_hypothesis"),
        grounding_result=(
            GroundingResultModel(**evaluation["grounding_result"].to_dict()) if evaluation.get("grounding_result") else None
        ),
        evidence_summary=evaluation.get("evidence_summary"),
        provider_source_summary=(
            ProviderSourceSummaryModel(**evaluation["provider_source_summary"].to_dict())
            if evaluation.get("provider_source_summary")
            else None
        ),
        evidence_id_validation_summary=(
            EvidenceIdValidationSummaryModel(**evaluation["evidence_id_validation_summary"].to_dict())
            if evaluation.get("evidence_id_validation_summary")
            else None
        ),
        chaos_match_summary=(
            ChaosMatchSummaryModel(**evaluation["chaos_match_summary"].to_dict()) if evaluation.get("chaos_match_summary") else None
        ),
        # M8.8 Part A: additive Causal Contract V3 output, when present.
        structured_causal_hypothesis_v3=evaluation.get("structured_causal_hypothesis_v3"),
        structured_causal_status_v3=evaluation.get("structured_causal_status_v3"),
        # M8.8 Part B: bounded, scrubbed real-run traceability.
        evidence_trace=evaluation.get("evidence_trace") or [],
        retrieved_context_trace=evaluation.get("retrieved_context_trace") or [],
        causal_prompt_trace=evaluation.get("causal_prompt_trace"),
        approval_result=approval_result,
        restoration_result=RestorationResult(
            fault_restoration_attempted=fault_restoration_attempted,
            fault_restoration_succeeded=fault_restoration_succeeded,
            preflight_before_pass=preflight_before_pass,
            preflight_after_pass=preflight_after_pass,
        ),
        safe_error_classifications=list(dict.fromkeys(safe_error_classifications)),  # de-duplicated, order-preserving
        log_excerpts=[
            LogExcerpt.bounded("argus_api", _tail_log(API_LOG)),
            LogExcerpt.bounded("argus_worker", _tail_log(WORKER_LOG)),
        ],
        final_status=final_status,
    )
    artifact_path = save_run_artifact(artifact)

    _print(f"Run artifact saved to {artifact_path}")
    print(json.dumps(artifact.model_dump(mode="json"), indent=2, sort_keys=True))
    print(f"\nrun_id={run_id} incident_id={INCIDENT_ID} final_status={final_status}", file=sys.stderr)

    return 0 if final_status == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
