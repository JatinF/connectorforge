"""Server-rendered marketplace, developer, and admin pages."""

from html import escape

from connectorforge.catalog import manifest_for


def render_sign_in() -> str:
    body = """
    <h1>ConnectorForge</h1>
    <p>Sign in with a lab token to view the catalog.</p>
    <form method="post" action="/marketplace/session">
      <label>Token <input name="token" autocomplete="off"></label>
      <button type="submit">Continue</button>
    </form>
    """
    return _layout("Sign in", body)


def render_marketplace(actor, payload: dict, note: str = "") -> str:
    cards = []
    for plugin in payload["plugins"]:
        scopes = []
        for tool in plugin["tools"]:
            for scope in tool["scopes"]:
                if scope not in scopes:
                    scopes.append(scope)
        action = "Uninstall" if plugin["installed"] else "Install"
        target = "/marketplace/uninstall" if plugin["installed"] else "/marketplace/install"
        state = "Installed" if plugin["installed"] else "Not installed"
        cards.append(
            f"""
            <article data-plugin="{escape(plugin["plugin_id"])}" data-installed="{str(plugin["installed"]).lower()}">
              <h2>{escape(plugin["name"])}</h2>
              <p>{escape(plugin["summary"])}</p>
              <p>{len(plugin["tools"])} MCP tools</p>
              <p>{escape(", ".join(scopes))}</p>
              <p>{escape(plugin["category"])} · {escape(plugin["version"])} · {escape(plugin["status"])}</p>
              <p>{state}</p>
              <form method="post" action="{target}">
                <input type="hidden" name="plugin_id" value="{escape(plugin["plugin_id"])}">
                <button type="submit">{action}</button>
              </form>
            </article>
            """
        )
    notice = f"<p>{escape(note)}</p>" if note else ""
    body = f"""
    <h1>ConnectorForge</h1>
    <p>{payload["count"]} available</p>
    <form method="get" action="/marketplace">
      <label>Search <input name="q"></label>
      <button type="submit">Search</button>
    </form>
    {notice}
    {"".join(cards)}
    <form method="post" action="/marketplace/feedback">
      <label>Kind <input name="kind" value="onboarding"></label>
      <label>Feedback <input name="body"></label>
      <button type="submit">Send feedback</button>
    </form>
    <p><a href="/developer">Developer portal</a> · <a href="/admin">Admin console</a></p>
    <p>Signed in as {escape(actor.subject)} · {escape(actor.tenant_id)}</p>
    """
    return _layout("Explore connectors", body)


def render_developer(actor, plugins: list[dict], note: str = "") -> str:
    rows = []
    for plugin in plugins:
        if plugin["status"] == "published" and plugin.get("publisher_tenant") == actor.tenant_id:
            rows.append(
                f"""
                <li>{escape(plugin["name"])} {escape(plugin["version"])}
                  <form method="post" action="/developer/deprecate">
                    <input type="hidden" name="plugin_id" value="{escape(plugin["plugin_id"])}">
                    <button type="submit">Deprecate</button>
                  </form>
                </li>
                """
            )
    sample = escape(_sample_manifest())
    notice = f"<p>{escape(note)}</p>" if note else ""
    body = f"""
    <h1>Developer portal</h1>
    <p>Signed in as {escape(actor.subject)} · {escape(actor.tenant_id)}</p>
    {notice}
    <h2>Publish a manifest</h2>
    <form method="post" action="/developer/publish">
      <label>Manifest JSON <textarea name="manifest_json">{sample}</textarea></label>
      <button type="submit">Publish</button>
    </form>
    <h2>Published connectors</h2>
    <ul>{"".join(rows)}</ul>
    <p><a href="/marketplace">Back to the catalog</a></p>
    """
    return _layout("Developer portal", body)


def render_admin(actor, audit: dict, plugins: list[dict], note: str = "") -> str:
    options = "".join(
        f'<option value="{escape(plugin["plugin_id"])}">{escape(plugin["name"])}</option>' for plugin in plugins
    )
    events = "".join(
        "<tr><td>{id}</td><td>{actor}</td><td>{action}</td><td>{plugin}</td><td>{tool}</td><td>{outcome}</td></tr>".format(
            id=escape(str(event["audit_id"])),
            actor=escape(event["actor"]),
            action=escape(event["action"]),
            plugin=escape(event["plugin_id"] or ""),
            tool=escape(event["tool_name"] or ""),
            outcome=escape(event["outcome"]),
        )
        for event in audit["events"]
    )
    notice = f"<p>{escape(note)}</p>" if note else ""
    body = f"""
    <h1>Admin console</h1>
    <p>Organization {escape(actor.tenant_id)}. Default plugin policy is allow. An explicit deny blocks invoke.</p>
    <p>Destructive tools require an approval from a different person in the same organization.</p>
    <p>Signed in as {escape(actor.subject)}</p>
    {notice}
    <form method="post" action="/admin/allowlist">
      <label>Plugin <select name="plugin_id">{options}</select></label>
      <label>Allowed <select name="allowed"><option value="true">allow</option><option value="false">deny</option></select></label>
      <button type="submit">Save allowlist</button>
    </form>
    <h2>Audit history</h2>
    <table>
      <thead><tr><th>Id</th><th>Actor</th><th>Action</th><th>Plugin</th><th>Tool</th><th>Outcome</th></tr></thead>
      <tbody>{events}</tbody>
    </table>
    <p><a href="/marketplace">Back to the catalog</a></p>
    """
    return _layout("Admin console", body)


def _sample_manifest() -> str:
    import json

    return json.dumps(manifest_for("status-notes"), indent=2)


def _layout(title: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{escape(title)}</title>
  <style>
    body {{ font-family: Georgia, serif; margin: 2rem; color: #1c1917; background: #faf7f2; }}
    article {{ border: 1px solid #d6d3d1; padding: 1rem; margin: 1rem 0; background: white; }}
    button {{ font: inherit; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""
