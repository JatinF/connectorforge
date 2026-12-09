# Architecture

ConnectorForge is one Python process. The marketplace pages, the developer portal, the admin console, the tool gateway, the audit log, and the evaluation runner are modules in that process. They share one SQLite file. PostgreSQL, Redis, Kubernetes, Terraform, and an OpenTelemetry collector are described below as gates that were not run.

![ConnectorForge: callers, the developer portal, catalog and admin console, local OAuth, the gateway and connectors, SQLite state and the audit log.](diagrams/sketch-architecture.svg)

![Checks on one tool call: token, install and allowlist, scopes, write approval, and the response screen.](diagrams/sketch-invoke.svg)

A caller is a lab token, an install token from the local code exchange, or the MCP bearer. The catalog stores plugin manifests. The gateway calls an in-process connector only after policy allows it. Policy checks the org install, the allowlist, the tool scope, and, for a write, a single-use approval from a different person in the same org. The audit log stores the outcome for that org.

## What a request checks

1. The bearer is a known lab token or a single-use-code install token.
2. The caller has the scope the route requires. `tools.invoke` is required before a user token can call a tool. An admin token does not have it.
3. The plugin is published, installed for the caller org, and not on that org's deny list.
4. The granted install scopes include the tool scope. A missing scope is rejected before approval is considered.
5. A write tool needs an unexpired approval whose approver is a different subject in the same org. The approval is consumed after the write succeeds.
6. The connector reads and writes rows for the caller org only. Another org's record is not found. The response is checked so the hidden org marker and the lab secret are not returned.

The HTML buttons post to these same checks. A client that skips the page and calls `/v1/invoke` is checked again.

## OAuth fixture

`POST /oauth/authorize` and `POST /oauth/token` echo the resource `http://connectorforge.local/mcp`. A different resource is rejected. An authorization code works once. The access token is bound to one plugin and to the scopes on the install. This is not an OAuth 2.1 implementation. PKCE, client ID metadata documents, dynamic client registration, and an external identity provider were not run.

OpenAI's public docs are the reference for the product shape: plugins can expose MCP tools, tools without a read-only hint are treated as writes, and authorization is server-side. See [MCP in Codex](https://developers.openai.com/codex/mcp), [plugins](https://developers.openai.com/codex/plugins), [plugin auth](https://developers.openai.com/plugins/build/auth), and the [custom MCP server guide](https://developers.openai.com/api/docs/guides/custom-mcp-server). ConnectorForge is an independent prototype. It is not OpenAI software.

## Folder map

| Path | What actually runs |
| --- | --- |
| `apps/marketplace-web` | FastAPI HTML at `/marketplace`, plus a dependency-free card function covered by `node --test` |
| `apps/developer-portal` | FastAPI HTML at `/developer` |
| `apps/admin-console` | FastAPI HTML at `/admin` |
| `services/registry-api` | `/v1/plugins`, `/v1/catalog`, `/v1/installations` |
| `services/mcp-gateway` | `/v1/invoke`, `/v1/route`, and the MCP ASGI app |
| `services/evaluation-service` | `connectorforge.evaluations` |
| `services/audit-service` | the `audit` table and `/v1/audit` |
| `packages/plugin-sdk-ts` | fetch client covered by `node --test` |
| `packages/plugin-sdk-python` | `connectorforge.sdk.ConnectorClient` |
| `packages/connector-cli` | stdlib Go manifest checker in `cli/` |
| `examples/` | manifest files for the four in-process connectors |
| `infra/` | unapplied sketches (`applied: false`) |

## Gates

`GET /healthz` returns `deployment_decision: NO-GO` and these gates, each `not-run`:

`external-oauth-provider`, `pkce`, `cimd`, `kubernetes-apply`, `terraform-apply`, `postgres`, `redis`, `otlp-collector`, `hosted-model-run`, `remote-plugin-process`, `remote-mcp`, `external-developer`.

No price is applied. Customer cloud is not used. The keyword router is not a hosted model, so the measured selection rate is the rate of that router on the committed dataset.
