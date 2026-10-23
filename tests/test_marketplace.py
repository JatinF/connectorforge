"""HTML catalog. Install and uninstall are real form posts, not a demo control."""

from connectorforge.catalog import MARKER, SECRET_MATERIAL, manifest_for
from tests.conftest import auth


def test_marketplace_install_and_uninstall(client):
    signed = client.post("/marketplace/session", data={"token": "dev-member-north"})
    assert signed.status_code == 200
    assert "httponly" in signed.headers["set-cookie"].lower()
    page = signed.text
    assert "3 available" in page
    assert 'data-plugin="issue-tracker"' in page
    assert 'data-plugin="knowledge-search"' in page
    assert 'data-plugin="team-calendar"' in page
    assert "4 MCP tools" in page
    assert "2 MCP tools" in page
    assert "3 MCP tools" in page
    assert "tickets.read, tickets.write" in page
    assert "docs.read" in page
    assert "calendar.read, calendar.write" in page
    assert "Find issues, create tickets and update workflow status." in page
    assert "Search internal documentation with source references." in page
    assert "Read schedules and create approved events." in page
    assert "Install demo" not in page
    assert SECRET_MATERIAL not in page
    assert MARKER not in page
    installed = client.post("/marketplace/install", data={"plugin_id": "knowledge-search"})
    assert 'data-plugin="knowledge-search"' in installed.text
    assert 'data-installed="true"' in installed.text
    assert "Uninstall" in installed.text
    assert "Installed." in installed.text
    granted = client.get("/v1/catalog", headers=auth("dev-member-north")).json()
    knowledge = next(plugin for plugin in granted["plugins"] if plugin["plugin_id"] == "knowledge-search")
    assert knowledge["granted_scopes"] == ["docs.read"]
    removed = client.post("/marketplace/uninstall", data={"plugin_id": "knowledge-search"})
    assert "Removed." in removed.text
    assert 'data-plugin="knowledge-search"' in removed.text
    direct = client.post(
        "/v1/invoke",
        json={"plugin_id": "knowledge-search", "tool": "search_docs", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert direct.status_code == 403
    assert direct.json()["error"] == "not_installed"


def test_ui_install_does_not_grant_write(client):
    client.post("/marketplace/session", data={"token": "dev-member-north"})
    client.post("/marketplace/install", data={"plugin_id": "issue-tracker"})
    response = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Synthetic ticket"}},
        headers=auth("dev-member-north"),
    )
    assert response.status_code == 403
    assert response.json()["message"] == "missing scope tickets.write"


def test_developer_form_publishes_and_admin_form_denies(client):
    signed = client.post("/marketplace/session", data={"token": "dev-publisher-north"})
    assert signed.status_code == 200
    portal = client.get("/developer")
    assert portal.status_code == 200
    assert "Developer portal" in portal.text
    published = client.post("/developer/publish", data={"manifest_json": json_manifest()})
    assert "Published." in published.text
    catalog = client.get("/marketplace")
    assert "4 available" in catalog.text
    assert 'data-plugin="status-notes"' in catalog.text
    admin_session = client.post("/marketplace/session", data={"token": "dev-admin-north"})
    assert admin_session.status_code == 200
    admin = client.get("/admin")
    assert "Admin console" in admin.text
    assert "Audit history" in admin.text
    saved = client.post("/admin/allowlist", data={"plugin_id": "issue-tracker", "allowed": "false"})
    assert "Allowlist saved." in saved.text
    blocked = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    # Member has not installed issue-tracker in this client, but the allowlist is org-wide.
    installed = client.post(
        "/v1/installations",
        json={"plugin_id": "issue-tracker"},
        headers=auth("dev-member-north"),
    )
    assert installed.status_code == 200
    blocked = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert blocked.status_code == 403
    member = client.post("/marketplace/session", data={"token": "dev-member-north"})
    assert member.status_code == 200
    assert client.get("/developer").status_code == 403
    assert client.get("/admin").status_code == 403
    feedback = client.post(
        "/marketplace/feedback",
        data={"kind": "onboarding", "body": "The install button label was unclear during onboarding."},
    )
    assert "Feedback saved." in feedback.text
    assert SECRET_MATERIAL not in feedback.text
    assert MARKER not in saved.text


def json_manifest() -> str:
    import json

    return json.dumps(manifest_for("status-notes"))
