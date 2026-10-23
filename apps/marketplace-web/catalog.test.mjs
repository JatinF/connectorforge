import assert from "node:assert/strict";
import test from "node:test";

import { catalogCards } from "./catalog.mjs";

const plugins = [
  {
    plugin_id: "issue-tracker",
    name: "Issue Tracker",
    summary: "Find issues, create tickets and update workflow status.",
    tools: [
      { name: "list_issues", scopes: ["tickets.read"] },
      { name: "get_issue", scopes: ["tickets.read"] },
      { name: "create_issue", scopes: ["tickets.write"] },
      { name: "update_issue_status", scopes: ["tickets.write"] },
    ],
  },
  {
    plugin_id: "knowledge-search",
    name: "Knowledge Search",
    summary: "Search internal documentation with source references.",
    tools: [
      { name: "search_docs", scopes: ["docs.read"] },
      { name: "get_doc", scopes: ["docs.read"] },
    ],
  },
  {
    plugin_id: "team-calendar",
    name: "Team Calendar",
    summary: "Read schedules and create approved events.",
    tools: [
      { name: "list_events", scopes: ["calendar.read"] },
      { name: "get_event", scopes: ["calendar.read"] },
      { name: "create_event", scopes: ["calendar.write"] },
    ],
  },
];

test("cards follow the catalog instead of a fixed count", () => {
  const view = catalogCards(plugins, ["knowledge-search"]);
  assert.equal(view.available, 3);
  assert.equal(view.cards[0].toolLabel, "4 MCP tools");
  assert.equal(view.cards[0].scopes, "tickets.read, tickets.write");
  assert.equal(view.cards[0].action, "Install");
  assert.equal(view.cards[1].toolLabel, "2 MCP tools");
  assert.equal(view.cards[1].action, "Uninstall");
  assert.equal(view.cards[1].installed, true);
  assert.equal(view.cards[2].toolLabel, "3 MCP tools");
  assert.equal(view.cards[2].scopes, "calendar.read, calendar.write");
  const actions = view.cards.map((card) => card.action);
  assert.equal(actions.includes("Install demo"), false);
  const withNotes = catalogCards(
    plugins.concat([{ plugin_id: "status-notes", name: "Status Notes", summary: "Notes", tools: [{ name: "list_notes", scopes: ["notes.read"] }] }]),
    [],
  );
  assert.equal(withNotes.available, 4);
});
