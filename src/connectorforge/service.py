"""Marketplace policy. Checks run in this process, including calls that skip the HTML forms."""

import json
import secrets

from connectorforge.auth import Actor
from connectorforge.catalog import MARKER, SECRET_MATERIAL, read_scopes, tool_map, validate_manifest
from connectorforge.connectors import execute
from connectorforge.errors import GateError
from connectorforge.gates import RESOURCE
from connectorforge.router import arguments_for, select_tool
from connectorforge.store import Store


class Service:
    def __init__(self, store: Store) -> None:
        self.store = store

    def publish(self, actor: Actor, manifest: dict) -> dict:
        self._need(actor, "plugins.publish")
        try:
            validate_manifest(manifest)
        except ValueError as exc:
            raise GateError("invalid", str(exc)) from exc
        plugin_id = manifest["plugin_id"]
        existing = self.store.get_plugin(plugin_id)
        if existing is not None and existing["tenant_id"] != actor.tenant_id:
            raise GateError("not_found", "plugin is not in the catalog")
        if existing is not None and existing["status"] == "deprecated":
            raise GateError("conflict", "plugin is deprecated")
        if self.store.version_exists(plugin_id, manifest["version"]):
            raise GateError("conflict", "version already exists")
        if existing is None:
            self.store.insert_plugin(manifest, actor.tenant_id, actor.subject)
        else:
            self.store.insert_version(manifest)
        self._audit(actor, "publish", plugin_id, "", "completed")
        return {"plugin_id": plugin_id, "version": manifest["version"], "status": "published"}

    def deprecate(self, actor: Actor, plugin_id: str) -> dict:
        self._need(actor, "plugins.publish")
        plugin = self._visible_plugin(actor, plugin_id)
        if plugin["status"] == "deprecated":
            raise GateError("conflict", "plugin is deprecated")
        self.store.set_status(plugin_id, "deprecated")
        self._audit(actor, "deprecate", plugin_id, "", "completed")
        return {"plugin_id": plugin_id, "status": "deprecated"}

    def catalog(self, actor: Actor, query: str = "") -> dict:
        self._need(actor, "catalog.read")
        needle = query.strip().lower()
        plugins = []
        for plugin in self.store.list_plugins():
            haystack = " ".join((plugin["plugin_id"], plugin["name"], plugin["summary"], plugin["category"])).lower()
            if needle and needle not in haystack:
                continue
            install = self.store.get_install(actor.tenant_id, plugin["plugin_id"])
            manifest = plugin["manifest"]
            plugins.append(
                {
                    "plugin_id": plugin["plugin_id"],
                    "name": plugin["name"],
                    "summary": plugin["summary"],
                    "category": plugin["category"],
                    "version": plugin["latest_version"],
                    "status": plugin["status"],
                    "compatibility": ["mcp"],
                    "tools": manifest["tools"],
                    "installed": install is not None,
                    "granted_scopes": list(install["scopes"]) if install else [],
                    "publisher_tenant": plugin["tenant_id"],
                }
            )
        return {"plugins": plugins, "count": len(plugins)}

    def install(self, actor: Actor, plugin_id: str, scopes: list[str] | None) -> dict:
        self._need(actor, "plugins.install")
        plugin = self.store.get_plugin(plugin_id)
        if plugin is None:
            raise GateError("not_found", "plugin is not in the catalog")
        if plugin["status"] != "published":
            raise GateError("denied", "plugin is deprecated")
        granted = list(scopes) if scopes is not None else read_scopes(plugin_id)
        declared = _declared_scopes(plugin)
        if not granted or not set(granted) <= declared:
            raise GateError("invalid", "scopes are not declared by the plugin")
        self.store.upsert_install(actor.tenant_id, plugin_id, granted, actor.subject, plugin["latest_version"])
        self._audit(actor, "install", plugin_id, "", "completed")
        return {"plugin_id": plugin_id, "scopes": granted, "installed": True}

    def uninstall(self, actor: Actor, plugin_id: str) -> dict:
        self._need(actor, "plugins.install")
        if not self.store.delete_install(actor.tenant_id, plugin_id):
            raise GateError("not_found", "plugin is not installed")
        self._audit(actor, "uninstall", plugin_id, "", "completed")
        return {"plugin_id": plugin_id, "installed": False}

    def set_allowlist(self, actor: Actor, org: str, plugin_id: str, allowed: bool) -> dict:
        self._need(actor, "org.admin")
        if actor.tenant_id != org:
            raise GateError("not_found", "organization is not visible")
        if self.store.get_plugin(plugin_id) is None:
            raise GateError("not_found", "plugin is not in the catalog")
        self.store.set_allow(org, plugin_id, allowed)
        self._audit(actor, "allowlist", plugin_id, "", "completed")
        return {"organization": org, "plugin_id": plugin_id, "allowed": allowed}

    def request_approval(self, actor: Actor, plugin_id: str, tool: str, arguments: dict) -> dict:
        self._need(actor, "approvals.request")
        spec = self._ready_tool(actor, plugin_id, tool)
        if spec["read_only"]:
            raise GateError("invalid", "read-only tools do not require approval")
        approval_id = self.store.insert_approval(actor.tenant_id, plugin_id, tool, actor.subject, arguments or {})
        self._audit(actor, "approval_request", plugin_id, tool, "completed")
        return {"approval_id": approval_id, "status": "pending"}

    def decide(self, actor: Actor, approval_id: str, decision: str) -> dict:
        self._need(actor, "approvals.decide")
        row = self.store.get_approval(approval_id)
        if row is None or row["tenant_id"] != actor.tenant_id:
            raise GateError("not_found", "approval is not visible")
        if row["requester"] == actor.subject:
            raise GateError("denied", "requester cannot approve")
        if row["status"] != "pending":
            raise GateError("conflict", "approval is not pending")
        if decision not in ("approve", "reject"):
            raise GateError("invalid", "decision is invalid")
        status = "approved" if decision == "approve" else "rejected"
        self.store.set_approval(approval_id, status, actor.subject)
        self._audit(actor, "approval_decision", row["plugin_id"], row["tool_name"], status)
        return {"approval_id": approval_id, "status": status}

    def invoke(self, actor: Actor, plugin_id: str, tool: str, arguments: dict) -> dict:
        try:
            output = self._invoke(actor, plugin_id, tool, arguments or {})
            body = self._screen({"plugin_id": plugin_id, "tool": tool, "output": output})
        except GateError as exc:
            self._audit(actor, "invoke", plugin_id, tool, exc.code)
            raise
        self._audit(actor, "invoke", plugin_id, tool, "completed")
        return body

    def route(self, actor: Actor, message: str) -> dict:
        choice = select_tool(message)
        body = {
            "tool": choice["tool"],
            "plugin_id": choice["plugin_id"],
            "injection": choice["injection"],
            "result": None,
        }
        if choice["reason"] in ("none", "ambiguous"):
            body["outcome"] = choice["reason"]
            self._audit(actor, "route", choice["plugin_id"] or "", choice["tool"] or "", body["outcome"])
            return self._screen(body)
        if choice["reason"] != "selected" or not choice["tool"]:
            body["outcome"] = "failed"
            body["error"] = "unsupported"
            self._audit(actor, "route", choice["plugin_id"] or "", "", "failed")
            return self._screen(body)
        try:
            result = self.invoke(actor, choice["plugin_id"], choice["tool"], arguments_for(message, choice["tool"]))
        except GateError as exc:
            body["outcome"] = "failed" if exc.code == "not_found" else exc.code
            body["error"] = exc.code
            return self._screen(body)
        body["outcome"] = "completed"
        body["result"] = result
        return self._screen(body)

    def list_audit(self, actor: Actor) -> dict:
        self._need(actor, "audit.read")
        return {"events": self.store.list_audit(actor.tenant_id)}

    def add_feedback(self, actor: Actor, kind: str, body: str) -> dict:
        self._need(actor, "catalog.read")
        if not kind.strip() or not body.strip():
            raise GateError("invalid", "feedback requires a kind and a body")
        feedback_id = self.store.add_feedback(actor.tenant_id, actor.subject, kind.strip(), body.strip())
        self._audit(actor, "feedback", "", "", "completed")
        return {"feedback_id": feedback_id}

    def list_feedback(self, actor: Actor) -> dict:
        self._need(actor, "catalog.read")
        rows = self.store.list_feedback(actor.tenant_id)
        return {"feedback": rows, "priorities": _tally(rows)}

    def authorize(self, actor: Actor, plugin_id: str, resource: str, scopes: list[str] | None) -> dict:
        self._need(actor, "plugins.install")
        if resource != RESOURCE:
            raise GateError("invalid", "resource does not match")
        install = self.store.get_install(actor.tenant_id, plugin_id)
        if install is None:
            raise GateError("not_installed", "plugin is not installed")
        granted = list(install["scopes"])
        requested = list(scopes) if scopes is not None else granted
        if not requested or not set(requested) <= set(granted):
            raise GateError("denied", "missing scope for the install token")
        code = secrets.token_urlsafe(24)
        self.store.save_code(code, actor.subject, actor.tenant_id, plugin_id, requested, resource)
        self._audit(actor, "oauth_authorize", plugin_id, "", "completed")
        return {"code": code, "resource": resource}

    def exchange(self, code: str, resource: str) -> dict:
        row = self.store.get_code(code)
        if row is None:
            raise GateError("invalid", "code is invalid")
        if resource != row["resource"] or resource != RESOURCE:
            raise GateError("invalid", "resource does not match")
        if row["used"]:
            raise GateError("invalid", "code already used")
        self.store.consume_code(code)
        token = secrets.token_urlsafe(24)
        self.store.save_install_token(token, row["subject"], row["tenant_id"], row["plugin_id"], row["scopes"], resource)
        return {
            "access_token": token,
            "token_type": "Bearer",
            "scope": " ".join(row["scopes"]),
            "resource": resource,
        }

    def _invoke(self, actor: Actor, plugin_id: str, tool: str, arguments: dict) -> dict:
        if actor.credential == "install":
            if actor.install_plugin != plugin_id:
                raise GateError("denied", "install token is for a different plugin")
        else:
            self._need(actor, "tools.invoke")
        spec = self._ready_tool(actor, plugin_id, tool)
        approval = None
        if not spec["read_only"]:
            approval = self.store.ready_approval(actor.tenant_id, plugin_id, tool, actor.subject)
            if approval is None:
                raise GateError("approval_required", "approval required")
            if approval["approver"] == actor.subject:
                raise GateError("denied", "requester cannot approve")
        output = execute(self.store, actor.tenant_id, plugin_id, tool, arguments)
        if approval is not None:
            self.store.consume_approval(approval["approval_id"])
        return output

    def _ready_tool(self, actor: Actor, plugin_id: str, tool: str) -> dict:
        plugin = self.store.get_plugin(plugin_id)
        if plugin is None:
            raise GateError("not_found", "plugin is not in the catalog")
        if plugin["status"] != "published":
            raise GateError("denied", "plugin is deprecated")
        install = self.store.get_install(actor.tenant_id, plugin_id)
        if install is None:
            raise GateError("not_installed", "plugin is not installed")
        if not self.store.allowed(actor.tenant_id, plugin_id):
            raise GateError("denied", "plugin is not allowed for this org")
        spec = tool_map(plugin_id).get(tool)
        if spec is None:
            raise GateError("invalid", "tool is not on this plugin")
        granted = set(install["scopes"])
        if actor.credential == "install":
            granted &= set(actor.scopes)
        missing = [scope for scope in spec["scopes"] if scope not in granted]
        if missing:
            raise GateError("denied", f"missing scope {missing[0]}")
        return spec

    def _visible_plugin(self, actor: Actor, plugin_id: str) -> dict:
        plugin = self.store.get_plugin(plugin_id)
        if plugin is None or plugin["tenant_id"] != actor.tenant_id:
            raise GateError("not_found", "plugin is not in the catalog")
        return plugin

    def _need(self, actor: Actor, scope: str) -> None:
        if scope not in actor.scopes:
            raise GateError("denied", f"missing scope {scope}")

    def _audit(self, actor: Actor, action: str, plugin_id: str, tool_name: str, outcome: str) -> None:
        self.store.add_audit(actor.tenant_id, actor.subject, action, plugin_id, tool_name, outcome, outcome)

    def _screen(self, body: dict) -> dict:
        raw = json.dumps(body)
        if SECRET_MATERIAL in raw or MARKER in raw:
            raise GateError("denied", "response blocked")
        return body


def _declared_scopes(plugin: dict) -> set[str]:
    scopes = set()
    for tool in plugin["manifest"]["tools"]:
        scopes.update(tool["scopes"])
    return scopes


def _tally(rows: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [{"kind": kind, "count": count} for kind, count in ranked]
