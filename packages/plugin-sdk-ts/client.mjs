/** Small fetch client for the local marketplace API. */

export class ConnectorClient {
  constructor({ fetchImpl, baseUrl, token }) {
    this.fetchImpl = fetchImpl;
    this.baseUrl = String(baseUrl).replace(/\/$/, "");
    this.token = token;
  }

  catalog(query = "") {
    const suffix = query ? `?q=${encodeURIComponent(query)}` : "";
    return this.request(`/v1/catalog${suffix}`);
  }

  install(pluginId, scopes) {
    const body = { plugin_id: pluginId };
    if (scopes) {
      body.scopes = scopes;
    }
    return this.request("/v1/installations", { method: "POST", body });
  }

  invoke(pluginId, tool, args = {}) {
    return this.request("/v1/invoke", {
      method: "POST",
      body: { plugin_id: pluginId, tool, arguments: args },
    });
  }

  async request(path, options = {}) {
    const response = await this.fetchImpl(`${this.baseUrl}${path}`, {
      method: options.method || "GET",
      headers: {
        authorization: `Bearer ${this.token}`,
        "content-type": "application/json",
      },
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.message || `request failed: ${response.status}`);
    }
    return payload;
  }
}
