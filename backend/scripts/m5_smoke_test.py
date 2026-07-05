"""M5 live smoke test: drives one INC-001 investigation across separate API and ARQ
worker OS processes against real MongoDB Atlas, Redis, Groq, and OpenAI.

Not a pytest suite -- a standalone orchestration script per the M5 spec. Run with:
    .venv\\Scripts\\python.exe backend/scripts/m5_smoke_test.py
"""

import json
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
PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
ARQ_EXE = REPO_ROOT / ".venv" / "Scripts" / "arq.exe"
HOST = "127.0.0.1"
PORT = 8123
BASE_URL = f"http://{HOST}:{PORT}"

API_LOG = REPO_ROOT / "backend" / "scripts" / "_m5_api.log"
WORKER_LOG = REPO_ROOT / "backend" / "scripts" / "_m5_worker.log"

# Unique per run (UTC timestamp + short UUID suffix) so the script is safely rerunnable
# against the same Atlas database -- the API correctly returns 409 for a duplicate
# caller-supplied incident_id, so reusing a fixed ID would break on every rerun.
_RUN_SUFFIX = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"

INC_001_PAYLOAD = {
    "incident_id": f"INC-001-m5-smoke-{_RUN_SUFFIX}",
    "service": "checkout-service",
    "alert_text": "PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min) - service: checkout-service, env: production",
    "symptoms": [
        "5xx error rate on POST /checkout jumped from ~0.3% to ~12%",
        "Errors concentrated on requests containing a promo_code field",
        "Started ~14 minutes after the 09:40 UTC deploy of checkout-service v2.14.0",
        "No corresponding spike in downstream payment-service or DB metrics",
    ],
}


def http_json(method: str, path: str, body: dict | None = None, timeout: float = 15.0):
    url = f"{BASE_URL}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def wait_for_api(timeout: float = 30.0):
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            http_json("GET", "/incidents", timeout=3.0)
            return
        except Exception as e:
            last_error = e
            time.sleep(0.5)
    raise RuntimeError(f"API did not become ready in {timeout}s: {last_error}")


def poll_incident(incident_id: str, want_statuses: set[str], timeout: float, interval: float = 3.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        status_code, body = http_json("GET", f"/incidents/{incident_id}")
        last = body
        if body.get("status") in want_statuses:
            return body
        time.sleep(interval)
    raise TimeoutError(f"Incident {incident_id} did not reach {want_statuses} in {timeout}s; last seen status={last.get('status') if last else None}")


def main():
    report: dict = {}

    api_log_f = open(API_LOG, "w", encoding="utf-8")
    worker_log_f = open(WORKER_LOG, "w", encoding="utf-8")

    print(f"Starting API process on {BASE_URL} ...")
    api_proc = subprocess.Popen(
        [str(PYTHON), "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(PORT)],
        cwd=str(BACKEND_DIR),
        stdout=api_log_f,
        stderr=subprocess.STDOUT,
    )
    report["api_pid"] = api_proc.pid

    worker_proc = None
    try:
        wait_for_api()
        print(f"API ready (pid={api_proc.pid}). Starting ARQ worker process ...")

        worker_proc = subprocess.Popen(
            [str(ARQ_EXE), "app.worker.WorkerSettings"],
            cwd=str(BACKEND_DIR),
            stdout=worker_log_f,
            stderr=subprocess.STDOUT,
        )
        report["worker_pid"] = worker_proc.pid
        assert worker_proc.pid != api_proc.pid, "worker and API must be separate OS processes"
        time.sleep(3.0)  # let arq worker finish startup() (mongo connect) before enqueueing

        print(f"Worker ready (pid={worker_proc.pid}). Ingesting INC-001 ...")
        status_code, ingest_resp = http_json("POST", "/alerts/ingest", INC_001_PAYLOAD)
        print(f"Ingest response ({status_code}): {ingest_resp}")
        report["ingest_response"] = ingest_resp
        incident_id = ingest_resp["incident_id"]

        print("Polling for pending_approval (worker executing initial investigation) ...")
        pre_approval = poll_incident(
            incident_id,
            want_statuses={"pending_approval", "failed", "completed", "escalated"},
            timeout=240,
        )
        report["pre_approval_snapshot"] = {
            "incident_id": pre_approval["incident_id"],
            "thread_id": pre_approval["thread_id"],
            "status": pre_approval["status"],
            "proposed_action": pre_approval.get("proposed_action"),
            "recovery_criteria": pre_approval.get("recovery_criteria"),
            "hypothesis": pre_approval.get("hypothesis"),
            "confidence": pre_approval.get("confidence"),
            "evidence_rounds": pre_approval.get("evidence_rounds"),
        }
        print(f"Pre-approval status: {pre_approval['status']}")

        if pre_approval["status"] != "pending_approval":
            report["blocked_reason"] = (
                f"Investigation did not reach pending_approval (got '{pre_approval['status']}'); "
                "cannot exercise approval-resume path. See worker/API logs."
            )
            print(report["blocked_reason"])
            print(json.dumps(report, indent=2, default=str))
            return

        print("Terminating worker process BEFORE approval to prove cross-process checkpoint resume ...")
        worker_proc.terminate()
        try:
            worker_proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            worker_proc.kill()
            worker_proc.wait(timeout=15)
        report["worker_terminated_before_approval"] = True
        worker_exit_code = worker_proc.returncode
        worker_proc = None
        report["worker_exit_code"] = worker_exit_code

        baseline_value = (pre_approval.get("recovery_criteria") or {}).get("baseline_value")
        threshold = (pre_approval.get("recovery_criteria") or {}).get("threshold")
        threshold_source = (pre_approval.get("recovery_criteria") or {}).get("threshold_source")
        rejected_thresholds = (pre_approval.get("recovery_criteria") or {}).get("rejected_thresholds")
        report["recovery_threshold_source"] = threshold_source
        report["baseline_value"] = baseline_value
        report["threshold"] = threshold
        report["rejected_thresholds"] = rejected_thresholds

        print("Calling approval endpoint via API process only (worker is dead) ...")
        status_code, approve_resp = http_json(
            "POST", f"/incidents/{incident_id}/approve", {"decision": "approved", "reason": "m5-smoke-test"}, timeout=120
        )
        report["approve_call_status_code"] = status_code
        print(f"Approve immediate response status: {approve_resp.get('status')}")

        print("Polling for terminal state ...")
        final = poll_incident(
            incident_id,
            want_statuses={"completed", "escalated", "failed"},
            timeout=180,
        )
        report["final_snapshot"] = {
            "incident_id": final["incident_id"],
            "thread_id": final["thread_id"],
            "status": final["status"],
            "resolution_status": final.get("resolution_status"),
            "trust_level": final.get("trust_level"),
            "execution_result": final.get("execution_result"),
            "recovery_check_result": final.get("recovery_check_result"),
            "recovery_criteria": final.get("recovery_criteria"),
            "evidence_rounds": final.get("evidence_rounds"),
            "hypothesis": final.get("hypothesis"),
        }

        # Invariant checks
        checks = {}
        checks["same_incident_id"] = pre_approval["incident_id"] == final["incident_id"] == incident_id
        checks["same_thread_id"] = pre_approval["thread_id"] == final["thread_id"]
        checks["hypothesis_unchanged_across_resume"] = pre_approval.get("hypothesis") == final.get("hypothesis")
        checks["evidence_rounds_unchanged_across_resume"] = pre_approval.get("evidence_rounds") == final.get("evidence_rounds")
        checks["did_not_restart_from_triage"] = checks["hypothesis_unchanged_across_resume"] and checks["evidence_rounds_unchanged_across_resume"]
        checks["reached_non_pending_terminal_status"] = final["status"] in {"completed", "escalated"}
        checks["worker_process_was_dead_during_resume"] = report["worker_exit_code"] is not None
        report["invariant_checks"] = checks

        cross_process_resume_proven = (
            checks["same_incident_id"]
            and checks["same_thread_id"]
            and checks["did_not_restart_from_triage"]
            and checks["reached_non_pending_terminal_status"]
            and checks["worker_process_was_dead_during_resume"]
        )
        report["cross_process_resume_proven"] = cross_process_resume_proven

        print(json.dumps(report, indent=2, default=str))

    finally:
        if worker_proc is not None and worker_proc.poll() is None:
            worker_proc.terminate()
            try:
                worker_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                worker_proc.kill()
        if api_proc.poll() is None:
            api_proc.terminate()
            try:
                api_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                api_proc.kill()
        api_log_f.close()
        worker_log_f.close()


if __name__ == "__main__":
    main()
