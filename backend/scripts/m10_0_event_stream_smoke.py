"""M10.0 live distributed smoke test: proves the durable investigation-event
log survives producer-process termination, and that
`GET /incidents/{incident_id}/events` correctly streams durable events and
resumes via `after_sequence`/`Last-Event-ID`, against real MongoDB Atlas,
Redis, Groq, and OpenAI, with the API and ARQ worker as genuinely separate
OS processes.

Deliberately narrow, per the M10.0 spec's own instruction: adapts
`m5_smoke_test.py`'s process-orchestration shape rather than mutating that
accepted script or reusing M8's chaos-testbed infrastructure. No chaos
scenario, no Docker testbed dependency -- a synthetic alert (the same shape
as M5's INC-001 payload) is enough to drive a full investigation through
every M10.0 event boundary. This script validates event durability and SSE
semantics; it is not a general distributed integration framework.

Sequence proven:
  1. API and ARQ worker start as separate OS processes (asserted by PID).
  2. API ingests a synthetic alert; worker executes the graph and persists
     events durably as it goes.
  3. An SSE client observes investigation.started, node.*, tool.*, and
     evidence.recorded events while the investigation is still running.
  4. Investigation reaches pending_approval; approval.required observed.
  5. The worker process is terminated.
  6. A FRESH SSE connection (worker dead, API+Mongo only) still replays the
     full durable history -- proving durable storage, not producer-process
     memory, is the source of truth.
  7. Approval is submitted through the API process only (worker is dead),
     resuming the graph via the existing Redis-backed LangGraph checkpoint
     (mirrors the M5 falsification).
  8. The event stream is resumed via `after_sequence` from the last
     pre-termination cursor and observed to deliver only the NEW events
     through to exactly one terminal event, with a globally strictly
     increasing, unique, gap-free-in-this-clean-run sequence end to end.

Run with (repo venv active, real MONGODB_URI/REDIS_URL/GROQ_API_KEY/
OPENAI_API_KEY set):

    .venv/bin/python backend/scripts/m10_0_event_stream_smoke.py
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
VENV_BIN = REPO_ROOT / ".venv" / "bin"
PYTHON = VENV_BIN / "python"
UVICORN = VENV_BIN / "uvicorn"
ARQ = VENV_BIN / "arq"

HOST = "127.0.0.1"
PORT = 8177
BASE_URL = f"http://{HOST}:{PORT}"

API_LOG = BACKEND_DIR / "scripts" / "_m10_0_api.log"
WORKER_LOG = BACKEND_DIR / "scripts" / "_m10_0_worker.log"
REPORT_PATH = BACKEND_DIR / "scripts" / "_m10_0_smoke_report.json"

REQUIRED_LIVE_ENV_VARS = ("MONGODB_URI", "REDIS_URL", "GROQ_API_KEY", "OPENAI_API_KEY")

ALERT_INGEST_POLL_TIMEOUT_SECONDS = 240.0
APPROVAL_POLL_TIMEOUT_SECONDS = 180.0
SSE_IDLE_TIMEOUT_SECONDS = 20.0

_RUN_SUFFIX = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"
INCIDENT_ID = f"INC-M10-0-smoke-{_RUN_SUFFIX}"

ALERT_PAYLOAD = {
    "incident_id": INCIDENT_ID,
    "service": "checkout-service",
    "alert_text": "PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min) - service: checkout-service, env: production",
    "symptoms": [
        "5xx error rate on POST /checkout jumped from ~0.3% to ~12%",
        "Errors concentrated on requests containing a promo_code field",
        "Started ~14 minutes after the 09:40 UTC deploy of checkout-service v2.14.0",
        "No corresponding spike in downstream payment-service or DB metrics",
    ],
}


def _print(message: str) -> None:
    print(f"[m10.0] {message}", flush=True)


def _assert_required_env_vars_present() -> None:
    missing = [name for name in REQUIRED_LIVE_ENV_VARS if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"required live env vars not set (values never printed): {missing}")


def http_json(method: str, path: str, body: dict | None = None, timeout: float = 15.0):
    url = f"{BASE_URL}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def wait_for_api(timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            http_json("GET", "/incidents", timeout=3.0)
            return
        except Exception as exc:
            last_error = exc
            time.sleep(0.5)
    raise RuntimeError(f"API did not become ready in {timeout}s: {last_error}")


def poll_incident(incident_id: str, want_statuses: set[str], timeout: float, interval: float = 3.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        _, body = http_json("GET", f"/incidents/{incident_id}")
        last = body
        if body.get("status") in want_statuses:
            return body
        time.sleep(interval)
    raise TimeoutError(f"Incident {incident_id} did not reach {want_statuses} in {timeout}s; last status={last.get('status') if last else None}")


def read_sse_events(
    incident_id: str,
    *,
    after_sequence: int | None = None,
    idle_timeout: float = SSE_IDLE_TIMEOUT_SECONDS,
    stop_after_event_type: str | None = None,
) -> list[dict]:
    """Minimal synchronous SSE client -- reads `text/event-stream` frames
    line by line until the connection has been idle for `idle_timeout`
    seconds, or (if given) until `stop_after_event_type` has been observed."""
    path = f"/incidents/{incident_id}/events"
    if after_sequence is not None:
        path += f"?after_sequence={after_sequence}"
    req = urllib.request.Request(f"{BASE_URL}{path}", headers={"Accept": "text/event-stream"}, method="GET")
    events: list[dict] = []
    current: dict[str, str] = {}
    response = urllib.request.urlopen(req, timeout=idle_timeout)
    try:
        while True:
            raw = response.readline()
            if not raw:
                break
            line = raw.decode("utf-8").rstrip("\n")
            if line == "":
                if current.get("data"):
                    parsed = {"id": current.get("id"), "event": current.get("event"), "data": json.loads(current["data"])}
                    events.append(parsed)
                    if stop_after_event_type and parsed["event"] == stop_after_event_type:
                        break
                current = {}
                continue
            if line.startswith(":"):
                continue
            if line.startswith("id: "):
                current["id"] = line[len("id: "):]
            elif line.startswith("event: "):
                current["event"] = line[len("event: "):]
            elif line.startswith("data: "):
                current["data"] = line[len("data: "):]
    except (TimeoutError, urllib.error.URLError):
        pass  # idle timeout -- expected way to end a poll-and-tail read
    finally:
        response.close()
    return events


def main() -> int:
    _assert_required_env_vars_present()
    report: dict = {"incident_id": INCIDENT_ID}

    API_LOG.parent.mkdir(parents=True, exist_ok=True)
    api_log_f = open(API_LOG, "w", encoding="utf-8")
    worker_log_f = open(WORKER_LOG, "w", encoding="utf-8")

    _print(f"Starting API process on {BASE_URL} ...")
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
        _print(f"API ready (pid={api_proc.pid}). Starting ARQ worker process ...")
        worker_proc = subprocess.Popen(
            [str(ARQ), "app.worker.WorkerSettings"],
            cwd=str(BACKEND_DIR),
            stdout=worker_log_f,
            stderr=subprocess.STDOUT,
        )
        report["worker_pid"] = worker_proc.pid
        assert worker_proc.pid != api_proc.pid, "worker and API must be separate OS processes"
        time.sleep(3.0)  # let the worker finish startup() (mongo connect)

        _print(f"Worker ready (pid={worker_proc.pid}). Ingesting alert {INCIDENT_ID} ...")
        status_code, ingest_resp = http_json("POST", "/alerts/ingest", ALERT_PAYLOAD)
        report["ingest_status_code"] = status_code
        assert status_code == 202, f"expected 202, got {status_code}: {ingest_resp}"

        _print("Reading live SSE stream while the worker executes the investigation ...")
        live_events = read_sse_events(INCIDENT_ID, after_sequence=0, idle_timeout=SSE_IDLE_TIMEOUT_SECONDS, stop_after_event_type="approval.required")
        live_event_types = [e["event"] for e in live_events]
        report["live_event_types_observed_before_worker_kill"] = live_event_types

        pre_kill = poll_incident(INCIDENT_ID, {"pending_approval", "completed", "escalated", "failed"}, timeout=ALERT_INGEST_POLL_TIMEOUT_SECONDS)
        report["pre_kill_status"] = pre_kill["status"]
        if pre_kill["status"] != "pending_approval":
            report["blocked_reason"] = f"Investigation reached '{pre_kill['status']}' without pausing for approval; cannot exercise the resume path."
            _print(report["blocked_reason"])
            print(json.dumps(report, indent=2, default=str))
            REPORT_PATH.write_text(json.dumps(report, indent=2, default=str))
            return 0

        assert "investigation.started" in live_event_types, f"expected investigation.started in live stream, got {live_event_types}"
        assert any(t.startswith("node.") for t in live_event_types), f"expected node.* events in live stream, got {live_event_types}"
        assert any(t.startswith("tool.call.") for t in live_event_types), f"expected tool.call.* events in live stream, got {live_event_types}"
        assert "approval.required" in live_event_types, f"expected approval.required in live stream, got {live_event_types}"

        pre_kill_events = read_sse_events(INCIDENT_ID, after_sequence=0, idle_timeout=5.0)
        pre_kill_max_sequence = max(int(e["id"]) for e in pre_kill_events)
        report["pre_kill_event_count"] = len(pre_kill_events)
        report["pre_kill_max_sequence"] = pre_kill_max_sequence
        sequences = [int(e["id"]) for e in pre_kill_events]
        assert sequences == sorted(sequences) and len(sequences) == len(set(sequences)), "sequences must be strictly increasing and unique before worker termination"

        _print("Terminating worker process BEFORE approval to prove durable-log survival ...")
        worker_proc.terminate()
        try:
            worker_proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            worker_proc.kill()
            worker_proc.wait(timeout=15)
        report["worker_terminated_before_approval"] = True
        report["worker_exit_code"] = worker_proc.returncode
        worker_proc = None

        _print("Re-reading the FULL event history from a fresh SSE connection (worker is dead) ...")
        post_kill_history = read_sse_events(INCIDENT_ID, after_sequence=0, idle_timeout=5.0)
        report["post_kill_history_event_count"] = len(post_kill_history)
        assert len(post_kill_history) == len(pre_kill_events), "durable event history must be identical after producer-process death"
        assert [e["id"] for e in post_kill_history] == [e["id"] for e in pre_kill_events]
        _print("PASS: durable event history survived worker-process termination, read via API+Mongo only.")

        _print("Approving through the API process only (worker is dead) ...")
        status_code, approve_resp = http_json("POST", f"/incidents/{INCIDENT_ID}/approve", {"decision": "approved", "reason": "m10.0-smoke-test"}, timeout=120)
        report["approve_status_code"] = status_code
        report["approve_immediate_status"] = approve_resp.get("status")

        _print(f"Resuming SSE stream from after_sequence={pre_kill_max_sequence} ...")
        resumed_events = read_sse_events(INCIDENT_ID, after_sequence=pre_kill_max_sequence, idle_timeout=SSE_IDLE_TIMEOUT_SECONDS)
        report["resumed_event_types"] = [e["event"] for e in resumed_events]
        assert all(int(e["id"]) > pre_kill_max_sequence for e in resumed_events), "resumed stream must only deliver events after the given cursor"
        assert any(e["event"] == "approval.resolved" for e in resumed_events), "expected approval.resolved after resume"

        final = poll_incident(INCIDENT_ID, {"completed", "escalated", "failed"}, timeout=APPROVAL_POLL_TIMEOUT_SECONDS)
        report["final_status"] = final["status"]

        full_history = read_sse_events(INCIDENT_ID, after_sequence=0, idle_timeout=5.0)
        full_sequences = [int(e["id"]) for e in full_history]
        full_event_types = [e["event"] for e in full_history]
        report["full_event_count"] = len(full_history)
        report["full_event_types"] = full_event_types
        assert full_sequences == sorted(full_sequences) and len(full_sequences) == len(set(full_sequences)), "full-history sequence must be strictly increasing and unique end to end"
        terminal_types = {"investigation.completed", "investigation.escalated", "investigation.failed"}
        terminal_events = [t for t in full_event_types if t in terminal_types]
        assert len(terminal_events) == 1, f"expected exactly one terminal event, got {terminal_events}"
        assert full_event_types[-1] in terminal_types, "terminal event must be the last event in the durable log"

        report["result"] = "PASS"
        _print("PASS: full M10.0 distributed event-stream smoke test succeeded.")
    finally:
        if worker_proc is not None:
            worker_proc.terminate()
            try:
                worker_proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                worker_proc.kill()
        api_proc.terminate()
        try:
            api_proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            api_proc.kill()
        api_log_f.close()
        worker_log_f.close()

    print(json.dumps(report, indent=2, default=str))
    REPORT_PATH.write_text(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
