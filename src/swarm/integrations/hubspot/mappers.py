from datetime import datetime, timezone
from typing import Any, Optional

from swarm.database.repositories.ticket_repository import TicketDTO, TicketPriority, TicketStatus

STATUS_TO_HUBSPOT_STAGE: dict[TicketStatus, str] = {
    TicketStatus.OPEN: "1",
    TicketStatus.IN_PROGRESS: "3",
    TicketStatus.RESOLVED: "4",
    TicketStatus.CLOSED: "4",
}
HUBSPOT_STAGE_TO_STATUS: dict[str, TicketStatus] = {
    "1": TicketStatus.OPEN,
    "2": TicketStatus.OPEN,
    "3": TicketStatus.IN_PROGRESS,
    "4": TicketStatus.CLOSED,
}

PRIORITY_TO_HUBSPOT: dict[TicketPriority, str] = {
    TicketPriority.LOW: "LOW",
    TicketPriority.MEDIUM: "MEDIUM",
    TicketPriority.HIGH: "HIGH",
    TicketPriority.URGENT: "HIGH",
}
HUBSPOT_TO_PRIORITY: dict[str, TicketPriority] = {
    "LOW": TicketPriority.LOW,
    "MEDIUM": TicketPriority.MEDIUM,
    "HIGH": TicketPriority.HIGH,
}

URGENT_TAG = "swarm:urgent"
DEFAULT_PIPELINE = "0"

TICKET_PROPS: list[str] = [
    "subject",
    "content",
    "hs_pipeline",
    "hs_pipeline_stage",
    "hs_ticket_priority",
    "hs_tag_ids",
    "hubspot_owner_id",
    "createdate",
    "hs_lastmodifieddate",
]


def _parse_hs_datetime(value: Optional[str]) -> datetime:
    if not value:
        return lambda: datetime.now(timezone.utc)
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        return lambda: datetime.now(timezone.utc)


def _parse_tags(raw: Any) -> list[str]:
    if raw is None or raw == "":
        return []
    if isinstance(raw, list):
        return [str(item) for item in raw if item]
    return [tag.strip() for tag in str(raw).split(",") if tag.strip()]


def to_dto(hs_ticket: dict) -> TicketDTO:
    props = hs_ticket.get("properties", {}) or {}
    tags = _parse_tags(props.get("hs_tag_ids"))

    stage = props.get("hs_pipeline_stage") or "1"
    status = HUBSPOT_STAGE_TO_STATUS.get(str(stage), TicketStatus.OPEN)

    hs_priority = (props.get("hs_ticket_priority") or "MEDIUM").upper()
    priority = HUBSPOT_TO_PRIORITY.get(hs_priority, TicketPriority.MEDIUM)
    if priority is TicketPriority.HIGH and URGENT_TAG in tags:
        priority = TicketPriority.URGENT

    return TicketDTO(
        id=str(hs_ticket.get("id", "")),
        title=props.get("subject") or "(untitled)",
        description=props.get("content"),
        status=status,
        priority=priority,
        assigned_to=props.get("hubspot_owner_id"),
        due_date=None,
        tags=tags,
        created_at=_parse_hs_datetime(props.get("createdate") or hs_ticket.get("createdAt")),
        updated_at=_parse_hs_datetime(props.get("hs_lastmodifieddate") or hs_ticket.get("updatedAt")),
    )


def build_create_properties(*, title: str, description: str, priority: TicketPriority) -> dict:
    props: dict = {
        "subject": title,
        "content": description,
        "hs_pipeline": DEFAULT_PIPELINE,
        "hs_pipeline_stage": STATUS_TO_HUBSPOT_STAGE[TicketStatus.OPEN],
        "hs_ticket_priority": PRIORITY_TO_HUBSPOT[priority],
    }
    if priority is TicketPriority.URGENT:
        props["hs_tag_ids"] = URGENT_TAG
    return props


def build_update_properties(
    *,
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    description: Optional[str] = None,
    tags: Optional[list[str]] = None,
) -> dict:
    props: dict = {}
    if status is not None:
        props["hs_pipeline_stage"] = STATUS_TO_HUBSPOT_STAGE[status]
    if priority is not None:
        props["hs_ticket_priority"] = PRIORITY_TO_HUBSPOT[priority]
    if description is not None:
        props["content"] = description
    if tags is not None:
        props["hs_tag_ids"] = ",".join(tags)
    return props
