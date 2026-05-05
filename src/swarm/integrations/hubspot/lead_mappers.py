from datetime import datetime, timezone
from typing import Optional

from swarm.database.repositories.lead_repository import LeadDTO, LeadSource, LeadStatus

STATUS_TO_LIFECYCLESTAGE: dict[LeadStatus, str] = {
    LeadStatus.NEW: "lead",
    LeadStatus.CONTACTED: "marketingqualifiedlead",
    LeadStatus.QUALIFIED: "salesqualifiedlead",
    LeadStatus.CONVERTED: "customer",
    LeadStatus.LOST: "other",
}
LIFECYCLESTAGE_TO_STATUS: dict[str, LeadStatus] = {
    "subscriber": LeadStatus.NEW,
    "lead": LeadStatus.NEW,
    "marketingqualifiedlead": LeadStatus.CONTACTED,
    "salesqualifiedlead": LeadStatus.QUALIFIED,
    "opportunity": LeadStatus.QUALIFIED,
    "customer": LeadStatus.CONVERTED,
    "evangelist": LeadStatus.CONVERTED,
    "other": LeadStatus.LOST,
}

LOST_LEAD_STATUS = "BAD_TIMING"

SOURCE_PROPERTY = "hs_analytics_source"
SOURCE_TO_HUBSPOT: dict[LeadSource, str] = {
    LeadSource.LNKD: "SOCIAL_MEDIA",
    LeadSource.WEB: "DIRECT_TRAFFIC",
    LeadSource.REF: "REFERRALS",
    LeadSource.EVT: "OFFLINE",
    LeadSource.OTH: "OTHER_CAMPAIGNS",
}
HUBSPOT_TO_SOURCE: dict[str, LeadSource] = {
    "SOCIAL_MEDIA": LeadSource.LNKD,
    "ORGANIC_SEARCH": LeadSource.WEB,
    "PAID_SEARCH": LeadSource.WEB,
    "DIRECT_TRAFFIC": LeadSource.WEB,
    "REFERRALS": LeadSource.REF,
    "EMAIL_MARKETING": LeadSource.OTH,
    "OFFLINE": LeadSource.EVT,
    "OTHER_CAMPAIGNS": LeadSource.OTH,
}

CONTACT_PROPS: list[str] = [
    "firstname",
    "lastname",
    "email",
    "company",
    "phone",
    "website",
    "linkedin_url",
    "lifecyclestage",
    "hs_lead_status",
    "hs_analytics_source",
    "notes_last_contacted",
    "createdate",
    "lastmodifieddate",
]


def _parse_hs_datetime(value: Optional[str]) -> datetime:
    if not value:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        return datetime.now(timezone.utc).replace(tzinfo=None)


def _split_name(name: str) -> tuple[str, Optional[str]]:
    parts = name.strip().split(maxsplit=1)
    if not parts:
        return "", None
    if len(parts) == 1:
        return parts[0], None
    return parts[0], parts[1]


def _join_name(first: Optional[str], last: Optional[str]) -> str:
    parts = [p for p in (first, last) if p]
    return " ".join(parts) or "(unnamed)"


def to_dto(hs_contact: dict) -> LeadDTO:
    props = hs_contact.get("properties", {}) or {}
    name = _join_name(props.get("firstname"), props.get("lastname"))

    lifecycle = (props.get("lifecyclestage") or "lead").lower()
    status = LIFECYCLESTAGE_TO_STATUS.get(lifecycle, LeadStatus.NEW)
    if (props.get("hs_lead_status") or "").upper() == LOST_LEAD_STATUS:
        status = LeadStatus.LOST

    source_raw = (props.get("hs_analytics_source") or "").upper()
    source = HUBSPOT_TO_SOURCE.get(source_raw, LeadSource.OTH)

    return LeadDTO(
        id=str(hs_contact.get("id", "")),
        name=name,
        email=props.get("email"),
        company=props.get("company"),
        linkedin_url=props.get("linkedin_url") or props.get("website"),
        phone=props.get("phone"),
        source=source,
        status=status,
        notes=props.get("notes_last_contacted"),
        created_at=_parse_hs_datetime(props.get("createdate") or hs_contact.get("createdAt")),
        updated_at=_parse_hs_datetime(props.get("lastmodifieddate") or hs_contact.get("updatedAt")),
    )


def build_create_properties(
    *,
    name: str,
    email: Optional[str],
    company: Optional[str],
    source: LeadSource,
    notes: Optional[str],
    linkedin_url: Optional[str] = None,
    phone: Optional[str] = None,
) -> dict:
    first, last = _split_name(name)
    props: dict = {
        "firstname": first,
        "lifecyclestage": STATUS_TO_LIFECYCLESTAGE[LeadStatus.NEW],
        SOURCE_PROPERTY: SOURCE_TO_HUBSPOT[source],
    }
    if last:
        props["lastname"] = last
    if email:
        props["email"] = email
    if company:
        props["company"] = company
    if linkedin_url:
        props["linkedin_url"] = linkedin_url
    if phone:
        props["phone"] = phone
    if notes:
        props["notes_last_contacted"] = notes
    return props


def build_update_properties(
    *,
    status: Optional[LeadStatus] = None,
    notes: Optional[str] = None,
) -> dict:
    props: dict = {}
    if status is not None:
        props["lifecyclestage"] = STATUS_TO_LIFECYCLESTAGE[status]
        # Mirror lost state into hs_lead_status so it round-trips on read.
        props["hs_lead_status"] = LOST_LEAD_STATUS if status is LeadStatus.LOST else ""
    if notes is not None:
        props["notes_last_contacted"] = notes
    return props
