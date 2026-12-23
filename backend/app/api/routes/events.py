"""M10.0: `GET /incidents/{incident_id}/events` -- a resumable Server-Sent
Events projection over the durable `investigation_events` log. Read-only:
this endpoint NEVER appends an event (Law 1 -- "reading or streaming the
event log must never append investigation events"). It is a plain
poll-and-tail loop over `InvestigationEventRepository.list_events()`, not a
second source of truth.

Resume precedence: an explicit `?after_sequence=` query parameter wins if
present; otherwise the standard EventSource `Last-Event-ID` request header
is used (this endpoint's SSE `id:` field carries the event's own `sequence`
integer -- see `_format_sse_event()` -- so a browser's automatic
`Last-Event-ID` echo is directly usable as the resume cursor without any
`event_id` string parsing). Neither present means "stream from the
beginning" (`after_sequence=0`).

Delivery semantics: at-least-once-compatible, duplicate-safe via each
event's stable `event_id`/`sequence` -- NOT exactly-once. A client
reconnecting with a slightly stale cursor may see one or more events it
already processed; it must deduplicate by `event_id` (or treat
`sequence <= last_applied_sequence` as ignorable). See
`app/domain/events.py` for the full delivery-guarantee wording.

No fake/synthetic events are ever written to keep the connection alive --
heartbeats are raw SSE comment lines (`: heartbeat`), which EventSource
parsers ignore entirely and which are never passed through
`InvestigationEventRepository.append_event()`. Connection-lifecycle
occurrences (client connected/disconnected/resumed, heartbeat sent, event
delivered) are transport activity, not investigation execution truth, and
are never persisted as investigation events (Law 1).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from app.api.access import require_operator
from app.api.dependencies import get_incident_repository, get_investigation_event_repository
from app.domain.events import InvestigationEvent
from app.repositories.incidents import IncidentRepository
from app.repositories.investigation_events import InvestigationEventRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/incidents", tags=["events"], dependencies=[Depends(require_operator)])

# Incident statuses after which no further investigation event will ever be
# produced for this incident -- see InvestigationService._terminal_status()/
# mark_failed() in app/services/investigation.py. Once the durable event log
# is fully drained AND the incident record itself is in one of these
# statuses, the stream closes cleanly instead of polling forever.
TERMINAL_INCIDENT_STATUSES = frozenset({"completed", "escalated", "failed"})

POLL_INTERVAL_SECONDS = 0.5
HEARTBEAT_INTERVAL_SECONDS = 15.0
# Bounds server resource use for a single connection (Phase K requirement
# 10) -- an incident stuck mid-investigation forever does not pin an SSE
# worker slot indefinitely. A client that hits this simply reconnects,
# resuming via Last-Event-ID/after_sequence with no lost events, since the
# durable log -- not this connection -- is the source of truth.
MAX_STREAM_SECONDS = 1800.0


def resolve_resume_cursor(request: Request, after_sequence: int | None) -> int:
    if after_sequence is not None:
        return after_sequence
    last_event_id = request.headers.get("last-event-id")
    if last_event_id:
        try:
            return int(last_event_id)
        except ValueError:
            logger.warning("Ignoring non-integer Last-Event-ID header: %r", last_event_id)
            return 0
    return 0


def format_sse_event(event: InvestigationEvent) -> str:
    # `id:` carries the bare sequence integer (the resume cursor), not the
    # `event_id` string -- see this module's docstring. `data:` carries the
    # full envelope, `event_id` included, for client-side deduplication.
    data = json.dumps(event.model_dump(mode="json"), sort_keys=True)
    return f"id: {event.sequence}\nevent: {event.event_type}\ndata: {data}\n\n"


async def stream_events(
    incident_id: str,
    event_repository: InvestigationEventRepository,
    incident_repository: IncidentRepository,
    cursor: int,
    request: Request,
):
    started_at = time.monotonic()
    last_activity = started_at
    while True:
        if await request.is_disconnected():
            return

        events = await event_repository.list_events(incident_id, after_sequence=cursor)
        if events:
            for event in events:
                yield format_sse_event(event)
                cursor = event.sequence
            last_activity = time.monotonic()
            continue

        record = await incident_repository.get_by_id(incident_id)
        if record is not None and record.status in TERMINAL_INCIDENT_STATUSES:
            return

        now = time.monotonic()
        if now - started_at > MAX_STREAM_SECONDS:
            return
        if now - last_activity > HEARTBEAT_INTERVAL_SECONDS:
            yield ": heartbeat\n\n"
            last_activity = now
        await asyncio.sleep(POLL_INTERVAL_SECONDS)


@router.get("/{incident_id}/events")
async def stream_investigation_events(
    incident_id: str,
    request: Request,
    after_sequence: int | None = Query(default=None, ge=0),
    incident_repository: IncidentRepository = Depends(get_incident_repository),
    event_repository: InvestigationEventRepository = Depends(get_investigation_event_repository),
):
    record = await incident_repository.get_by_id(incident_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    cursor = resolve_resume_cursor(request, after_sequence)
    return StreamingResponse(
        stream_events(incident_id, event_repository, incident_repository, cursor, request),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
