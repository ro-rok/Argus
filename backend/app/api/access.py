"""Who may use the live investigation API.

Recorded experiments are static files and need none of this. The routes here
start paid model runs, list every stored incident and approve remediations, so
they are closed unless the deployment opts in:

- `ARGUS_LIVE_API_ENABLED=true` opens them.
- `ARGUS_OPERATOR_TOKEN` then requires `Authorization: Bearer <token>`.
- With no token, only a loopback caller outside production is accepted, for
  local development. A deployment behind a proxy must set the token.

Limits are per process. There is one operator, so they are not per user.
"""

from __future__ import annotations

import hmac
import os
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request

from app.services.jobs import RUN_TIMEOUT_SECONDS

LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})
ACTIVE_STATUSES = frozenset({"queued", "investigating"})

_recent_submissions: deque[float] = deque()
_lock = threading.Lock()


def require_operator(request: Request) -> None:
    if os.getenv("ARGUS_LIVE_API_ENABLED", "").strip().lower() != "true":
        raise HTTPException(status_code=403, detail="Live investigation is disabled on this deployment.")
    token = os.getenv("ARGUS_OPERATOR_TOKEN", "")
    if token:
        scheme, _, presented = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(presented.strip().encode(), token.encode()):
            raise HTTPException(status_code=401, detail="An operator token is required.")
        return
    client = request.client.host if request.client else ""
    if client not in LOOPBACK or os.getenv("ARGUS_ENV", "").strip().lower() == "production":
        raise HTTPException(status_code=401, detail="An operator token is required.")


def reset_submission_limit() -> None:
    with _lock:
        _recent_submissions.clear()


async def limit_submissions(repository) -> None:
    """Caps investigations in flight and started per hour, since each one costs money."""
    max_active = int(os.getenv("ARGUS_MAX_ACTIVE_INVESTIGATIONS", "2"))
    per_hour = int(os.getenv("ARGUS_INGEST_PER_HOUR", "10"))
    # A run cannot outlive its timeout, so an older "running" record was cut off
    # by a restart and must not block new ones.
    oldest = (datetime.now(timezone.utc) - timedelta(seconds=RUN_TIMEOUT_SECONDS)).isoformat()
    active = sum(1 for record in await repository.list() if record.status in ACTIVE_STATUSES and record.created_at >= oldest)
    if active >= max_active:
        raise HTTPException(status_code=429, detail="Too many investigations are running.", headers={"Retry-After": "60"})
    with _lock:
        now = time.monotonic()
        while _recent_submissions and now - _recent_submissions[0] >= 3600:
            _recent_submissions.popleft()
        if len(_recent_submissions) >= per_hour:
            raise HTTPException(status_code=429, detail="The hourly investigation limit is reached.", headers={"Retry-After": "600"})
        _recent_submissions.append(now)
