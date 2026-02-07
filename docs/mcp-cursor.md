# Cursor + MCP Setup

This guide shows how to connect Cursor to the Agent Artifacts MCP server over stdio.

## Quick Start (Project)

Create `.cursor/mcp.json` at the root of your project:

```json
{
  "mcpServers": {
    "agent-artifacts": {
      "type": "stdio",
      "command": "agent-artifacts-mcp",
      "args": ["--backend", "sqlite", "--db", "C:/Users/you/.agent-artifacts/agent-artifacts.db"]
    }
  }
}
```

Restart Cursor after editing the file.

## Global Config (All Projects)

Create or edit `~/.cursor/mcp.json` and reuse the same config structure.

## Notes

- Use an absolute path for the SQLite DB to avoid working-directory issues.
- You can reuse the same DB path across multiple clients.
- For advanced clients, you can expose Agent Artifacts over SSE/HTTP later; stdio is the simplest path.
