# RFC 0001: LangGraph Adapter Ergonomics

Status: Draft
Owner: Agent Artifacts maintainers
Created: 2026-01-24

## Summary

Define and validate the LangGraph adapter ergonomics before declaring the API stable. This RFC
captures the expected usage patterns, invariants, and observability contract for:

- `tx_scope` lifecycle (`run` vs `subgraph`)
- Context key behavior
- Edge path tracing
- Correlation IDs
- Metrics hooks

## Motivation

We want a small, predictable adapter surface that is safe under parallelism and subgraphs,
and easy to integrate with application observability. The goal is to lock the developer
experience for the LangGraph adapter before a public release.

## Proposed Contract (Current Implementation)

### Transaction Scope

`tx_scope` controls transaction creation and reuse:

- `run`: reuse the context from state (or explicit `context`). If none exists, create a new
  transaction using `actor` and `reason`.
- `subgraph`: always create a child transaction. When a parent context exists, the child lineage
  records `parent_tx_id` and the parent context is restored in the returned state.

### Context Keys

Defaults (constants):

- `_agent_artifacts` (context object)
- `_agent_artifacts_tx_id` (context token)
- `_agent_artifacts_edge_path` (edge path trace)

Invariants:

- `adapter.invoke(...)` always returns state containing context keys.
- `adapter.wrap_node(...)` returns delta updates and always includes context keys.
- Context object and token must match.

### Edge Path Tracing

When `trace_edge_path=True`, the adapter writes `_agent_artifacts_edge_path` to state and emits
node traces with:

- `metadata.edge_path` (list of node names)
- `metadata.edge_to` (current node)
- `metadata.edge_from` (previous node, when available)

### Correlation IDs

`correlation_id` can be provided to `adapter.invoke(...)` and is stored in lineage. Subgraphs
inherit it from the parent unless explicitly overridden.

### Metrics Hook

Provide a hook with `increment(name, value=1, tags=None)` to collect counts:

- `agent_artifacts.memory.staged` (value = staged entry count)
- `agent_artifacts.tx.committed`
- `agent_artifacts.tx.rolled_back`

Tags include `tx_id`, `tx_scope`, and `correlation_id` when available.

## Reference Implementation

Reference demo:

- [Reference demo](../../examples/langgraph/reference_demo.py)

Contract doc:

- [LangGraph adapter guide](../langgraph-adapter.md)

## Open Questions

- Should `_agent_artifacts_edge_path` be treated as a required key or optional in typed schemas?
- Should correlation IDs be required for all adapter invokes in production?
- Should metrics hooks be promoted to a core adapter interface shared by all adapters?
- Do we need an explicit edge path reset between subgraphs?

## Feedback Requested

Please open an issue or PR referencing this RFC with:

- Example of a missing use case or ergonomic friction
- Any conflicts with existing LangGraph usage patterns
- Suggestions for naming or contract changes
