# OpenCode MCP Setup

OpenCode supports MCP servers (local or remote). Configure the Agent Artifacts MCP server in your
OpenCode config under the `mcp` section.

Config locations (merged by precedence):
- Remote config (from `.well-known/opencode`, if provided by your org)
- Global config (Linux/macOS): `~/.config/opencode/opencode.json`
- Custom config: set `OPENCODE_CONFIG=/path/to/config.json`
- Project config: `opencode.json` in your project root

OpenCode accepts both JSON and JSONC formats. You can name the file `opencode.json`
or `opencode.jsonc`.

## Local (stdio)

Create or edit your config and add a local MCP server. A ready-to-use template lives at
[`configs/mcp-opencode.json`](../configs/mcp-opencode.json):

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "agent-artifacts": {
      "type": "local",
      "command": [
        "agent-artifacts-mcp",
        "--backend",
        "sqlite",
        "--db",
        "C:/Users/you/.agent-artifacts/agent-artifacts.db"
      ],
      "enabled": true
    }
  }
}
```

Notes:
- `type: "local"` tells OpenCode to launch the MCP server as a local process.
- The `command` array is the executable plus arguments.
- Use an absolute DB path to avoid working-directory issues.

## Remote (HTTP)

If you prefer HTTP, run the MCP HTTP server separately and point OpenCode at it:

```bash
agent-artifacts-mcp-http --host 127.0.0.1 --port 8001 --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "agent-artifacts": {
      "type": "remote",
      "url": "http://127.0.0.1:8001/mcp",
      "enabled": true
    }
  }
}
```

Template: [`configs/mcp-opencode-http.json`](../configs/mcp-opencode-http.json).

## Next

- MCP server details: [docs](mcp.md)
- Other client setup guides: [docs](mcp-clients.md)

