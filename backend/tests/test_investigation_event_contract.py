from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.domain.events import EVENT_TYPES, INVESTIGATION_EVENT_SCHEMA_VERSION, InvestigationEvent, build_event_id, utc_now


def _valid_kwargs(**overrides):
    kwargs = dict(
        event_id="incident:INC-1:event:1",
        incident_id="INC-1",
        sequence=1,
        event_type="investigation.started",
        occurred_at=utc_now(),
        producer="worker",
        node_name=None,
        payload={"service": "checkout-service"},
    )
    kwargs.update(overrides)
    return kwargs


def test_valid_v1_event_accepted():
    event = InvestigationEvent(**_valid_kwargs())
    assert event.schema_version == INVESTIGATION_EVENT_SCHEMA_VERSION == "ARGUS_INVESTIGATION_EVENT_V1"
    assert event.event_type == "investigation.started"


def test_closed_vocabulary_matches_spec_minimum_set():
    assert EVENT_TYPES == {
        "investigation.started",
        "node.started",
        "node.completed",
        "node.failed",
        "node.skipped",
        "tool.call.started",
        "tool.call.completed",
        "tool.call.failed",
        "tool.call.rejected",
        "evidence.recorded",
        "approval.required",
        "approval.resolved",
        "investigation.completed",
        "investigation.failed",
        "investigation.escalated",
    }


def test_unknown_event_type_rejected():
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(event_type="investigation.vibes_shifted"))


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(), full_state={"everything": "leaked"})


def test_event_id_required_and_non_empty():
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(event_id=""))


def test_incident_id_required_and_non_empty():
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(incident_id="   "))


def test_sequence_must_be_positive():
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(sequence=0))
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(sequence=-1))


def test_occurred_at_must_be_utc_aware():
    naive = datetime(2026, 7, 10, 12, 0, 0)
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(occurred_at=naive))

    non_utc_offset = datetime(2026, 7, 10, 12, 0, 0, tzinfo=timezone(timedelta(hours=5)))
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(occurred_at=non_utc_offset))

    utc_aware = datetime(2026, 7, 10, 12, 0, 0, tzinfo=timezone.utc)
    event = InvestigationEvent(**_valid_kwargs(occurred_at=utc_aware))
    assert event.occurred_at == utc_aware


def test_producer_is_restricted_to_closed_taxonomy():
    with pytest.raises(ValidationError):
        InvestigationEvent(**_valid_kwargs(producer="frontend"))


def test_build_event_id_is_deterministic_and_incident_scoped():
    assert build_event_id("INC-42", 7) == "incident:INC-42:event:7"
    assert build_event_id("INC-42", 7) == build_event_id("INC-42", 7)
    assert build_event_id("INC-42", 7) != build_event_id("INC-43", 7)


def test_event_is_frozen():
    event = InvestigationEvent(**_valid_kwargs())
    with pytest.raises(ValidationError):
        event.sequence = 2


def test_payload_defaults_to_empty_dict():
    kwargs = _valid_kwargs()
    del kwargs["payload"]
    event = InvestigationEvent(**kwargs)
    assert event.payload == {}
