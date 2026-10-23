"""The Python client and the example manifests."""

import json
from pathlib import Path

from connectorforge.catalog import KNOWN_CONNECTORS, validate_manifest
from connectorforge.sdk import ConnectorClient


def test_example_manifests_match_the_in_process_connectors():
    for plugin_id in KNOWN_CONNECTORS:
        path = Path("examples") / plugin_id / "plugin.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        validate_manifest(manifest)
        assert manifest["plugin_id"] == plugin_id
        assert manifest["connector_key"] == plugin_id


def test_python_client_publishes_the_example(client):
    manifest = json.loads(Path("examples/status-notes/plugin.json").read_text(encoding="utf-8"))
    publisher = ConnectorClient(client, "dev-publisher-north")
    published = publisher.publish(manifest)
    assert published["plugin_id"] == "status-notes"
    member = ConnectorClient(client, "dev-member-north")
    assert any(plugin["plugin_id"] == "status-notes" for plugin in member.catalog()["plugins"])
    member.install("status-notes")
    body = member.invoke("status-notes", "list_notes")
    assert body["output"]["notes"][0]["note_id"] == "SYN-NOTE-1"


def test_manifest_rules_reject_unknown_code():
    manifest = json.loads(Path("examples/status-notes/plugin.json").read_text(encoding="utf-8"))
    manifest["plugin_id"] = "remote-shell"
    manifest["connector_key"] = "remote-shell"
    try:
        validate_manifest(manifest)
    except ValueError as exc:
        assert str(exc) == "no in-process connector for this plugin"
    else:
        raise AssertionError("expected a rejection")
