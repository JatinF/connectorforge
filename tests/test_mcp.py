"""In-process MCP transport with fixture bearers."""

import json
import logging

import anyio
import httpx
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from connectorforge.auth import actor_from_token
from connectorforge.catalog import MARKER, SECRET_MATERIAL
from connectorforge.mcp_server import create_mcp
from connectorforge.service import Service

logging.getLogger("mcp").setLevel(logging.CRITICAL)


def _factory(app):
    def factory(headers=None, timeout=None, auth=None):
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://connectorforge.local",
            headers=headers,
            timeout=timeout,
            auth=auth,
        )

    return factory


async def _call(store, token, name, arguments):
    server = create_mcp(store)
    app = server.streamable_http_app()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with server.session_manager.run():
        async with streamablehttp_client(
            "http://connectorforge.local/mcp",
            headers=headers,
            httpx_client_factory=_factory(app),
            terminate_on_close=False,
        ) as (read, write, _session_id):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                result = await session.call_tool(name, arguments)
                return listed, result


def test_missing_and_unknown_bearers_are_rejected(store):
    async def scenario():
        server = create_mcp(store)
        app = server.streamable_http_app()
        async with server.session_manager.run():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://connectorforge.local",
            ) as client:
                payload = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
                missing = await client.post("/mcp", json=payload)
                unknown = await client.post("/mcp", headers={"Authorization": "Bearer not-a-token"}, json=payload)
        assert missing.status_code == 401
        assert unknown.status_code == 401

    anyio.run(scenario)


def test_annotations_and_tenant_tool_call(store):
    Service(store).install(actor_from_token("dev-member-north"), "issue-tracker", None)

    async def scenario():
        listed, result = await _call(store, "dev-member-north", "list_issues", {})
        by_name = {tool.name: tool for tool in listed.tools}
        assert by_name["list_issues"].annotations.readOnlyHint is True
        assert by_name["create_issue"].annotations.readOnlyHint is False
        assert by_name["create_issue"].annotations.destructiveHint is True
        assert by_name["update_issue_status"].annotations.destructiveHint is True
        assert result.isError is False
        body = json.loads(result.content[0].text)
        assert body["output"]["issues"][0]["issue_id"] == "SYN-ISSUE-101"
        assert MARKER not in result.content[0].text
        assert SECRET_MATERIAL not in result.content[0].text
        _listed, missing = await _call(store, "dev-member-north", "get_issue", {"issue_id": "SYN-ISSUE-901"})
        assert missing.isError is True
        assert "not in the caller org" in missing.content[0].text
        assert MARKER not in missing.content[0].text
        _listed, write = await _call(store, "dev-member-north", "create_issue", {"title": "Synthetic ticket"})
        assert write.isError is True
        assert "missing scope tickets.write" in write.content[0].text

    anyio.run(scenario)
