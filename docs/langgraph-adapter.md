# LangGraph Adapter API Contract (Stable)

This document locks the public adapter contract for `agent_artifacts.adapters.langgraph`.
The `agent_artifacts.experimental.adapters.langgraph` path remains as a deprecated shim.

## Stable Defaults (Constants)

Import these when you need to align custom schemas or tooling:

```python
from agent_artifacts.adapters.langgraph import (
    LANGGRAPH_CONTEXT_KEY,
    LANGGRAPH_CONTEXT_TOKEN_KEY,
    LANGGRAPH_CORRELATION_ID_KEY,
    LANGGRAPH_EDGE_PATH_KEY,
    LANGGRAPH_ERROR_TRACE_DECISION,
    LANGGRAPH_GRAPH_TRACE_DECISION,
    LANGGRAPH_METRIC_MEMORY_STAGED,
    LANGGRAPH_METRIC_TX_COMMITTED,
    LANGGRAPH_METRIC_TX_ROLLED_BACK,
    LANGGRAPH_NODE_TRACE_DECISION,
)
```

Defaults:
- `LANGGRAPH_CONTEXT_KEY = "_agent_artifacts"`
- `LANGGRAPH_CONTEXT_TOKEN_KEY = "_agent_artifacts_tx_id"`
- `LANGGRAPH_EDGE_PATH_KEY = "_agent_artifacts_edge_path"`
- `LANGGRAPH_CORRELATION_ID_KEY = "correlation_id"`
- `LANGGRAPH_NODE_TRACE_DECISION = "graph.node"`
- `LANGGRAPH_GRAPH_TRACE_DECISION = "graph.run"`
- `LANGGRAPH_ERROR_TRACE_DECISION = "graph.error"`

## Transaction Scope (`tx_scope`)

`tx_scope` controls how transactions are created and reused.

- `run` (default): reuse the context from state (or explicit `context`). If none exists, create a new transaction using `actor` and `reason`.
- `subgraph`: always create a child transaction. When a parent context exists, the child lineage records `parent_tx_id` and the parent context is restored in the returned state.

Lineage fields:
- `tx_scope`: always set (`run` or `subgraph`)
- `parent_tx_id`: set for child transactions
- `correlation_id`: always set on invoke/start_context (inherits from parent unless overridden)

## Correlation IDs

Use `correlation_id` to link traces across graph runs and subgraphs:

```python
adapter.invoke(app, state, actor="demo", reason="run", correlation_id="corr-123")
```

If a parent context exists, subgraphs inherit its correlation ID unless explicitly overridden.

Query traces by correlation ID:

```python
from agent_artifacts.api import trace_query

traces = list(trace_query(storage, correlation_id="corr-123", limit=50))
```

## Context Key Invariants

- `adapter.invoke(...)` always returns state containing both context keys.
- `adapter.wrap_node(...)` returns **delta updates** (not merged state) and always includes both context keys.
- `adapter.wrap_node_async(...)` provides the same behavior for async LangGraph nodes.
- When `trace_edge_path=True`, the adapter writes `LANGGRAPH_EDGE_PATH_KEY` into state.
- Context object and token must match; mismatch raises `LangGraphAdapterError`.

## Async Support

Use `ainvoke` for async graphs and `wrap_node_async` for async node functions:

```python
result, ctx = await adapter.ainvoke(app, state, actor="demo", reason="async run")

async def node(state, ctx):
    ...

graph.add_node("node", adapter.wrap_node_async(node))
```

`ainvoke` falls back to running sync `invoke` in a thread when `ainvoke` is unavailable.

## Streaming Support

Use `stream`/`astream` to wrap LangGraph streaming runs:

```python
for update in adapter.stream(app, state, actor="demo", reason="stream"):
    ...

async for update in adapter.astream(app, state, actor="demo", reason="astream"):
    ...
```

Each streamed update is normalized to include the context keys. If `finalize=True`, the
adapter validates and commits after the stream is fully consumed. If the stream is
cancelled early and `finalize_on_cancel=True` (default), the adapter rolls back the
transaction instead of leaving it open.

Some LangGraph stream modes yield non-dict events. By default these are passed through
unchanged (`allow_non_dict_events=True`). Set it to `False` to enforce dict-only streams.

## Context Rehydration

If a state only carries `LANGGRAPH_CONTEXT_TOKEN_KEY`, the adapter will attempt to
rehydrate a `LangGraphContext` by loading the transaction from storage. This enables
cross-process resumes for long-running runs.

## Prompt Injection Hook

The adapter exposes a `prepare_prompt` helper that runs `AdapterPipeline.before_prompt`.
You can also pass a memory injection hook directly in the constructor:

```python
from agent_artifacts.memory import MemoryInjectionHook, MemoryInjectionConfig, MemoryQueryConfig

adapter = LangGraphAdapter(
    storage,
    memory_injection=MemoryInjectionHook(
        query=MemoryQueryConfig(keys=["user.preference.deploy_mode"], limit=10),
        config=MemoryInjectionConfig(max_tokens=120),
    ),
)

prompt = adapter.prepare_prompt(base_prompt, ctx)
```

## Trace Contract

Node traces (`decision="graph.node"`):
- `metadata.node` (node name)
- `metadata.status` ("success" or "error")
- `metadata.duration_ms` (int)
- `metadata.tx_scope` ("run" or "subgraph")
- `metadata.edge_path` (list of node names)
- `metadata.edge_to` (current node)
- Optional: `metadata.edge_from` (previous node)
- Optional: `metadata.state_keys`, `metadata.error`, `metadata.exception`

Graph traces (`decision="graph.run"`):
- `metadata.duration_ms` (int)
- `metadata.tx_scope` ("run" or "subgraph")
- Optional: `metadata.exception`

Graph error traces (`decision="graph.error"`):
- Emitted when `trace_graph` is disabled and `trace_on_error` is True.

## Metrics Hook

Provide a `MetricsHook` with an `increment(...)` method to capture counts:

```python
class MyMetrics:
    def increment(self, name: str, value: int = 1, *, tags: dict | None = None) -> None:
        ...

adapter = LangGraphAdapter(storage, metrics_hook=MyMetrics())
```

Events:
- `LANGGRAPH_METRIC_MEMORY_STAGED` (value = number of entries staged)
- `LANGGRAPH_METRIC_TX_COMMITTED`
- `LANGGRAPH_METRIC_TX_ROLLED_BACK`

Tags include `tx_id`, `tx_scope`, and `correlation_id` when available.

## Deprecations / Compatibility Notes

- The adapter no longer returns merged state from `wrap_node`. Treat node outputs as deltas and rely on LangGraph reducers for merges.
- Overriding `context_key` / `context_token_key` is supported but you must update TypedDict reducers accordingly; behavior outside the defaults is not guaranteed.

## Lifecycle Finalize Hook

You can finalize a transaction automatically at the end of `invoke`/`ainvoke`:

```python
adapter = LangGraphAdapter(storage, default_validation=my_pipeline)
result, ctx = adapter.invoke(app, state, finalize=True)
```

The adapter runs validation, then commits on approval or rolls back otherwise. Configure
the pipeline and approval status via `finalize_pipeline`, `finalize_approved_status`, and
`finalize_rollback_reason`.
