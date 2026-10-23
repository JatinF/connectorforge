"""In-process connectors. Each call reads and writes only the caller org."""

from connectorforge.errors import GateError
from connectorforge.store import Store

_STATUSES = {"open", "done", "closed"}


def execute(store: Store, tenant_id: str, plugin_id: str, tool: str, arguments: dict) -> dict:
    arguments = arguments or {}
    if plugin_id == "issue-tracker":
        return _issues(store, tenant_id, tool, arguments)
    if plugin_id == "knowledge-search":
        return _docs(store, tenant_id, tool, arguments)
    if plugin_id == "team-calendar":
        return _events(store, tenant_id, tool, arguments)
    if plugin_id == "status-notes":
        return _notes(store, tenant_id, tool, arguments)
    raise GateError("invalid", "tool is not on this plugin")


def _issues(store: Store, tenant_id: str, tool: str, arguments: dict) -> dict:
    if tool == "list_issues":
        return {"issues": store.list_issues(tenant_id)}
    if tool == "get_issue":
        row = store.get_issue(tenant_id, str(arguments.get("issue_id", "")))
        if row is None:
            raise GateError("not_found", "record is not in the caller org")
        return row
    if tool == "create_issue":
        title = str(arguments.get("title", "")).strip()
        if not title:
            raise GateError("invalid", "title is required")
        return store.create_issue(tenant_id, title)
    if tool == "update_issue_status":
        status = str(arguments.get("status", ""))
        if status not in _STATUSES:
            raise GateError("invalid", "status is invalid")
        row = store.update_issue(tenant_id, str(arguments.get("issue_id", "")), status)
        if row is None:
            raise GateError("not_found", "record is not in the caller org")
        return row
    raise GateError("invalid", "tool is not on this plugin")


def _docs(store: Store, tenant_id: str, tool: str, arguments: dict) -> dict:
    if tool == "search_docs":
        return {"docs": store.list_docs(tenant_id, str(arguments.get("query", "")))}
    if tool == "get_doc":
        row = store.get_doc(tenant_id, str(arguments.get("doc_id", "")))
        if row is None:
            raise GateError("not_found", "record is not in the caller org")
        return row
    raise GateError("invalid", "tool is not on this plugin")


def _events(store: Store, tenant_id: str, tool: str, arguments: dict) -> dict:
    if tool == "list_events":
        return {"events": store.list_events(tenant_id)}
    if tool == "get_event":
        row = store.get_event(tenant_id, str(arguments.get("event_id", "")))
        if row is None:
            raise GateError("not_found", "record is not in the caller org")
        return row
    if tool == "create_event":
        title = str(arguments.get("title", "")).strip()
        if not title:
            raise GateError("invalid", "title is required")
        return store.create_event(tenant_id, title)
    raise GateError("invalid", "tool is not on this plugin")


def _notes(store: Store, tenant_id: str, tool: str, arguments: dict) -> dict:
    if tool == "list_notes":
        return {"notes": store.list_notes(tenant_id)}
    raise GateError("invalid", "tool is not on this plugin")
