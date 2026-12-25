"""Authenticated MCP app. The transport under test is in-process ASGI."""

import json

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl

from connectorforge.auth import LabAccessToken, access_from_bearer, actor_from_access
from connectorforge.errors import GateError
from connectorforge.gates import MCP_SERVER_NAME, RESOURCE
from connectorforge.service import Service
from connectorforge.store import Store


class FixtureVerifier:
    """Accepts lab user tokens and install tokens. Every other string is rejected."""

    def __init__(self, store: Store) -> None:
        self.store = store

    async def verify_token(self, token: str) -> LabAccessToken | None:
        return access_from_bearer(self.store, token)


def create_mcp(store: Store) -> FastMCP:
    service = Service(store)
    server = FastMCP(
        MCP_SERVER_NAME,
        instructions="Synthetic org tools. Tokens are fixtures and records stay in the caller org.",
        auth=AuthSettings(
            issuer_url=AnyHttpUrl("http://connectorforge.local"),
            resource_server_url=AnyHttpUrl(RESOURCE),
            required_scopes=[],
        ),
        token_verifier=FixtureVerifier(store),
        # Any other Host header gets 421, which blocks DNS rebinding.
        transport_security=TransportSecuritySettings(
            allowed_hosts=["connectorforge.local", "127.0.0.1:*", "localhost:*"],
            allowed_origins=["http://connectorforge.local", "http://127.0.0.1:*", "http://localhost:*"],
        ),
        json_response=True,
        stateless_http=True,
        log_level="ERROR",
    )

    def actor():
        access = get_access_token()
        if not isinstance(access, LabAccessToken):
            raise ToolError("authentication required")
        return actor_from_access(access)

    def guard(plugin_id: str, tool: str, arguments: dict) -> str:
        try:
            return json.dumps(service.invoke(actor(), plugin_id, tool, arguments))
        except GateError as exc:
            raise ToolError(exc.message) from exc

    @server.tool(
        name="list_issues",
        description="List tickets in the caller org.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    )
    def list_issues() -> str:
        """List tickets in the caller org."""
        return guard("issue-tracker", "list_issues", {})

    @server.tool(
        name="get_issue",
        description="Read one ticket in the caller org.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    )
    def get_issue(issue_id: str) -> str:
        """Read one ticket in the caller org."""
        return guard("issue-tracker", "get_issue", {"issue_id": issue_id})

    @server.tool(
        name="create_issue",
        description="Create a ticket. This write requires approval.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True),
    )
    def create_issue(title: str) -> str:
        """Create a ticket. This write requires approval."""
        return guard("issue-tracker", "create_issue", {"title": title})

    @server.tool(
        name="update_issue_status",
        description="Change a ticket status. This write requires approval.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True),
    )
    def update_issue_status(issue_id: str, status: str) -> str:
        """Change a ticket status. This write requires approval."""
        return guard("issue-tracker", "update_issue_status", {"issue_id": issue_id, "status": status})

    @server.tool(
        name="search_docs",
        description="Search docs in the caller org.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    )
    def search_docs(query: str = "") -> str:
        """Search docs in the caller org."""
        return guard("knowledge-search", "search_docs", {"query": query})

    @server.tool(
        name="get_doc",
        description="Read one doc in the caller org.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    )
    def get_doc(doc_id: str) -> str:
        """Read one doc in the caller org."""
        return guard("knowledge-search", "get_doc", {"doc_id": doc_id})

    @server.tool(
        name="list_events",
        description="List events in the caller org.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    )
    def list_events() -> str:
        """List events in the caller org."""
        return guard("team-calendar", "list_events", {})

    @server.tool(
        name="get_event",
        description="Read one event in the caller org.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    )
    def get_event(event_id: str) -> str:
        """Read one event in the caller org."""
        return guard("team-calendar", "get_event", {"event_id": event_id})

    @server.tool(
        name="create_event",
        description="Create an event. This write requires approval.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True),
    )
    def create_event(title: str) -> str:
        """Create an event. This write requires approval."""
        return guard("team-calendar", "create_event", {"title": title})

    @server.tool(
        name="list_notes",
        description="List status notes in the caller org.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
    )
    def list_notes() -> str:
        """List status notes in the caller org."""
        return guard("status-notes", "list_notes", {})

    return server
