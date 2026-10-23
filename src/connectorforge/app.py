"""HTTP marketplace. The suggested services are routes in this one process."""

from typing import Any

from fastapi import FastAPI, Form, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict

from connectorforge import __version__
from connectorforge.auth import actor_from_bearer, actor_from_token
from connectorforge.catalog import PLUGINS
from connectorforge.errors import GateError
from connectorforge.gates import DEPLOYMENT_DECISION, GATES, RESOURCE
from connectorforge.pages import render_admin, render_developer, render_marketplace, render_sign_in
from connectorforge.service import Service
from connectorforge.store import Store

_STATUS = {
    "not_found": 404,
    "unauthorized": 401,
    "denied": 403,
    "not_installed": 403,
    "approval_required": 409,
    "conflict": 409,
    "invalid": 400,
}


class ToolBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    description: str
    scopes: list[str]
    readOnlyHint: bool
    destructiveHint: bool | None = None


class PublishBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin_id: str
    connector_key: str
    name: str
    summary: str
    category: str
    version: str
    tools: list[ToolBody]


class InstallBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin_id: str
    scopes: list[str] | None = None


class AllowBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin_id: str
    allowed: bool


class ApprovalBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin_id: str
    tool: str
    arguments: dict[str, Any] = {}


class DecisionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str


class InvokeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin_id: str
    tool: str
    arguments: dict[str, Any] = {}


class RouteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str


class FeedbackBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    body: str


class SessionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str


class AuthorizeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin_id: str
    resource: str
    scopes: list[str] | None = None


class TokenBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    resource: str


def create_app(store: Store | None = None) -> FastAPI:
    app = FastAPI(title="ConnectorForge", version=__version__)
    app.state.store = store or Store()
    app.state.service = Service(app.state.store)

    @app.exception_handler(GateError)
    async def handle_gate(_request: Request, exc: GateError) -> JSONResponse:
        return JSONResponse(status_code=_STATUS[exc.code], content={"error": exc.code, "message": exc.message})

    @app.get("/healthz")
    def healthz() -> dict:
        return {
            "status": "ok",
            "version": __version__,
            "customer_cloud": "not-used",
            "database": "sqlite",
            "deployment_decision": DEPLOYMENT_DECISION,
            "gates": dict(GATES),
        }

    @app.get("/.well-known/oauth-protected-resource")
    def protected_resource() -> dict:
        scopes = sorted({scope for spec in PLUGINS.values() for tool in spec["tools"] for scope in tool["scopes"]})
        return {
            "resource": RESOURCE,
            "authorization_servers": ["http://connectorforge.local"],
            "scopes_supported": scopes,
            "pkce": "not-run",
            "external_oauth_provider": "not-run",
        }

    @app.get("/v1/catalog")
    def catalog(request: Request, q: str = Query(default="")) -> dict:
        return _service(request).catalog(_actor(request), q)

    @app.post("/v1/session")
    def session(body: SessionBody, request: Request) -> JSONResponse:
        actor_from_token(body.token)
        response = JSONResponse({"ok": True, "subject": actor_from_token(body.token).subject})
        response.set_cookie("cf_session", body.token, httponly=True, samesite="lax")
        return response

    @app.post("/v1/plugins")
    def publish(body: PublishBody, request: Request) -> dict:
        return _service(request).publish(_actor(request), body.model_dump())

    @app.post("/v1/plugins/{plugin_id}/deprecate")
    def deprecate(plugin_id: str, request: Request) -> dict:
        return _service(request).deprecate(_actor(request), plugin_id)

    @app.post("/v1/installations")
    def install(body: InstallBody, request: Request) -> dict:
        return _service(request).install(_actor(request), body.plugin_id, body.scopes)

    @app.delete("/v1/installations/{plugin_id}")
    def uninstall(plugin_id: str, request: Request) -> dict:
        return _service(request).uninstall(_actor(request), plugin_id)

    @app.post("/v1/orgs/{org}/allowlist")
    def allowlist(org: str, body: AllowBody, request: Request) -> dict:
        return _service(request).set_allowlist(_actor(request), org, body.plugin_id, body.allowed)

    @app.post("/v1/approvals")
    def request_approval(body: ApprovalBody, request: Request) -> dict:
        return _service(request).request_approval(_actor(request), body.plugin_id, body.tool, body.arguments)

    @app.post("/v1/approvals/{approval_id}/decision")
    def decide(approval_id: str, body: DecisionBody, request: Request) -> dict:
        return _service(request).decide(_actor(request), approval_id, body.decision)

    @app.post("/v1/invoke")
    def invoke(body: InvokeBody, request: Request) -> dict:
        return _service(request).invoke(_actor(request), body.plugin_id, body.tool, body.arguments)

    @app.post("/v1/route")
    def route(body: RouteBody, request: Request) -> dict:
        return _service(request).route(_actor(request), body.message)

    @app.get("/v1/audit")
    def audit(request: Request) -> dict:
        return _service(request).list_audit(_actor(request))

    @app.post("/v1/feedback")
    def add_feedback(body: FeedbackBody, request: Request) -> dict:
        return _service(request).add_feedback(_actor(request), body.kind, body.body)

    @app.get("/v1/feedback")
    def list_feedback(request: Request) -> dict:
        return _service(request).list_feedback(_actor(request))

    @app.post("/oauth/authorize")
    def authorize(body: AuthorizeBody, request: Request) -> dict:
        return _service(request).authorize(_actor(request), body.plugin_id, body.resource, body.scopes)

    @app.post("/oauth/token")
    def token(body: TokenBody, request: Request) -> dict:
        return _service(request).exchange(body.code, body.resource)

    @app.get("/marketplace", response_class=HTMLResponse)
    def marketplace_page(request: Request, q: str = Query(default="")) -> HTMLResponse:
        actor = _page_actor(request)
        if actor is None:
            return HTMLResponse(render_sign_in())
        payload = _service(request).catalog(actor, q)
        return HTMLResponse(render_marketplace(actor, payload))

    @app.post("/marketplace/session", response_class=HTMLResponse)
    def marketplace_session(request: Request, token: str = Form()) -> HTMLResponse:
        actor = actor_from_token(token)
        payload = _service(request).catalog(actor)
        response = HTMLResponse(render_marketplace(actor, payload))
        response.set_cookie("cf_session", token, httponly=True, samesite="lax")
        return response

    @app.post("/marketplace/install", response_class=HTMLResponse)
    def marketplace_install(request: Request, plugin_id: str = Form()) -> HTMLResponse:
        actor = _actor(request)
        note = "Installed."
        try:
            _service(request).install(actor, plugin_id, None)
        except GateError as exc:
            note = exc.message
        payload = _service(request).catalog(actor)
        return HTMLResponse(render_marketplace(actor, payload, note))

    @app.post("/marketplace/uninstall", response_class=HTMLResponse)
    def marketplace_uninstall(request: Request, plugin_id: str = Form()) -> HTMLResponse:
        actor = _actor(request)
        note = "Removed."
        try:
            _service(request).uninstall(actor, plugin_id)
        except GateError as exc:
            note = exc.message
        payload = _service(request).catalog(actor)
        return HTMLResponse(render_marketplace(actor, payload, note))

    @app.post("/marketplace/feedback", response_class=HTMLResponse)
    def marketplace_feedback(request: Request, kind: str = Form(), body: str = Form()) -> HTMLResponse:
        actor = _actor(request)
        note = "Feedback saved."
        try:
            _service(request).add_feedback(actor, kind, body)
        except GateError as exc:
            note = exc.message
        payload = _service(request).catalog(actor)
        return HTMLResponse(render_marketplace(actor, payload, note))

    @app.get("/developer", response_class=HTMLResponse)
    def developer_page(request: Request) -> HTMLResponse:
        actor = _actor(request)
        _service(request)._need(actor, "plugins.publish")
        payload = _service(request).catalog(actor)
        return HTMLResponse(render_developer(actor, payload["plugins"]))

    @app.post("/developer/publish", response_class=HTMLResponse)
    def developer_publish(request: Request, manifest_json: str = Form()) -> HTMLResponse:
        import json

        actor = _actor(request)
        try:
            manifest = json.loads(manifest_json)
            _service(request).publish(actor, manifest)
            note = "Published."
        except json.JSONDecodeError:
            note = "manifest JSON is invalid"
        except GateError as exc:
            note = exc.message
        payload = _service(request).catalog(actor)
        return HTMLResponse(render_developer(actor, payload["plugins"], note))

    @app.post("/developer/deprecate", response_class=HTMLResponse)
    def developer_deprecate(request: Request, plugin_id: str = Form()) -> HTMLResponse:
        actor = _actor(request)
        try:
            _service(request).deprecate(actor, plugin_id)
            note = "Deprecated."
        except GateError as exc:
            note = exc.message
        payload = _service(request).catalog(actor)
        return HTMLResponse(render_developer(actor, payload["plugins"], note))

    @app.get("/admin", response_class=HTMLResponse)
    def admin_page(request: Request) -> HTMLResponse:
        actor = _actor(request)
        service = _service(request)
        service._need(actor, "org.admin")
        audit = service.list_audit(actor)
        payload = service.catalog(actor)
        return HTMLResponse(render_admin(actor, audit, payload["plugins"]))

    @app.post("/admin/allowlist", response_class=HTMLResponse)
    def admin_allowlist(request: Request, plugin_id: str = Form(), allowed: str = Form()) -> HTMLResponse:
        actor = _actor(request)
        service = _service(request)
        try:
            service.set_allowlist(actor, actor.tenant_id, plugin_id, allowed == "true")
            note = "Allowlist saved."
        except GateError as exc:
            note = exc.message
        audit = service.list_audit(actor)
        payload = service.catalog(actor)
        return HTMLResponse(render_admin(actor, audit, payload["plugins"], note))

    return app


def _service(request: Request) -> Service:
    return request.app.state.service


def _actor(request: Request):
    header = request.headers.get("authorization", "")
    token = ""
    if header.lower().startswith("bearer "):
        token = header.split(" ", 1)[1].strip()
    if not token:
        token = request.cookies.get("cf_session", "")
    if not token:
        raise GateError("unauthorized", "authentication required")
    return actor_from_bearer(request.app.state.store, token)


def _page_actor(request: Request):
    token = request.cookies.get("cf_session", "")
    if not token:
        return None
    return actor_from_bearer(request.app.state.store, token)


def main() -> None:
    import uvicorn

    uvicorn.run("connectorforge.app:create_app", factory=True, host="127.0.0.1", port=8080)
