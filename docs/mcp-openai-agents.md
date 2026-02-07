# OpenAI Agents SDK + MCP Setup

This guide shows how to connect the OpenAI Agents SDK to the Agent Artifacts MCP server.

## Install

```bash
pip install -U openai-agents
```

## Use MCPServerStdio (local)

```python
import asyncio

from agents import Agent, Runner
from agents.mcp import MCPServerStdio


async def main() -> None:
    async with MCPServerStdio(
        name="agent-artifacts",
        params={
            "command": "agent-artifacts-mcp",
            "args": ["--backend", "sqlite", "--db", "/path/to/agent-artifacts.db"],
        },
    ) as agent_artifacts_mcp:
        agent = Agent(
            name="Assistant",
            instructions="Use MCP tools when helpful.",
            mcp_servers=[agent_artifacts_mcp],
        )
        result = await Runner.run(agent, "List available MCP tools.")
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
```

## Use MCPServerStreamableHttp (remote)

If you expose Agent Artifacts over Streamable HTTP, use `MCPServerStreamableHttp`:

```bash
agent-artifacts-mcp-http --host 127.0.0.1 --port 8001 --backend sqlite --db ~/.agent-artifacts/agent-artifacts.db
```

```python
import asyncio

from agents import Agent, Runner
from agents.mcp import MCPServerStreamableHttp


async def main() -> None:
    async with MCPServerStreamableHttp(
        name="agent-artifacts",
        params={"url": "http://localhost:8001/mcp"},
    ) as agent_artifacts_mcp:
        agent = Agent(
            name="Assistant",
            instructions="Use MCP tools when helpful.",
            mcp_servers=[agent_artifacts_mcp],
        )
        result = await Runner.run(agent, "List available MCP tools.")
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
```

## Notes

- The Agents SDK supports stdio, Streamable HTTP, and SSE transports for MCP servers.
- SSE is deprecated in MCP; prefer Streamable HTTP or stdio for new integrations.

