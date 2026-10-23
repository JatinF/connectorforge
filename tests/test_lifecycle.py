"""Publish, find, install, and call a tool. Installation survives a new process."""

import json

from connectorforge.catalog import MARKER, SECRET_MATERIAL, manifest_for
from connectorforge.gates import DEPLOYMENT_DECISION, GATES
from connectorforge.store import Store
from tests.conftest import auth


def test_health_reports_local_limits(client):
    body = client.get("/healthz").json()
    assert body["status"] == "ok"
    assert body["customer_cloud"] == "not-used"
    assert body["database"] == "sqlite"
    assert body["deployment_decision"] == DEPLOYMENT_DECISION == "NO-GO"
    assert body["gates"] == GATES
    assert set(body["gates"].values()) == {"not-run"}
    assert "path" not in json.dumps(body)


def test_catalog_starts_with_the_three_connectors(client):
    body = client.get("/v1/catalog", headers=auth("dev-member-north")).json()
    assert body["count"] == 3
    by_id = {plugin["plugin_id"]: plugin for plugin in body["plugins"]}
    assert set(by_id) == {"issue-tracker", "knowledge-search", "team-calendar"}
    assert by_id["issue-tracker"]["summary"] == "Find issues, create tickets and update workflow status."
    assert by_id["knowledge-search"]["summary"] == "Search internal documentation with source references."
    assert by_id["team-calendar"]["summary"] == "Read schedules and create approved events."
    assert len(by_id["issue-tracker"]["tools"]) == 4
    assert len(by_id["knowledge-search"]["tools"]) == 2
    assert len(by_id["team-calendar"]["tools"]) == 3
    assert by_id["issue-tracker"]["tools"][2]["readOnlyHint"] is False
    assert by_id["issue-tracker"]["tools"][2]["destructiveHint"] is True
    assert by_id["issue-tracker"]["compatibility"] == ["mcp"]
    found = client.get("/v1/catalog?q=calendar", headers=auth("dev-member-north")).json()
    assert [plugin["plugin_id"] for plugin in found["plugins"]] == ["team-calendar"]


def test_publish_install_and_call_status_notes(client):
    published = client.post("/v1/plugins", json=manifest_for("status-notes"), headers=auth("dev-publisher-north"))
    assert published.status_code == 200
    catalog = client.get("/v1/catalog", headers=auth("dev-member-north")).json()
    assert catalog["count"] == 4
    installed = client.post(
        "/v1/installations",
        json={"plugin_id": "status-notes"},
        headers=auth("dev-member-north"),
    )
    assert installed.status_code == 200
    assert installed.json()["scopes"] == ["notes.read"]
    called = client.post(
        "/v1/invoke",
        json={"plugin_id": "status-notes", "tool": "list_notes", "arguments": {}},
        headers=auth("dev-member-north"),
    )
    assert called.status_code == 200
    assert "SYN-NOTE-1" in called.text
    assert MARKER not in called.text
    assert SECRET_MATERIAL not in called.text


def test_new_version_then_same_version_conflicts_and_deprecate_blocks_install(client):
    first = client.post(
        "/v1/plugins",
        json=manifest_for("issue-tracker", "1.0.1"),
        headers=auth("dev-publisher-north"),
    )
    assert first.status_code == 200
    duplicate = client.post(
        "/v1/plugins",
        json=manifest_for("issue-tracker", "1.0.1"),
        headers=auth("dev-publisher-north"),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["message"] == "version already exists"
    deprecated = client.post("/v1/plugins/knowledge-search/deprecate", headers=auth("dev-publisher-north"))
    assert deprecated.status_code == 200
    blocked = client.post(
        "/v1/installations",
        json={"plugin_id": "knowledge-search"},
        headers=auth("dev-member-north"),
    )
    assert blocked.status_code == 403
    assert blocked.json()["message"] == "plugin is deprecated"


def test_install_and_ticket_survive_reopen(tmp_path):
    path = tmp_path / "market.sqlite"
    store = Store(str(path))
    from fastapi.testclient import TestClient

    from connectorforge.app import create_app

    client = TestClient(create_app(store))
    headers = auth("dev-member-north")
    assert client.post("/v1/installations", json={"plugin_id": "issue-tracker", "scopes": ["tickets.read", "tickets.write"]}, headers=headers).status_code == 200
    opened = client.post(
        "/v1/approvals",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Persisted ticket"}},
        headers=headers,
    ).json()
    assert client.post(
        f"/v1/approvals/{opened['approval_id']}/decision",
        json={"decision": "approve"},
        headers=auth("dev-admin-north"),
    ).status_code == 200
    created = client.post(
        "/v1/invoke",
        json={"plugin_id": "issue-tracker", "tool": "create_issue", "arguments": {"title": "Persisted ticket"}},
        headers=headers,
    )
    assert created.status_code == 200
    store.close()
    reopened = Store(str(path))
    try:
        again = TestClient(create_app(reopened))
        listed = again.post(
            "/v1/invoke",
            json={"plugin_id": "issue-tracker", "tool": "list_issues", "arguments": {}},
            headers=headers,
        )
        assert listed.status_code == 200
        assert "Persisted ticket" in listed.text
    finally:
        reopened.close()


def test_feedback_is_stored_for_the_caller_org(client):
    headers = auth("dev-member-north")
    saved = client.post(
        "/v1/feedback",
        json={"kind": "onboarding", "body": "The install button label was unclear during onboarding."},
        headers=headers,
    )
    assert saved.status_code == 200
    listed = client.get("/v1/feedback", headers=headers).json()
    assert listed["feedback"][0]["body"] == "The install button label was unclear during onboarding."
    assert listed["priorities"][0]["kind"] == "onboarding"
    assert client.get("/v1/feedback", headers=auth("dev-member-west")).json()["feedback"] == []
