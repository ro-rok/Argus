"""M11 correction pass: combined single-Render-Web-Service launcher.

ARGUS is currently a low-traffic portfolio/demo application, so the initial
Render deployment runs the FastAPI API and the ARQ worker as two OS child
processes inside ONE Render Web Service, instead of two separately-scaled
Render services. This script is the supervisor for that arrangement -- it
is an additional deployment entry point, not a replacement for either
standalone command:

    uvicorn app.main:app --host 0.0.0.0 --port $PORT
    arq app.worker.WorkerSettings

Both remain valid and unchanged, so ARGUS can be split back into two
independently-scaled Render services later with zero application changes.

Why a supervisor is required at all (not `cmd1 & cmd2`): a bare
shell-backgrounded worker can die silently while uvicorn (and therefore
Render's HTTP health check) stays green, leaving submitted investigations
queued forever with no visible failure. This launcher instead ties the two
processes' fates together: if either child exits for any reason other than
this launcher's own shutdown, the sibling is terminated and the launcher
exits nonzero, so Render's own process supervisor restarts the whole
service rather than leaving a half-dead deployment running.

Explicitly out of scope for this launcher: LangGraph investigation
execution still runs only inside the ARQ worker child (via
`app/worker.py::run_investigation_job`) or, for approval resume, inside the
FastAPI child's own request handler (`InvestigationService.approve`) --
this script does not change, wrap, or move that execution. It only
supervises the two existing entry points as sibling OS processes.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

CHILD_POLL_INTERVAL_SECONDS = 0.5
CHILD_SHUTDOWN_TIMEOUT_SECONDS = 15.0


def uvicorn_command(port: str) -> list[str]:
    return [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", port]


def arq_command() -> list[str]:
    return [sys.executable, "-m", "arq", "app.worker.WorkerSettings"]


class ServiceSupervisor:
    """Starts named child commands and ties their fates together.

    `popen` is injectable so tests can supervise trivial stand-in
    subprocesses (e.g. `python -c "..."`) instead of the real uvicorn/arq
    commands -- no real Mongo/Redis/Groq/OpenAI/ARQ infrastructure is ever
    required to exercise this class's supervision logic.
    """

    def __init__(self, children: list[tuple[str, list[str]]], popen=subprocess.Popen):
        self._commands = children
        self._popen = popen
        self._procs: dict[str, subprocess.Popen] = {}
        self._shutting_down = False

    def start(self) -> None:
        for name, command in self._commands:
            self._procs[name] = self._popen(command)

    def terminate_all(self, *_signal_args) -> None:
        """Signal handler and shutdown entry point: stop every still-running
        child. Idempotent -- safe to call multiple times (once from a
        signal, once from the unexpected-exit path)."""
        self._shutting_down = True
        for proc in self._procs.values():
            if proc.poll() is None:
                proc.terminate()

    def _wait_for_shutdown(self) -> None:
        for proc in self._procs.values():
            try:
                proc.wait(timeout=CHILD_SHUTDOWN_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    def run(self) -> int:
        """Blocks until both children have stopped. Returns 0 only for a
        deliberate shutdown (this launcher's own SIGTERM/SIGINT); any
        unexpected child exit returns nonzero so Render restarts the whole
        service."""
        previous_sigterm = signal.signal(signal.SIGTERM, self.terminate_all)
        previous_sigint = signal.signal(signal.SIGINT, self.terminate_all)
        exit_code = 0
        try:
            while not self._shutting_down:
                for name, proc in self._procs.items():
                    code = proc.poll()
                    if code is not None:
                        print(
                            f"run_render_service: '{name}' exited unexpectedly with code {code}; terminating sibling process(es)",
                            file=sys.stderr,
                        )
                        exit_code = code if code != 0 else 1
                        self.terminate_all()
                        break
                else:
                    time.sleep(CHILD_POLL_INTERVAL_SECONDS)
                    continue
                break
        finally:
            self._wait_for_shutdown()
            signal.signal(signal.SIGTERM, previous_sigterm)
            signal.signal(signal.SIGINT, previous_sigint)
        return exit_code


def main() -> int:
    port = os.environ.get("PORT", "8000")
    children = [("api", uvicorn_command(port))]
    if os.environ.get("REDIS_URL", "").strip():
        children.append(("worker", arq_command()))
    else:
        # The worker cannot run without Redis, and its exit would stop the API.
        print("run_render_service: REDIS_URL is not set; starting the API only. New investigations are refused.",
              file=sys.stderr)
    supervisor = ServiceSupervisor(children)
    supervisor.start()
    return supervisor.run()


if __name__ == "__main__":
    sys.exit(main())
