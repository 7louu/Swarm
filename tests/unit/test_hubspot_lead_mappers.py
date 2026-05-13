import pytest

from swarm.database.repositories.lead_repository import LeadSource, LeadStatus
from swarm.integrations.hubspot.lead_mappers import (
    build_create_properties,
    build_update_properties,
    to_dto,
)


@pytest.mark.unit
def test_to_dto_parses_full_hubspot_contact():
    contact = {
        "id": "501",
        "properties": {
            "firstname": "Ada",
            "lastname": "Lovelace",
            "email": "ada@example.com",
            "company": "Analytical",
            "phone": "+1",
            "linkedin_url": "https://linkedin.com/in/ada",
            "lifecyclestage": "salesqualifiedlead",
            "hs_analytics_source": "SOCIAL_MEDIA",
            "createdate": "2026-01-01T00:00:00Z",
            "lastmodifieddate": "2026-02-01T00:00:00Z",
        },
    }
    dto = to_dto(contact)
    assert dto.id == "501"
    assert dto.name == "Ada Lovelace"
    assert dto.status is LeadStatus.QUALIFIED
    assert dto.source is LeadSource.LNKD


@pytest.mark.unit
def test_to_dto_marks_lost_when_lead_status_signals_loss():
    contact = {
        "id": "1",
        "properties": {"firstname": "X", "lifecyclestage": "lead", "hs_lead_status": "BAD_TIMING"},
    }
    assert to_dto(contact).status is LeadStatus.LOST


@pytest.mark.unit
def test_build_create_properties_only_includes_provided_fields():
    props = build_create_properties(
        name="Ada Lovelace",
        email=None,
        company=None,
        source=LeadSource.WEB,
        notes=None,
    )
    assert props["firstname"] == "Ada"
    assert props["lastname"] == "Lovelace"
    assert "email" not in props
    assert props["hs_analytics_source"] == "DIRECT_TRAFFIC"


@pytest.mark.unit
def test_build_update_properties_clears_lead_status_when_not_lost():
    props = build_update_properties(status=LeadStatus.QUALIFIED)
    assert props["hs_lead_status"] == ""
    lost = build_update_properties(status=LeadStatus.LOST)
    assert lost["hs_lead_status"] == "BAD_TIMING"
