/** Dependency-free catalog view. The served pages are the Python app. */

export function catalogCards(plugins, installedIds) {
  const installed = new Set(installedIds);
  return {
    available: plugins.length,
    cards: plugins.map((plugin) => {
      const scopes = [];
      for (const tool of plugin.tools) {
        for (const scope of tool.scopes) {
          if (!scopes.includes(scope)) {
            scopes.push(scope);
          }
        }
      }
      const isInstalled = installed.has(plugin.plugin_id);
      return {
        pluginId: plugin.plugin_id,
        name: plugin.name,
        summary: plugin.summary,
        toolCount: plugin.tools.length,
        toolLabel: `${plugin.tools.length} MCP tools`,
        scopes: scopes.join(", "),
        installed: isInstalled,
        action: isInstalled ? "Uninstall" : "Install",
      };
    }),
  };
}
