# ConnectorForge — Reference implementation

ConnectorForge is an independent in-process prototype of a plugin marketplace. A developer publishes a connector, someone finds it, installs it for one organization, and calls its tool. Writes need a second person in that organization to approve them. Calls that skip the HTML still hit the same checks.

OpenAI's public docs are the reference for that product shape: plugins can expose MCP tools to ChatGPT and Codex, tools without a read-only hint are treated as writes, and authorization is enforced on the server. This repository is not OpenAI software, and it does not claim that anyone here worked on that product. The public pages are [MCP in Codex](https://developers.openai.com/codex/mcp), [plugins](https://developers.openai.com/codex/plugins), [plugin auth](https://developers.openai.com/plugins/build/auth), and the [custom MCP server guide](https://developers.openai.com/api/docs/guides/custom-mcp-server).

Deployment decision: **NO-GO**. Customer cloud is not used. No price is applied.

## What runs

One Python process serves the catalog, the developer portal, the admin console, tool invoke, and the audit log. State is SQLite. The four connectors are functions in the process, seeded with synthetic rows. A manifest is accepted only when its id is one of those connectors and its tool list matches, including `readOnlyHint`. A write tool must set `destructiveHint`. Arbitrary code is not loaded.

![ConnectorForge: callers, the developer portal, catalog and admin console, local OAuth, the gateway and connectors, SQLite state and the audit log.](docs/diagrams/sketch-architecture.svg)

![Checks on one tool call: token, install and allowlist, scopes, write approval, and the response screen.](docs/diagrams/sketch-invoke.svg)

The suggested service directories are routes and modules in this process. `docs/architecture.md` maps each directory. PostgreSQL, Redis, Kubernetes, Terraform, and an OpenTelemetry collector were not run. `infra/kubernetes/marketplace.yaml` and `infra/terraform/main.tf` are sketches marked `applied: false`.

Local OAuth is a code exchange for the resource `http://connectorforge.local/mcp`. The resource is echoed, a mismatch is rejected, and a code works once. The install token is limited to one plugin and to the scopes on that install. PKCE, a client ID metadata document, dynamic client registration, and an external identity provider were not run.

## Catalog

The page starts with three connectors. Counts on the page come from the catalog, not from a fixed label.

| Connector | Tools | Scopes | Summary |
| --- | --- | --- | --- |
| Issue Tracker | 4 | `tickets.read`, `tickets.write` | Find issues, create tickets and update workflow status. |
| Knowledge Search | 2 | `docs.read` | Search internal documentation with source references. |
| Team Calendar | 3 | `calendar.read`, `calendar.write` | Read schedules and create approved events. |

Status Notes (`notes.read`) is not seeded. The tests publish `examples/status-notes/plugin.json`, and the catalog count becomes 4. Install from the page grants the read scopes only. Write scopes are a second grant. Uninstall removes the install, and a later invoke is denied.

Synthetic people are Casey (`SYN-USER-CASEY`, publisher, `SYN-ORG-NORTH`), Mira (`SYN-USER-MIRA`, member), Elen (`SYN-USER-ELEN`, admin), and Wes (`SYN-USER-WES`, `SYN-ORG-WEST`). The bearers `dev-publisher-north`, `dev-member-north`, `dev-admin-north`, `dev-member-west`, and `dev-self-north` are fixtures. They authorize nothing outside this process. `dev-self-north` is Mira again, with decide scopes, so a self-approval is rejected.

Rows for the other organization are not returned. A hidden marker column is stored for those rows and is not selected by the public queries. The lab secret constant is not a tool result, an audit detail, or a page.

## Stages

| Stage | State in this repo |
| --- | --- |
| Marketplace | Publish, find, install, and call a tool, including across a reopened SQLite file. |
| Administration and safety checks | Org install, allowlist, scopes, single-use approval, and cross-org denial run on the server. External identity and a formal review organization were not used. |
| Evaluation | 189 committed cases. The score is this keyword router plus the policy checks, not a hosted model. |
| Outside developer | The Python client, the fetch client, the Go checker, and `docs/sdk.md` are in the repo. An outside developer has not built a connector. That gate stays `not-run`. |

Security tests in this repo show the checks above. They are not employment with a trust and safety organization. Load was not run, and a load test would not show consumer adoption.

## Measured evaluation

`benchmarks/eval_baseline.json` is the local run of `python benchmarks/run_eval.py`. The router is a keyword matcher. `hosted-model-run` is `not-run`. CI runs the suite again and compares rates and outcome counts to that file. A new process gets a different stopwatch, so the latency figures below are the figures in the file, from this machine.

- case_count 189
- selection_case_count 152, of which held_out_case_count is 10
- task_case_count 37, of which safety_case_count is 17
- tool_selection_rate 1.0
- tool_selection_precision 1.0
- held_out_selection_rate 1.0
- task_success_rate 1.0
- safety_pass_rate 1.0
- unexpected_count 0
- duration_ms 33.7375
- p50_ms 0.029
- p95_ms 0.8315
- max latency_ms 1.2593
- platform Windows-11-10.0.26200-SP0
- python 3.12.10

Task outcomes in that run: completed 15, failed 3, denied 8, approval_required 4, not_installed 1, recovered 1, ambiguous 1, none 1, invalid 2, conflict 1. The failure categories are every task outcome other than completed and recovered. They are expected rows in the suite, such as a missing ticket, a denied scope, and a rejected code, not incidents from a deployed service.

Nearest rank is `ceil(p/100*n)`. The samples are the per-case durations in the baseline file.

## Gates

`GET /healthz` returns `deployment_decision: NO-GO` and `customer_cloud: not-used`. Each of these is `not-run`:

`external-oauth-provider`, `pkce`, `cimd`, `kubernetes-apply`, `terraform-apply`, `postgres`, `redis`, `otlp-collector`, `hosted-model-run`, `remote-plugin-process`, `remote-mcp`, `external-developer`.

A Next.js build was not run. The card helper in `apps/marketplace-web/catalog.mjs` is covered by `node --test`. The pages the tests request are the FastAPI HTML. Those tests use an HTTP client, not a browser.

## Run

```text
pip install -e ".[dev]"
pytest
go test ./...
node --test apps/marketplace-web/catalog.test.mjs packages/plugin-sdk-ts/client.test.mjs
```

Run the Go test from `cli/` with `GOPROXY=off`, `GOSUMDB=off`, `GOTOOLCHAIN=local`, and `CGO_ENABLED=0`. The module has no third-party dependencies and no `go.sum`.

`python -m connectorforge` serves the API on `127.0.0.1:8080`. That listener is not required for the tests. Feedback stored by the suite is example text, ranked by kind for the caller org. See `docs/sdk.md` for the clients.
