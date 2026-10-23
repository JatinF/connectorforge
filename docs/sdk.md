# Developer kit

The marketplace accepts a manifest only when `plugin_id` is one of the in-process connectors and the tool list matches that connector, including `readOnlyHint`. A write tool must set `destructiveHint` to true. Arbitrary code is not loaded. A remote plugin process was not run.

## Python

Install the package from a checkout and pass any client that implements `get`, `post`, and `delete`:

```python
from connectorforge.sdk import ConnectorClient

publisher = ConnectorClient(client, "dev-publisher-north")
publisher.publish(manifest)
member = ConnectorClient(client, "dev-member-north")
member.install("status-notes")
member.invoke("status-notes", "list_notes")
```

`examples/status-notes/plugin.json` is the manifest used by the Python test. The lab tokens are fixtures. They authorize nothing outside this process.

## TypeScript

`packages/plugin-sdk-ts/client.mjs` exports `ConnectorClient`. The test injects a fake `fetch`. A package install from npm was not run.

## Go

`cli/` is a standard-library manifest checker:

```text
go test ./...
connector-cli examples/status-notes/plugin.json
```

It is not the marketplace server. `go.sum` is absent because the module has no third-party dependencies.

## What is not claimed

An outside developer has not built a connector from these notes. The `external-developer` gate stays `not-run`. Feedback rows in the tests are example text written by the suite, stored per org, and ranked by kind. That tally is not a user study.
