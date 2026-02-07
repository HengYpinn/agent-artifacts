# MCP HTTP Example

This example calls the MCP server over HTTP (streamable HTTP on `/mcp`).

## Run

Start the MCP HTTP server:

```bash
pip install -e ".[service]"
agent-artifacts-mcp-http --host 127.0.0.1 --port 8001 --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

Run the demo client:

```bash
python examples/mcp/http_client.py --url http://127.0.0.1:8001/mcp
```

The script initializes the session, lists tools, calls `skills.list`, and fetches
one prompt if any prompt-type skills are present in the database.
