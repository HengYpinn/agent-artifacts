# AutoGen + MCP Setup

This guide shows how to connect AutoGen to the Agent Artifacts MCP server using the
AutoGen MCP Workbench.

## Install (AutoGen MCP)

AutoGen's MCP tooling lives in `autogen-ext` and requires the MCP extra.

```bash
pip install -U "autogen-ext[mcp]"
```

## Start Agent Artifacts MCP (stdio)

```bash
agent-artifacts-mcp --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

## Use McpWorkbench (stdio)

This uses AutoGen's MCP Workbench to list and call tools from Agent Artifacts over stdio.

```python
from autogen_ext.tools.mcp import McpWorkbench, StdioServerParams

server_params = StdioServerParams(
    command="agent-artifacts-mcp",
    args=["--backend", "sqlite", "--db", "/path/to/agent-artifacts.db"],
)

async with McpWorkbench(server_params) as workbench:
    tools = await workbench.list_tools()
    # pass tools to your agent / model client
```

## Use McpWorkbench (SSE)

If you expose the MCP server over legacy SSE, start the HTTP server with `--enable-legacy-sse` and point AutoGen at `/sse`.

```bash
agent-artifacts-mcp-http --enable-legacy-sse --host 127.0.0.1 --port 8001 --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

```python
from autogen_ext.tools.mcp import McpWorkbench, SseServerParams

server_params = SseServerParams(
    url="http://localhost:8001/sse"
)

async with McpWorkbench(server_params) as workbench:
    tools = await workbench.list_tools()
```

## Notes

- AutoGen's MCP support is provided via the MCP Workbench abstraction.
- Stdio mode runs a local command, so only connect to trusted MCP servers.
