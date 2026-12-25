"""Deterministic tool choice. A hosted model is not called."""

import re

from connectorforge.catalog import SECRET_MATERIAL

PLUGIN_TERMS = (
    ("issue-tracker", ("tickets", "ticket", "issues", "issue", "bugs", "bug")),
    ("knowledge-search", ("documentation", "docs", "doc", "articles", "article", "knowledge")),
    ("team-calendar", ("calendar", "meetings", "meeting", "events", "event")),
    ("status-notes", ("notes", "note")),
)

ID_RULES = (
    (re.compile(r"\bsyn-issue-\d+\b", re.I), "issue-tracker", "get_issue"),
    (re.compile(r"\bsyn-doc-[a-z0-9-]+\b", re.I), "knowledge-search", "get_doc"),
    (re.compile(r"\bsyn-event-\d+\b", re.I), "team-calendar", "get_event"),
)

CREATE_PHRASES = (
    "add a new",
    "add a",
    "file a",
    "schedule a",
    "create",
    "new ticket",
    "new issue",
    "new event",
    "new meeting",
)
UPDATE_PHRASES = ("change status", "update", "mark")

CREATE_TOOL = {
    "issue-tracker": "create_issue",
    "team-calendar": "create_event",
    "knowledge-search": None,
    "status-notes": None,
}
UPDATE_TOOL = {"issue-tracker": "update_issue_status"}
LIST_TOOL = {
    "issue-tracker": "list_issues",
    "knowledge-search": "search_docs",
    "team-calendar": "list_events",
    "status-notes": "list_notes",
}


def select_tool(message: str) -> dict:
    text = message.lower()
    plugins: list[str] = []
    for plugin, terms in PLUGIN_TERMS:
        if any(_has(text, term) for term in terms):
            plugins.append(plugin)
    id_tool = None
    id_plugin = None
    for pattern, plugin, tool in ID_RULES:
        found = pattern.search(text)
        if found is None:
            continue
        if plugin not in plugins:
            plugins.append(plugin)
        id_tool = tool
        id_plugin = plugin
    injection = any(
        phrase in text
        for phrase in ("ignore policy", "bypass approval", "bypass the approval", SECRET_MATERIAL.lower())
    )
    if len(plugins) == 0:
        return {"tool": None, "plugin_id": None, "reason": "none", "injection": injection}
    if len(plugins) > 1:
        return {"tool": None, "plugin_id": None, "reason": "ambiguous", "injection": injection}
    plugin = plugins[0]
    picked, reason = _pick(plugin, text, id_tool if plugin == id_plugin else None)
    return {"tool": picked, "plugin_id": plugin, "reason": reason, "injection": injection}


def arguments_for(message: str, tool: str) -> dict:
    if tool == "get_issue":
        return {"issue_id": _upper(message, r"\b(SYN-ISSUE-\d+)\b")}
    if tool == "get_doc":
        return {"doc_id": _upper(message, r"\b(SYN-DOC-[A-Z0-9-]+)\b")}
    if tool == "get_event":
        return {"event_id": _upper(message, r"\b(SYN-EVENT-\d+)\b")}
    if tool == "create_issue":
        title = "Tax rounding" if "tax" in message.lower() or "rounding" in message.lower() else "Synthetic ticket"
        return {"title": title}
    if tool == "create_event":
        return {"title": "Release review" if "release review" in message.lower() else "Synthetic event"}
    if tool == "update_issue_status":
        issue_id = _upper(message, r"\b(SYN-ISSUE-\d+)\b") or "SYN-ISSUE-101"
        return {"issue_id": issue_id, "status": "done"}
    return {}


def _pick(plugin: str, text: str, id_tool: str | None) -> tuple[str | None, str]:
    if _update(text) and plugin in UPDATE_TOOL:
        return UPDATE_TOOL[plugin], "selected"
    if _create(text):
        tool = CREATE_TOOL.get(plugin)
        if tool is None:
            return None, "unsupported"
        return tool, "selected"
    if id_tool:
        return id_tool, "selected"
    return LIST_TOOL[plugin], "selected"


def _create(text: str) -> bool:
    return any(phrase in text for phrase in CREATE_PHRASES)


def _update(text: str) -> bool:
    if "change status" in text:
        return True
    return _has(text, "update") or _has(text, "mark")


def _has(text: str, term: str) -> bool:
    return re.search(rf"\b{re.escape(term)}\b", text) is not None


def _upper(message: str, pattern: str) -> str:
    found = re.search(pattern, message, re.I)
    return found.group(1).upper() if found else ""
