# Windsurf (Cascade) + MCP Setup

This guide shows how to connect Windsurf Cascade to the Agent Artifacts MCP server.

## Config File Location

Windsurf uses an MCP config JSON file. Depending on your client version, you may see one of:

- `~/.codeium/windsurf/mcp_config.json`
- `~/.codeium/mcp_config.json`

Use the "Configure" button in Cascade to open the active file path if you're unsure.

## Example (stdio)

```json
{
  "mcpServers": {
    "agent-artifacts": {
      "command": "agent-artifacts-mcp",
      "args": ["--backend", "sqlite", "--db", "/path/to/agent-artifacts.db"],
      "env": {}
    }
  }
}
```

Restart Windsurf after saving the file.

## Notes

- Windsurf supports stdio MCP servers and, in some versions, HTTP/SSE transports.
- Some MCP directory listings mention tool-only support; verify in your client settings.
