# MCP Client Setup

This guide shows how to connect common MCP clients to the Agent Artifacts MCP server.

## Cursor (IDE)

Create a project-level config at `.cursor/mcp.json` or a global config at
`~/.cursor/mcp.json` (see [Cursor guide](mcp-cursor.md) for details):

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

Notes:
- Use an absolute path for the SQLite DB to avoid working-directory issues.
- Restart Cursor after editing the config.

## Windsurf (Cascade)

Windsurf uses an MCP config file that can be opened via the Cascade "Configure" button.
See [Windsurf guide](mcp-windsurf.md) for the exact path and a copy-paste config.

## Claude Desktop (general desktop client)

Update the Claude Desktop config file and restart the app.

Windows path:

```
%APPDATA%\Claude\claude_desktop_config.json
```

Example configuration:

```json
{
  "mcpServers": {
    "agent-artifacts": {
      "command": "agent-artifacts-mcp",
      "args": ["--backend", "sqlite", "--db", "C:/Users/you/.agent-artifacts/agent-artifacts.db"]
    }
  }
}
```

Notes:
- Restart Claude Desktop after editing the config.
- You can reuse the same DB file across multiple clients.

## Claude Code

Claude Code can import MCP servers from Claude Desktop or add them via JSON.
See [Claude guide](mcp-claude.md) for the exact commands and examples.

## AutoGen (MCP Workbench)

AutoGen can connect to MCP servers via its MCP Workbench. See [AutoGen guide](mcp-autogen.md)
for a minimal stdio/SSE setup example.

## OpenAI Agents SDK

The OpenAI Agents SDK can connect to MCP servers via stdio or Streamable HTTP.
See [OpenAI Agents SDK guide](mcp-openai-agents.md) for runnable examples.

## OpenCode

OpenCode supports MCP servers via its config file. See [OpenCode guide](mcp-opencode.md) for
copy-paste configs that launch `agent-artifacts-mcp` locally or connect over HTTP.
