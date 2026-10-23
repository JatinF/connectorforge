package main

import (
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"strings"
)

var (
	pluginID  = regexp.MustCompile(`^[a-z][a-z0-9-]{1,40}$`)
	toolName  = regexp.MustCompile(`^[a-z][a-z0-9_]{1,40}$`)
	versionRe = regexp.MustCompile(`^[0-9]+\.[0-9]+\.[0-9]+$`)
	known     = map[string][]string{
		"issue-tracker":    {"list_issues", "get_issue", "create_issue", "update_issue_status"},
		"knowledge-search": {"search_docs", "get_doc"},
		"team-calendar":    {"list_events", "get_event", "create_event"},
		"status-notes":     {"list_notes"},
	}
)

func Validate(manifest map[string]any) error {
	id, _ := manifest["plugin_id"].(string)
	if !pluginID.MatchString(id) {
		return fmt.Errorf("plugin_id is invalid")
	}
	expected, ok := known[id]
	if !ok {
		return fmt.Errorf("no in-process connector for this plugin")
	}
	if manifest["connector_key"] != id {
		return fmt.Errorf("connector_key must match plugin_id")
	}
	for _, field := range []string{"name", "summary", "category"} {
		value, _ := manifest[field].(string)
		if strings.TrimSpace(value) == "" {
			return fmt.Errorf("%s is required", field)
		}
	}
	version, _ := manifest["version"].(string)
	if !versionRe.MatchString(version) {
		return fmt.Errorf("version is invalid")
	}
	tools, ok := manifest["tools"].([]any)
	if !ok || len(tools) == 0 {
		return fmt.Errorf("tools are required")
	}
	names := make([]string, 0, len(tools))
	seen := map[string]bool{}
	for _, item := range tools {
		tool, ok := item.(map[string]any)
		if !ok {
			return fmt.Errorf("tool name is invalid")
		}
		name, _ := tool["name"].(string)
		if !toolName.MatchString(name) {
			return fmt.Errorf("tool name is invalid")
		}
		description, _ := tool["description"].(string)
		if strings.TrimSpace(description) == "" {
			return fmt.Errorf("tool description is required")
		}
		readOnly, isBool := tool["readOnlyHint"].(bool)
		if !isBool {
			return fmt.Errorf("readOnlyHint is required")
		}
		if !readOnly {
			destructive, _ := tool["destructiveHint"].(bool)
			if !destructive {
				return fmt.Errorf("write tools must set destructiveHint")
			}
		}
		scopes, ok := tool["scopes"].([]any)
		if !ok || len(scopes) == 0 {
			return fmt.Errorf("tool scopes are required")
		}
		for _, scope := range scopes {
			text, ok := scope.(string)
			if !ok || text == "" {
				return fmt.Errorf("tool scopes are required")
			}
		}
		if seen[name] {
			return fmt.Errorf("tool names must be unique")
		}
		seen[name] = true
		names = append(names, name)
	}
	if len(names) != len(expected) {
		return fmt.Errorf("tool list does not match the in-process connector")
	}
	for index, name := range expected {
		if names[index] != name {
			return fmt.Errorf("tool list does not match the in-process connector")
		}
	}
	return nil
}

func validateFile(path string) error {
	raw, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	var manifest map[string]any
	if err := json.Unmarshal(raw, &manifest); err != nil {
		return err
	}
	return Validate(manifest)
}
