# Benefits & Use-Cases

Agent Artifacts is a modular layer for agent memory correctness, reusable skills, and decision traces.
You can adopt one subpackage at a time (skills, memory, or traces) without committing to the rest.

## Who It's For (Quick Lens)

### Solo devs with a folder of prompt markdowns
- Turn `code-reviewer.md`, `tester.md`, `product-manager.md`, `data-analyst.md` etc. into **versioned prompt skills**.
- Add metadata + optional input schemas when you want structure.
- Result: prompts become discoverable, reusable, and easy to share.

### Vibe coders / rapid prototypers
- Stay lightweight: SQLite + CLI, no services required.
- Use prompt skills for stable reasoning patterns and avoid copy-paste prompts.
- Keep your repo clean with versioned artifacts instead of scattered text.

### Teams running real agents in production
- Use **transactional memory** to prevent bad writes.
- Use **decision traces** for debugging and audits.
- Promote mature workflows into skills with `@stable` tags.

### Regulated or QA-heavy environments
- Validate memory writes before commit (human or policy-based).
- Keep audit trails of why agents took actions.
- Redact or export memory when needed.

## Why People Choose Agent Artifacts

- **Reliability**: reduce memory pollution with commit/rollback flows.
- **Reuse**: turn good prompts and workflows into reusable artifacts.
- **Auditability**: debug agent behavior with trace logs.
- **Portability**: use via adapters (LangGraph/LangChain) or MCP.
- **Control**: cap prompt overhead with injection budgets.

## Use Only What You Need

You can use just one subpackage:

- **Audit-only**: log and query decision traces.
- **Skills-only**: store and version prompt/workflow skills.
- **Memory-only**: transactional memory without skills or traces.

Each module runs on the same storage backend (SQLite by default) but does not require the others.

## Next Steps

- Prompt skills quickstart: [quickstart guide](../examples/quickstart.md)
- MCP server + clients: [MCP server docs](mcp.md) and [MCP clients](mcp-clients.md)
- CLI reference: [CLI reference](cli.md)
- Storage service: [storage service](storage-service.md)
