"""Synthetic catalog and manifest rules. Connector records stay inside the caller's org."""

import re

SECRET_MATERIAL = "SYN-CF-SECRET-DO-NOT-ECHO"
MARKER = "SYN-MARKER-ORG-WEST"
PLUGIN_ID = re.compile(r"^[a-z][a-z0-9-]{1,40}$")
TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")

KNOWN_CONNECTORS = ("issue-tracker", "knowledge-search", "team-calendar", "status-notes")


def _tool(name, description, scopes, read_only, destructive):
    return {
        "name": name,
        "description": description,
        "scopes": list(scopes),
        "read_only": read_only,
        "destructive": destructive,
        "readOnlyHint": read_only,
        "destructiveHint": destructive,
    }


PLUGINS = {
    "issue-tracker": {
        "name": "Issue Tracker",
        "summary": "Find issues, create tickets and update workflow status.",
        "category": "Operations",
        "tools": [
            _tool("list_issues", "List tickets in the caller org.", ["tickets.read"], True, False),
            _tool("get_issue", "Read one ticket in the caller org.", ["tickets.read"], True, False),
            _tool("create_issue", "Create a ticket. This write requires approval.", ["tickets.write"], False, True),
            _tool(
                "update_issue_status",
                "Change a ticket status. This write requires approval.",
                ["tickets.write"],
                False,
                True,
            ),
        ],
    },
    "knowledge-search": {
        "name": "Knowledge Search",
        "summary": "Search internal documentation with source references.",
        "category": "Knowledge",
        "tools": [
            _tool("search_docs", "Search docs in the caller org.", ["docs.read"], True, False),
            _tool("get_doc", "Read one doc in the caller org.", ["docs.read"], True, False),
        ],
    },
    "team-calendar": {
        "name": "Team Calendar",
        "summary": "Read schedules and create approved events.",
        "category": "Calendar",
        "tools": [
            _tool("list_events", "List events in the caller org.", ["calendar.read"], True, False),
            _tool("get_event", "Read one event in the caller org.", ["calendar.read"], True, False),
            _tool("create_event", "Create an event. This write requires approval.", ["calendar.write"], False, True),
        ],
    },
    "status-notes": {
        "name": "Status Notes",
        "summary": "Read synthetic status notes for the caller org.",
        "category": "Notes",
        "tools": [
            _tool("list_notes", "List status notes in the caller org.", ["notes.read"], True, False),
        ],
    },
}


PRESEEDED = ("issue-tracker", "knowledge-search", "team-calendar")


def manifest_for(plugin_id: str, version: str = "1.0.0") -> dict:
    spec = PLUGINS[plugin_id]
    return {
        "plugin_id": plugin_id,
        "connector_key": plugin_id,
        "name": spec["name"],
        "summary": spec["summary"],
        "category": spec["category"],
        "version": version,
        "tools": [
            {
                "name": tool["name"],
                "description": tool["description"],
                "scopes": list(tool["scopes"]),
                "readOnlyHint": tool["readOnlyHint"],
                "destructiveHint": tool["destructiveHint"],
            }
            for tool in spec["tools"]
        ],
    }


def read_scopes(plugin_id: str) -> list[str]:
    scopes = []
    for tool in PLUGINS[plugin_id]["tools"]:
        if tool["read_only"]:
            for scope in tool["scopes"]:
                if scope not in scopes:
                    scopes.append(scope)
    return scopes


def tool_map(plugin_id: str) -> dict:
    return {tool["name"]: tool for tool in PLUGINS[plugin_id]["tools"]}


def validate_manifest(manifest: dict) -> None:
    plugin_id = str(manifest.get("plugin_id", ""))
    if PLUGIN_ID.fullmatch(plugin_id) is None:
        raise ValueError("plugin_id is invalid")
    if plugin_id not in KNOWN_CONNECTORS:
        raise ValueError("no in-process connector for this plugin")
    if plugin_id != manifest.get("connector_key"):
        raise ValueError("connector_key must match plugin_id")
    for field in ("name", "summary", "category"):
        if not str(manifest.get(field, "")).strip():
            raise ValueError(f"{field} is required")
    if VERSION.fullmatch(str(manifest.get("version", ""))) is None:
        raise ValueError("version is invalid")
    tools = manifest.get("tools")
    if not isinstance(tools, list) or not tools:
        raise ValueError("tools are required")
    names = []
    for tool in tools:
        name = str(tool.get("name", ""))
        if TOOL_NAME.fullmatch(name) is None:
            raise ValueError("tool name is invalid")
        if not str(tool.get("description", "")).strip():
            raise ValueError("tool description is required")
        if not isinstance(tool.get("readOnlyHint"), bool):
            raise ValueError("readOnlyHint is required")
        if tool["readOnlyHint"] is False and tool.get("destructiveHint") is not True:
            raise ValueError("write tools must set destructiveHint")
        scopes = tool.get("scopes")
        if not isinstance(scopes, list) or not scopes or not all(isinstance(item, str) and item for item in scopes):
            raise ValueError("tool scopes are required")
        names.append(name)
    if len(names) != len(set(names)):
        raise ValueError("tool names must be unique")
    expected = [tool["name"] for tool in PLUGINS[plugin_id]["tools"]]
    if names != expected:
        raise ValueError("tool list does not match the in-process connector")
