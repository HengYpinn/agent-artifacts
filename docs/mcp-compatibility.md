# MCP Compatibility Matrix

This doc summarizes the MCP features currently supported by Agent Artifacts and the transport
options you can use today.

## Transports

| Transport | Status | Notes |
| --- | --- | --- |
| stdio | Supported | Default for local clients (Cursor, Claude Desktop, etc.). |
| HTTP (/mcp) | Supported | Streamable HTTP POST with optional SSE on GET /mcp. |
| Legacy SSE (/sse + /messages/{id}) | Supported (optional) | Enable with `--enable-legacy-sse`. |

## Protocol Features

| Feature | Status | Notes |
| --- | --- | --- |
| initialize + notifications/initialized | Supported | Enforced initialize-first ordering. |
| Protocol version negotiation | Supported | Date-based `protocolVersion` negotiation. |
| tools/list + tools/call | Supported | Cursor-based pagination with `cursor`/`nextCursor`. |
| prompts/list + prompts/get | Supported | Prompt skills exposed as MCP prompts. |
| resources/list + resources/read | Supported | Read-only snapshots. |
| resources/templates/list | Supported | Queryable resource templates. |
| resources/subscribe + unsubscribe | Supported | Emits resource change notifications. |
| notifications/resources/updated | Supported | Fires when subscribed resource changes. |
| notifications/resources/list_changed | Supported | Fires when resource registry changes. |
| Structured tool outputs | Supported | Returns `content` + `structuredContent`. |
| outputSchema in tool defs | Supported | Derived from tool JSON schema. |
| completion/complete | Supported | Schema-derived + known refs (tools, prompts, skills, resources). |
| logging/setLevel | Supported | Emits log messages as MCP notifications. |

## Not Yet Implemented

- Prompt list change notifications (only resources list change events are emitted).
- Sampling, roots, and elicitation workflows.

## Client Guides

- Cursor: [MCP setup](mcp-cursor.md)
- Windsurf: [MCP setup](mcp-windsurf.md)
- Claude Desktop + Claude Code: [MCP setup](mcp-claude.md)
- AutoGen: [MCP setup](mcp-autogen.md)
- OpenAI Agents SDK: [MCP setup](mcp-openai-agents.md)
- OpenCode: [MCP setup](mcp-opencode.md)

