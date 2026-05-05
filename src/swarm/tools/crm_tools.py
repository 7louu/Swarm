"""CRM tools for sales agents (HubSpot Contacts-backed)."""

from typing import Optional, Type

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from swarm.database.repositories.lead_repository import (
    HubspotLeadRepository,
    LeadSource,
    LeadStatus,
    make_lead_repository,
)
from swarm.database.repositories.ticket_repository import HubspotNotConnectedError
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse

_NOT_CONNECTED_MESSAGE = "HubSpot is not connected. Open Studio > Integrations and connect HubSpot to manage leads."


async def _build_repo(tool: SwarmBaseTool) -> HubspotLeadRepository:
    return await make_lead_repository(tool.user_id, tool.session, tool.hubspot_client)


class CreateLeadInput(BaseModel):
    name: str = Field(description="Lead's full name.", min_length=1, max_length=255)
    email: Optional[EmailStr] = Field(default=None, description="Lead's email address.", max_length=255)
    company: Optional[str] = Field(default=None, description="Lead's company name.", max_length=255)
    source: LeadSource = Field(
        default=LeadSource.OTH, description="Lead source: linkedin, website, referral, event, other."
    )
    notes: Optional[str] = Field(default=None, description="Additional notes about the lead.", max_length=2000)


class CreateLeadTool(SwarmBaseTool):
    name: str = "create_lead"
    description: str = "Create a new lead in HubSpot. Status is auto-assigned to 'new'."
    args_schema: Type[BaseModel] = CreateLeadInput
    tags: list = ["hubspot_write", "crm"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        name: str,
        email: Optional[str] = None,
        company: Optional[str] = None,
        source: LeadSource = LeadSource.OTH,
        notes: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = await _build_repo(self)
            lead = await repo.create(
                name=name,
                email=email,
                company=company,
                source=source,
                notes=notes,
            )
            return self._build_success_response(
                data={
                    "lead_id": lead.id,
                    "name": lead.name,
                    "email": lead.email,
                    "company": lead.company,
                    "status": lead.status.value,
                    "source": lead.source.value,
                }
            )
        except HubspotNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to create lead: {e}")


class UpdateLeadInput(BaseModel):
    lead_id: str = Field(description="The HubSpot contact (lead) ID to update.")
    status: Optional[LeadStatus] = Field(
        default=None, description="New status: new, contacted, qualified, converted, lost."
    )
    notes: Optional[str] = Field(default=None, description="Additional notes to append.", max_length=2000)


class UpdateLeadTool(SwarmBaseTool):
    name: str = "update_lead"
    description: str = "Update an existing HubSpot lead status and/or add notes."
    args_schema: Type[BaseModel] = UpdateLeadInput
    tags: list = ["hubspot_write", "crm"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, lead_id: str, status: Optional[LeadStatus] = None, notes: Optional[str] = None
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = await _build_repo(self)
            lead = await repo.update(lead_id, status=status, notes_to_append=notes)
            if lead is None:
                return self._build_error_response(f"Lead not found: {lead_id}")

            return self._build_success_response(
                data={
                    "lead_id": lead.id,
                    "name": lead.name,
                    "status": lead.status.value,
                    "email": lead.email,
                    "company": lead.company,
                }
            )
        except HubspotNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to update lead: {e}")


class QualifyLeadInput(BaseModel):
    lead_id: str = Field(description="The HubSpot contact (lead) ID to qualify.")
    notes: str = Field(description="Qualification notes.", min_length=1, max_length=2000)


class QualifyLeadTool(SwarmBaseTool):
    name: str = "qualify_lead"
    description: str = "Qualify a lead by setting status to 'qualified' and adding qualification notes."
    args_schema: Type[BaseModel] = QualifyLeadInput
    tags: list = ["hubspot_write", "crm"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(self, lead_id: str, notes: str) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = await _build_repo(self)
            lead = await repo.qualify(lead_id, reason=notes)
            if lead is None:
                return self._build_error_response(f"Lead not found: {lead_id}")

            return self._build_success_response(
                data={
                    "lead_id": lead.id,
                    "name": lead.name,
                    "status": lead.status.value,
                    "qualification_notes": notes,
                }
            )
        except HubspotNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to qualify lead: {e}")
