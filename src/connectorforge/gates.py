"""External systems this process does not execute."""

DEPLOYMENT_DECISION = "NO-GO"
RESOURCE = "http://connectorforge.local/mcp"
MCP_SERVER_NAME = "connectorforge"

GATES = {
    "external-oauth-provider": "not-run",
    "pkce": "not-run",
    "cimd": "not-run",
    "kubernetes-apply": "not-run",
    "terraform-apply": "not-run",
    "postgres": "not-run",
    "redis": "not-run",
    "otlp-collector": "not-run",
    "hosted-model-run": "not-run",
    "remote-plugin-process": "not-run",
    "remote-mcp": "not-run",
    "external-developer": "not-run",
}
