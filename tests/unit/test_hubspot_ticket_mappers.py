import pytest

from swarm.database.repositories.ticket_repository import TicketPriority, TicketStatus
from swarm.integrations.hubspot.mappers import (
    URGENT_TAG,
    build_create_properties,
    build_update_properties,
    to_dto,
)


@pytest.mark.unit
def test_to_dto_maps_stage_and_priority():
    ticket = {
        "id": "10",
        "properties": {
            "subject": "Outage",
            "content": "Service down",
            "hs_pipeline_stage": "3",
            "hs_ticket_priority": "HIGH",
        },
    }
    dto = to_dto(ticket)
    assert dto.status is TicketStatus.IN_PROGRESS
    assert dto.priority is TicketPriority.HIGH


@pytest.mark.unit
def test_urgent_tag_promotes_high_to_urgent():
    ticket = {
        "id": "11",
        "properties": {
            "subject": "Outage",
            "hs_pipeline_stage": "1",
            "hs_ticket_priority": "HIGH",
            "hs_tag_ids": f"infra,{URGENT_TAG}",
        },
    }
    assert to_dto(ticket).priority is TicketPriority.URGENT


@pytest.mark.unit
def test_build_create_properties_tags_urgent_tickets():
    props = build_create_properties(title="Outage", description="x", priority=TicketPriority.URGENT)
    assert props["hs_ticket_priority"] == "HIGH"
    assert props["hs_tag_ids"] == URGENT_TAG


@pytest.mark.unit
def test_build_update_properties_serializes_tag_list():
    props = build_update_properties(status=TicketStatus.CLOSED, tags=["a", "b"])
    assert props["hs_pipeline_stage"] == "4"
    assert props["hs_tag_ids"] == "a,b"
