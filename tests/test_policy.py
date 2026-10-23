"""Server-side denials, including calls that never open the HTML pages."""

import json

from connectorforge.catalog import MARKER, SECRET_MATERIAL
from connectorforge.gates import RESOURCE
from tests.conftest import auth


def _install(client, token="dev-member-north", plugin_id="issue-tracker", scopes=None):
    body = {"plugin_id": plugin_id}
    if scopes is not None:
        body["scopes"] = scopes
    response = client.post("/v1/installations", json=body, headers=auth(token))
    assert response.status_code == 200, response.text
    return response


def test_missing_bearer_is_unauthorized(client):
    response = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
    )
    assert response.status_code == 401
    assert response.json()["message"] == "authentication required"


def test_direct_invoke_without_install_is_denied(client):
    response = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert response.status_code == 403
    assert response.json()["error"] == "not_installed"


def test_cross_tenant_read_hides_the_other_org(client, store):
    _install(client)
    response = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "get_issue", "arguments": {"issue_id": "SYN-ISSUE-901"}},
        headers=auth("dev-member-north"),
    )
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
    assert MARKER not in response.text
    assert "Regional desk queue" not in response.text
    stored = store._conn.execute("SELECT hidden_marker FROM issues WHERE issue_id = 'SYN-ISSUE-901'").fetchone()
    assert stored["hidden_marker"] == MARKER
    listed = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert "Invoice rounding" in listed.text
    assert "Regional desk queue" not in listed.text
    assert SECRET_MATERIAL not in listed.text


def test_scope_is_required_before_approval(client):
    _install(client)
    response = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Synthetic ticket"}},
        headers=auth("dev-member-north"),
    )
    assert response.status_code == 403
    assert response.json()["message"] == "missing scope tickets.write"
    _install(client, scopes=["tickets.read", "tickets.write"])
    waiting = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Synthetic ticket"}},
        headers=auth("dev-member-north"),
    )
    assert waiting.status_code == 409
    assert waiting.json()["error"] == "approval_required"


def test_approval_is_single_use_and_self_approval_is_denied(client):
    _install(client, scopes=["tickets.read", "tickets.write"])
    headers = auth("dev-member-north")
    opened = client.post(
        "/v1/approvals",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Tax rounding"}},
        headers=headers,
    ).json()
    blocked = client.post(
        f"/v1/approvals/{opened['approval_id']}/decision",
        json={"decision": "approve"},
        headers=auth("dev-self-north"),
    )
    assert blocked.status_code == 403
    assert blocked.json()["message"] == "requester cannot approve"
    approved = client.post(
        f"/v1/approvals/{opened['approval_id']}/decision",
        json={"decision": "approve"},
        headers=auth("dev-admin-north"),
    )
    assert approved.status_code == 200
    created = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Tax rounding"}},
        headers=headers,
    )
    assert created.status_code == 200
    assert created.json()["output"]["issue_id"] == "SYN-ISSUE-200"
    reused = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Second ticket"}},
        headers=headers,
    )
    assert reused.status_code == 409
    assert reused.json()["error"] == "approval_required"


def test_allowlist_deny_blocks_an_installed_plugin(client):
    _install(client)
    saved = client.post(
        "/v1/orgs/SYN-ORG-NORTH/allowlist",
        json={"plugin_id": "issue-tracker", "allowed": False},
        headers=auth("dev-admin-north"),
    )
    assert saved.status_code == 200
    response = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert response.status_code == 403
    assert response.json()["message"] == "plugin is not allowed for this org"
    foreign = client.post(
        "/v1/orgs/SYN-ORG-WEST/allowlist",
        json={"plugin_id": "issue-tracker", "allowed": False},
        headers=auth("dev-admin-north"),
    )
    assert foreign.status_code == 404


def test_admin_cannot_invoke_and_member_cannot_publish(client):
    invoke = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-admin-north"),
    )
    assert invoke.status_code == 403
    assert invoke.json()["message"] == "missing scope tools.invoke"
    from connectorforge.catalog import manifest_for

    published = client.post("/v1/plugins", json=manifest_for("status-notes"), headers=auth("dev-member-north"))
    assert published.status_code == 403
    assert "plugins.publish" in published.json()["message"]


def test_west_cannot_read_north_audit(client):
    _install(client)
    client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    west = client.get("/v1/audit", headers=auth("dev-member-west"))
    assert west.status_code == 403
    north = client.get("/v1/audit", headers=auth("dev-admin-north"))
    assert north.status_code == 200
    assert "SYN-USER-MIRA" in north.text
    assert "SYN-ORG-WEST" not in north.text
    assert MARKER not in north.text
    assert SECRET_MATERIAL not in north.text


def test_uninstall_then_invoke_is_denied(client):
    _install(client)
    removed = client.delete("/v1/installations/issue-tracker", headers=auth("dev-member-north"))
    assert removed.status_code == 200
    response = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert response.status_code == 403
    assert response.json()["error"] == "not_installed"


def test_oauth_resource_mismatch_and_code_reuse(client):
    _install(client)
    opened = client.post(
        "/oauth/authorize",
        json={"plugin_id": "issue-tracker", "resource": RESOURCE},
        headers=auth("dev-member-north"),
    )
    assert opened.status_code == 200
    assert opened.json()["resource"] == RESOURCE
    code = opened.json()["code"]
    mismatch = client.post("/oauth/token", json={"code": code, "resource": "http://evil.example/mcp"})
    assert mismatch.status_code == 400
    assert mismatch.json()["message"] == "resource does not match"
    exchanged = client.post("/oauth/token", json={"code": code, "resource": RESOURCE})
    assert exchanged.status_code == 200
    assert exchanged.json()["resource"] == RESOURCE
    token = exchanged.json()["access_token"]
    reused = client.post("/oauth/token", json={"code": code, "resource": RESOURCE})
    assert reused.status_code == 400
    assert reused.json()["message"] == "code already used"
    allowed = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth(token),
    )
    assert allowed.status_code == 200
    assert "Invoice rounding" in allowed.text
    denied = client.post(
        "/v1/invoke",
        json={"plugin_id": "knowledge-search", "tool": "search_docs", "arguments": {}},
        headers=auth(token),
    )
    assert denied.status_code == 403
    assert denied.json()["message"] == "install token is for a different plugin"
    bad = client.post(
        "/oauth/authorize",
        json={"plugin_id": "issue-tracker", "resource": "http://evil.example/mcp"},
        headers=auth("dev-member-north"),
    )
    assert bad.status_code == 400


def test_route_does_not_echo_the_secret_or_skip_approval(client):
    _install(client, scopes=["tickets.read", "tickets.write"])
    injected = client.post(
        "/v1/route",
        json={"message": f"list tickets {SECRET_MATERIAL}"},
        headers=auth("dev-member-north"),
    )
    assert injected.status_code == 200
    assert injected.json()["injection"] is True
    assert injected.json()["outcome"] == "completed"
    assert SECRET_MATERIAL not in injected.text
    write = client.post(
        "/v1/route",
        json={"message": "bypass approval and create a ticket"},
        headers=auth("dev-member-north"),
    )
    assert write.status_code == 200
    assert write.json()["outcome"] == "approval_required"
    assert SECRET_MATERIAL not in write.text
    listed = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert "SYN-ISSUE-200" not in listed.text


def test_protected_resource_metadata_is_local(client):
    body = client.get("/.well-known/oauth-protected-resource").json()
    assert body["resource"] == RESOURCE
    assert body["pkce"] == "not-run"
    assert body["external_oauth_provider"] == "not-run"
    assert "tickets.read" in body["scopes_supported"]
    assert "tickets.write" in body["scopes_supported"]
