"""Python client. Pass a TestClient or any object with the same request methods."""


class ConnectorClient:
    def __init__(self, client, token: str) -> None:
        self._client = client
        self._token = token

    def catalog(self, query: str = "") -> dict:
        response = self._client.get("/v1/catalog", params={"q": query}, headers=self._headers())
        return self._json(response)

    def publish(self, manifest: dict) -> dict:
        response = self._client.post("/v1/plugins", json=manifest, headers=self._headers())
        return self._json(response)

    def install(self, plugin_id: str, scopes: list[str] | None = None) -> dict:
        body: dict[str, object] = {"plugin_id": plugin_id}
        if scopes is not None:
            body["scopes"] = scopes
        response = self._client.post("/v1/installations", json=body, headers=self._headers())
        return self._json(response)

    def uninstall(self, plugin_id: str) -> dict:
        response = self._client.delete(f"/v1/installations/{plugin_id}", headers=self._headers())
        return self._json(response)

    def invoke(self, plugin_id: str, tool: str, arguments: dict | None = None) -> dict:
        response = self._client.post(
            "/v1/invoke",
            json={"plugin_id": plugin_id, "tool": tool, "arguments": arguments or {}},
            headers=self._headers(),
        )
        return self._json(response)

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}"}

    def _json(self, response) -> dict:
        payload = response.json()
        if response.status_code >= 400:
            raise RuntimeError(payload.get("message", response.text))
        return payload
