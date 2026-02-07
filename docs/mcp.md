# MCP Server

Agent Artifacts exposes a lightweight MCP (Model Context Protocol) server over stdio. It makes skills,
transactional memory, and traces callable as tools by MCP-aware clients.

## Run

```bash
pip install agent-artifacts
agent-artifacts-mcp --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

Configuration precedence matches the CLI: args > env vars > config file > defaults.

## HTTP / SSE (optional)

The HTTP server uses FastAPI and uvicorn. Install service extras:

```bash
pip install "agent-artifacts[service]"
```

Run Streamable HTTP (with optional SSE on `GET /mcp`):

```bash
agent-artifacts-mcp-http --host 127.0.0.1 --port 8001 --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

Legacy SSE transport endpoints are available with `--enable-legacy-sse`:

```bash
agent-artifacts-mcp-http --enable-legacy-sse --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

Origin allowlist (recommended for HTTP/SSE):

```bash
agent-artifacts-mcp-http --allowed-origins "http://localhost,http://127.0.0.1"
```

You can also set `AGENT_ARTIFACTS_MCP_ALLOWED_ORIGINS` or `mcp.allowed_origins` in the config file.

## Protocol shape (JSON-RPC over stdio)

Each request is a single JSON object per line. Responses are written as JSON per line.

Initialize:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","clientInfo":{"name":"demo","version":"0.1"}}}
```

After `initialize`, clients must send the MCP notification:

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

List tools:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
```

Tool calls return both `content` (text) and `structuredContent` (JSON).

## Tools

- `skills.list`: list skills with filters
- `skills.get`: fetch a skill by ref
- `skills.resolve`: render skill refs into a prompt chunk
- `skills.execute`: execute a skill with inputs, retries, and optional trace logging
- `memory.tx_begin`: begin a transaction
- `memory.tx_stage`: stage entries
- `memory.tx_validate`: validate entries
- `memory.tx_commit`: commit entries
- `memory.tx_rollback`: rollback a transaction
- `memory.list`: list committed memory
- `memory.list_staged`: list staged memory
- `trace.log`: record a decision trace
- `trace.list`: query traces

## Prompts

- `prompts.list`: list prompt skills as MCP prompts (cursor pagination)
- `prompts.get`: render a prompt by name (and optional arguments)

Prompt argument descriptions are derived from the skill input schema:

- If `inputs` is a JSON Schema object, each argument uses the property's `description`
  (or `title` when `description` is missing).
- If `inputs` uses the shorthand mapping form, you may provide per-field metadata like:

```yaml
inputs:
  text:
    type: string
    description: Text to summarize.
```

## Completions

The MCP server exposes `completion/complete` for simple argument completions:

- `ref.type="ref/prompt"` suggests values from JSON Schema `enum`, `const`, `examples`, `default`,
  plus `oneOf`/`anyOf`/`allOf` candidates and format/pattern hints when available.
- `ref.type="ref/prompt"` with `argument.name="name"` suggests prompt names.
- `ref.type="ref/tool"` with `argument.name="name"` suggests tool names.
- `ref.type="ref/skill"` with `argument.name="ref"` suggests skill refs (`name@version`,
  `name@tag`, and `name@latest`).
- `ref.type="ref/resource"` suggests known `agent-artifacts://` resource URIs and common query presets.

Completion requests accept an optional `limit` parameter to cap the number of returned values.
For skill ref completions, `name@latest` and tag suggestions are based on the latest version
unless the prefix includes `@`, in which case multiple versions may be suggested.

## Logging

The server accepts `logging/setLevel` and can emit `notifications/message` when log messages
are emitted internally.

## Resources (read-only snapshots)

List resources:

```json
{"jsonrpc":"2.0","id":10,"method":"resources/list"}
```

List resource templates:

```json
{"jsonrpc":"2.0","id":11,"method":"resources/templates/list"}
```

Read a snapshot (URI query params filter the snapshot):

```json
{"jsonrpc":"2.0","id":12,"method":"resources/read","params":{"uri":"agent-artifacts://skills?tags=stable&limit=5"}}
```

Read a single skill (full spec included):

```json
{"jsonrpc":"2.0","id":13,"method":"resources/read","params":{"uri":"agent-artifacts://skills/deploy_fastapi@1.0.0"}}
```

Available resources:

- `agent-artifacts://skills` (optionally `agent-artifacts://skills/<name@version>`)
- `agent-artifacts://memory`
- `agent-artifacts://traces`

Subscribe to a resource URI:

```json
{"jsonrpc":"2.0","id":14,"method":"resources/subscribe","params":{"uri":"agent-artifacts://skills?tags=stable"}}
```

When a subscribed resource changes (e.g., memory commits or trace writes), the server emits
`notifications/resources/updated` with the resource URI. The server may emit
`notifications/resources/list_changed` when the resource set changes.

## Pagination

`tools/list`, `prompts/list`, `resources/list`, and `resources/templates/list` accept an optional
`cursor` (opaque string) and `limit`. Responses include `nextCursor` when more results are
available.

## Example tool call

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"skills.execute","arguments":{"ref":"summarize@1.0.0","inputs":{"text":"hello"}}}}
```

The response content text is JSON and includes the skill output plus execution metadata.

## Claude Desktop config snippet

Add this to your Claude Desktop MCP configuration (adjust paths/args as needed):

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

## Example client script

Minimal Python client that calls `resources/read`:

```python
import json
import subprocess

proc = subprocess.Popen(
    ["agent-artifacts-mcp", "--backend", "sqlite", "--db", "agent-artifacts.db"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
)

def send(req: dict) -> dict:
    assert proc.stdin is not None
    assert proc.stdout is not None
    proc.stdin.write(json.dumps(req) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())

send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
resp = send(
    {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "resources/read",
        "params": {"uri": "agent-artifacts://skills?limit=3"},
    }
)
print(resp["result"]["contents"][0]["text"])
```
