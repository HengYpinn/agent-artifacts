# Claude Desktop + Claude Code MCP Setup

This guide shows how to connect Claude Desktop and Claude Code to the Agent Artifacts MCP server.

## Claude Desktop (stdio)

Create or edit the Claude Desktop config file:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\\Claude\\claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`

Example config:

```json
{
  "mcpServers": {
    "agent-artifacts": {
      "command": "agent-artifacts-mcp",
      "args": ["--backend", "sqlite", "--db", "/path/to/agent-artifacts.db"]
    }
  }
}
```

Restart Claude Desktop after editing the file.

## Claude Code (import from Desktop)

If you already configured Claude Desktop, you can import it into Claude Code:

```bash
claude mcp add-from-claude-desktop
```

## Claude Code (direct JSON)

You can also add servers directly via JSON:

```bash
claude mcp add-json -s agent-artifacts '{
  "command": "agent-artifacts-mcp",
  "args": ["--backend", "sqlite", "--db", "/path/to/agent-artifacts.db"]
}'
```
