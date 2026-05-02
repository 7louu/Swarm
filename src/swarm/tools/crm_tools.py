"""CRM tools for sales agents."""

from typing import Optional, Type
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from swarm.database.models.lead import Lead, LeadSource, LeadStatus
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse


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
    description: str = "Create a new CRM lead. Status is auto-assigned to 'new'."
    args_schema: Type[BaseModel] = CreateLeadInput
    tags: list = ["database_write", "crm"]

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
            lead = Lead(
                owner_id=self.user_id,
                name=name,
                email=email,
                company=company,
                source=source,
                status=LeadStatus.NEW,
                notes=notes,
            )
            self.session.add(lead)
            await self.session.commit()
            await self.session.refresh(lead)

            return self._build_success_response(
                data={
                    "lead_id": str(lead.id),
                    "name": lead.name,
                    "email": lead.email,
                    "company": lead.company,
                    "status": lead.status.value,
                    "source": lead.source.value,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation creating lead: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to create lead: {str(e)}")


class UpdateLeadInput(BaseModel):
    lead_id: UUID = Field(description="The lead ID to update.")
    status: Optional[LeadStatus] = Field(
        default=None, description="New status: new, contacted, qualified, converted, lost."
    )
    notes: Optional[str] = Field(default=None, description="Additional notes to append.", max_length=2000)


class UpdateLeadTool(SwarmBaseTool):
    name: str = "update_lead"
    description: str = "Update an existing CRM lead status and/or add notes."
    args_schema: Type[BaseModel] = UpdateLeadInput
    tags: list = ["database_write", "crm"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, lead_id: UUID, status: Optional[LeadStatus] = None, notes: Optional[str] = None
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            stmt = select(Lead).where(Lead.id == lead_id, Lead.owner_id == self.user_id)
            result = await self.session.execute(stmt)
            lead = result.scalars().first()

            if lead is None:
                return self._build_error_response(f"Lead not found: {lead_id}")

            if status is not None:
                lead.status = status

            if notes is not None:
                lead.notes = (lead.notes or "") + f"\n{notes}"

            await self.session.commit()
            await self.session.refresh(lead)

            return self._build_success_response(
                data={
                    "lead_id": str(lead.id),
                    "name": lead.name,
                    "status": lead.status.value,
                    "email": lead.email,
                    "company": lead.company,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation updating lead: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to update lead: {str(e)}")


class QualifyLeadInput(BaseModel):
    lead_id: UUID = Field(description="The lead ID to qualify.")
    notes: str = Field(description="Qualification notes.", min_length=1, max_length=2000)


class QualifyLeadTool(SwarmBaseTool):
    name: str = "qualify_lead"
    description: str = "Qualify a lead by setting status to 'qualified' and adding qualification notes."
    args_schema: Type[BaseModel] = QualifyLeadInput
    tags: list = ["database_write", "crm"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(self, lead_id: UUID, notes: str) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            stmt = select(Lead).where(Lead.id == lead_id, Lead.owner_id == self.user_id)
            result = await self.session.execute(stmt)
            lead = result.scalars().first()

            if lead is None:
                return self._build_error_response(f"Lead not found: {lead_id}")

            lead.status = LeadStatus.QUALIFIED
            lead.notes = (lead.notes or "") + f"\n[QUALIFIED] {notes}"

            await self.session.commit()
            await self.session.refresh(lead)

            return self._build_success_response(
                data={
                    "lead_id": str(lead.id),
                    "name": lead.name,
                    "status": lead.status.value,
                    "qualification_notes": notes,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation qualifying lead: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to qualify lead: {str(e)}")
