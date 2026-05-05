from datetime import date, datetime, timezone
from typing import Any, Optional

from swarm.database.repositories.project_repository import JiraLead, ProjectDTO
from swarm.database.repositories.task_repository import (
    JiraAssignee,
    StatusCategory,
    TaskDTO,
    TaskPriority,
)

PRIORITY_TO_JIRA: dict[TaskPriority, str] = {
    TaskPriority.LOW: "Low",
    TaskPriority.MEDIUM: "Medium",
    TaskPriority.HIGH: "High",
    TaskPriority.URGENT: "Highest",
}
JIRA_TO_PRIORITY: dict[str, TaskPriority] = {
    "Lowest": TaskPriority.LOW,
    "Low": TaskPriority.LOW,
    "Medium": TaskPriority.MEDIUM,
    "High": TaskPriority.HIGH,
    "Highest": TaskPriority.URGENT,
}


# Atlassian's status category keys: "new", "indeterminate", "done", "undefined"
def _normalize_status_category(raw: Any) -> StatusCategory:
    key = str(raw or "").lower()
    if key in ("new", "indeterminate", "done", "undefined"):
        return key  # type: ignore[return-value]
    return "undefined"


# Fields to request from Jira issue search/get responses.
ISSUE_FIELDS: list[str] = [
    "summary",
    "description",
    "status",
    "priority",
    "assignee",
    "duedate",
    "project",
    "created",
    "updated",
    "issuetype",
]


# ADF is Atlassian Document Format used by Jira for text fields.
def _text_to_adf(text: str) -> dict:
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": text}] if text else [],
            }
        ],
    }


def _adf_to_text(adf: Any) -> Optional[str]:
    if adf is None:
        return None
    if isinstance(adf, str):
        return adf
    if not isinstance(adf, dict):
        return None
    parts: list[str] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "text" and isinstance(node.get("text"), str):
                parts.append(node["text"])
                return
            if node.get("type") in ("paragraph", "heading"):
                for child in node.get("content") or []:
                    _walk(child)
                parts.append("\n")
                return
            for child in node.get("content") or []:
                _walk(child)
        elif isinstance(node, list):
            for child in node:
                _walk(child)

    _walk(adf)
    out = "".join(parts).strip("\n").rstrip()
    return out or None


def _parse_jira_datetime(value: Optional[str]) -> datetime:
    if not value:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        return datetime.now(timezone.utc).replace(tzinfo=None)


def _parse_due_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _assignee_from_payload(payload: Optional[dict]) -> Optional[JiraAssignee]:
    if not payload:
        return None
    avatars = payload.get("avatarUrls") or {}
    avatar_url = avatars.get("48x48") or avatars.get("32x32") or None
    return JiraAssignee(
        account_id=str(payload.get("accountId") or ""),
        display_name=payload.get("displayName"),
        avatar_url=avatar_url,
    )


def issue_to_dto(issue: dict, cloud_id: str) -> TaskDTO:
    fields = issue.get("fields", {}) or {}
    status = fields.get("status") or {}
    status_name = status.get("name") or "Unknown"
    status_category = _normalize_status_category(((status.get("statusCategory") or {}).get("key")))

    priority_payload = fields.get("priority") or {}
    priority_name = priority_payload.get("name") or "Medium"
    priority = JIRA_TO_PRIORITY.get(priority_name, TaskPriority.MEDIUM)

    project_key = ((fields.get("project") or {}).get("key")) or ""

    return TaskDTO(
        id=str(issue.get("id") or ""),
        key=str(issue.get("key") or ""),
        project_key=project_key,
        title=fields.get("summary") or "(untitled)",
        description=_adf_to_text(fields.get("description")),
        status_name=status_name,
        status_category=status_category,
        priority=priority,
        assignee=_assignee_from_payload(fields.get("assignee")),
        due_date=_parse_due_date(fields.get("duedate")),
        cloud_id=cloud_id,
        created_at=_parse_jira_datetime(fields.get("created")),
        updated_at=_parse_jira_datetime(fields.get("updated")),
    )


def build_create_issue_body(
    *,
    project_key: str,
    title: str,
    description: str,
    priority: TaskPriority,
    assignee_account_id: Optional[str] = None,
    due_date: Optional[date] = None,
) -> dict:
    fields: dict = {
        "project": {"key": project_key.upper()},
        "issuetype": {"name": "Task"},
        "summary": title,
        "description": _text_to_adf(description),
        "priority": {"name": PRIORITY_TO_JIRA[priority]},
    }
    if assignee_account_id:
        fields["assignee"] = {"accountId": assignee_account_id}
    if due_date is not None:
        fields["duedate"] = due_date.isoformat()
    return {"fields": fields}


def build_update_issue_body(
    *,
    title: Optional[str] = None,
    description: Optional[str] = None,
    priority: Optional[TaskPriority] = None,
    assignee_account_id: Optional[str] = None,
    due_date: Optional[date] = None,
) -> dict:
    fields: dict = {}
    if title is not None:
        fields["summary"] = title
    if description is not None:
        fields["description"] = _text_to_adf(description)
    if priority is not None:
        fields["priority"] = {"name": PRIORITY_TO_JIRA[priority]}
    if assignee_account_id is not None:
        # Pass empty string to clear, Jira convention is None to clear via body update;
        # we coerce empty to None.
        fields["assignee"] = {"accountId": assignee_account_id} if assignee_account_id else None
    if due_date is not None:
        fields["duedate"] = due_date.isoformat()
    return {"fields": fields}


def project_to_dto(project: dict, cloud_id: str) -> ProjectDTO:
    lead_payload = project.get("lead") or {}
    lead = None
    if lead_payload:
        avatars = lead_payload.get("avatarUrls") or {}
        lead = JiraLead(
            account_id=str(lead_payload.get("accountId") or ""),
            display_name=lead_payload.get("displayName"),
            avatar_url=avatars.get("48x48") or avatars.get("32x32"),
        )

    description_raw = project.get("description")
    description = description_raw if isinstance(description_raw, str) else _adf_to_text(description_raw)

    return ProjectDTO(
        id=str(project.get("id") or ""),
        key=str(project.get("key") or ""),
        name=project.get("name") or "(untitled)",
        description=description,
        cloud_id=cloud_id,
        lead=lead,
        project_type_key=project.get("projectTypeKey"),
        issue_count=project.get("insight", {}).get("totalIssueCount")
        if isinstance(project.get("insight"), dict)
        else None,
    )
