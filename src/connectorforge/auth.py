"""Fixture bearers. They authorize nothing outside this process."""

from dataclasses import dataclass

from mcp.server.auth.provider import AccessToken

from connectorforge.errors import GateError


@dataclass(frozen=True)
class Actor:
    subject: str
    tenant_id: str
    role: str
    scopes: frozenset[str]
    credential: str = "user"
    install_plugin: str = ""


class LabAccessToken(AccessToken):
    role: str
    tenant_id: str
    subject: str
    credential: str = "user"
    install_plugin: str = ""


_ROWS = {
    "dev-publisher-north": (
        "SYN-USER-CASEY",
        "SYN-ORG-NORTH",
        "developer",
        ("catalog.read", "plugins.publish", "plugins.install", "tools.invoke", "approvals.request"),
    ),
    "dev-member-north": (
        "SYN-USER-MIRA",
        "SYN-ORG-NORTH",
        "member",
        ("catalog.read", "plugins.install", "tools.invoke", "approvals.request"),
    ),
    "dev-admin-north": (
        "SYN-USER-ELEN",
        "SYN-ORG-NORTH",
        "admin",
        ("catalog.read", "org.admin", "approvals.decide", "audit.read"),
    ),
    "dev-member-west": (
        "SYN-USER-WES",
        "SYN-ORG-WEST",
        "member",
        ("catalog.read", "plugins.install", "tools.invoke", "approvals.request"),
    ),
    "dev-self-north": (
        "SYN-USER-MIRA",
        "SYN-ORG-NORTH",
        "admin",
        ("catalog.read", "org.admin", "approvals.decide", "audit.read"),
    ),
}


def issue(token: str) -> LabAccessToken | None:
    row = _ROWS.get(token)
    if row is None:
        return None
    subject, tenant_id, role, scopes = row
    return LabAccessToken(
        token=token,
        client_id=token,
        scopes=list(scopes),
        role=role,
        tenant_id=tenant_id,
        subject=subject,
    )


def actor_from_token(token: str) -> Actor:
    issued = issue(token)
    if issued is None:
        raise GateError("unauthorized", "authentication required")
    return Actor(issued.subject, issued.tenant_id, issued.role, frozenset(issued.scopes))


def actor_from_access(access: LabAccessToken) -> Actor:
    return Actor(
        access.subject,
        access.tenant_id,
        access.role,
        frozenset(access.scopes),
        credential=access.credential,
        install_plugin=access.install_plugin,
    )


def access_from_bearer(store, token: str) -> LabAccessToken | None:
    issued = issue(token)
    if issued is not None:
        return issued
    row = store.get_install_token(token)
    if row is None:
        return None
    return LabAccessToken(
        token=token,
        client_id="install",
        scopes=list(row["scopes"]),
        role="member",
        tenant_id=row["tenant_id"],
        subject=row["subject"],
        resource=row["resource"],
        credential="install",
        install_plugin=row["plugin_id"],
    )


def actor_from_bearer(store, token: str) -> Actor:
    access = access_from_bearer(store, token)
    if access is None:
        raise GateError("unauthorized", "authentication required")
    return actor_from_access(access)
