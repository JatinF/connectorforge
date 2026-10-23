package main

import "testing"

func TestExampleManifests(t *testing.T) {
	files := []string{
		"../examples/issue-tracker/plugin.json",
		"../examples/knowledge-search/plugin.json",
		"../examples/team-calendar/plugin.json",
		"../examples/status-notes/plugin.json",
	}
	for _, path := range files {
		if err := validateFile(path); err != nil {
			t.Fatalf("%s: %v", path, err)
		}
	}
}

func TestWriteToolRequiresDestructiveHint(t *testing.T) {
	manifest := map[string]any{
		"plugin_id":     "issue-tracker",
		"connector_key": "issue-tracker",
		"name":          "Issue Tracker",
		"summary":       "Find issues, create tickets and update workflow status.",
		"category":      "Operations",
		"version":       "1.0.0",
		"tools": []any{
			map[string]any{
				"name":         "list_issues",
				"description":  "List tickets in the caller org.",
				"scopes":       []any{"tickets.read"},
				"readOnlyHint": false,
			},
		},
	}
	err := Validate(manifest)
	if err == nil || err.Error() != "write tools must set destructiveHint" {
		t.Fatalf("got %v", err)
	}
}

func TestUnknownConnectorIsRejected(t *testing.T) {
	err := Validate(map[string]any{
		"plugin_id":     "remote-shell",
		"connector_key": "remote-shell",
		"name":          "Remote",
		"summary":       "No",
		"category":      "Other",
		"version":       "1.0.0",
		"tools": []any{
			map[string]any{
				"name":         "list_issues",
				"description":  "nope",
				"scopes":       []any{"tickets.read"},
				"readOnlyHint": true,
			},
		},
	})
	if err == nil || err.Error() != "no in-process connector for this plugin" {
		t.Fatalf("got %v", err)
	}
}
