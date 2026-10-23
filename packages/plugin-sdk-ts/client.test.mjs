import assert from "node:assert/strict";
import test from "node:test";

import { ConnectorClient } from "./client.mjs";

test("client sends the bearer and reads the catalog", async () => {
  const calls = [];
  const fetchImpl = async (url, options) => {
    calls.push({ url, options });
    return {
      ok: true,
      status: 200,
      json: async () => ({ plugins: [{ plugin_id: "issue-tracker" }], count: 1 }),
    };
  };
  const client = new ConnectorClient({
    fetchImpl,
    baseUrl: "http://connectorforge.local/",
    token: "dev-member-north",
  });
  const body = await client.catalog("calendar");
  assert.equal(body.count, 1);
  assert.equal(calls[0].url, "http://connectorforge.local/v1/catalog?q=calendar");
  assert.equal(calls[0].options.headers.authorization, "Bearer dev-member-north");
  const installed = await client.install("issue-tracker");
  assert.equal(installed.count, 1);
  assert.equal(JSON.parse(calls[1].options.body).plugin_id, "issue-tracker");
});

test("client surfaces a server error message", async () => {
  const fetchImpl = async () => ({
    ok: false,
    status: 403,
    json: async () => ({ error: "denied", message: "missing scope tools.invoke" }),
  });
  const client = new ConnectorClient({
    fetchImpl,
    baseUrl: "http://connectorforge.local",
    token: "dev-admin-north",
  });
  await assert.rejects(() => client.invoke("issue-tracker", "list_issues"), /missing scope tools.invoke/);
});
