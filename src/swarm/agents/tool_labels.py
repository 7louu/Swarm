TOOL_LABELS: dict[str, str] = {
    "knowledge_search": "Searching knowledge base",
    "create_ticket": "Creating ticket",
    "update_ticket": "Updating ticket",
    "list_tickets": "Fetching tickets",
    "escalate_ticket": "Escalating ticket",
    "list_projects": "Fetching projects",
    "create_project": "Creating project",
    "create_task": "Creating task",
    "update_task": "Updating task",
    "list_tasks": "Fetching tasks",
    "create_lead": "Creating lead",
    "update_lead": "Updating lead",
    "qualify_lead": "Qualifying lead",
    "create_draft": "Creating draft",
    "update_draft": "Updating draft",
    "list_drafts": "Fetching drafts",
    "approve_draft": "Approving draft",
    "publish_draft": "Publishing to LinkedIn",
    "list_schedules": "Fetching schedules",
    "create_schedule": "Creating schedule",
    "finish_turn": "Completing task",
    "request_handoff": "Coordinating with team",
    "create_calendar_event": "Creating calendar event",
    "list_calendar_events": "Fetching calendar events",
}


def get_tool_label(tool_name: str) -> str:
    return TOOL_LABELS.get(tool_name, tool_name.replace("_", " ").title())
