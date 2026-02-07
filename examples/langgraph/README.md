# LangGraph + Agent Artifacts Demo

This example wires LangGraph nodes to Agent Artifacts transactional memory, skill artifacts, and decision traces.

What it demonstrates:
- Transaction begin, staged memory, validation, and commit/rollback
- Prompt-skill execution with trace logging
- Audit journal and decision trace queries
- Adapter ergonomics: `invoke` manages context + rollback, and `trace_nodes`/`trace_graph` emit observability traces
- Parallel-branch safety via delta-only node updates, context token rehydration, and serialized storage writes
- Finalize guardrails: commit/rollback raise if other branches are still running (disable with `enforce_quiescent_finalize=False`)

Parallel branch setup (TypedDict state schema for safe context merges):

```python
from typing import Annotated, TypedDict

from agent_artifacts.adapters.langgraph import (
    LangGraphContext,
    merge_context,
    merge_context_token,
)


class State(TypedDict):
    _agent_artifacts: Annotated[LangGraphContext, merge_context]
    _agent_artifacts_tx_id: Annotated[str, merge_context_token]
```

## Starter App

For a minimal, zero-friction entry point, run:

```bash
pip install -e ".[langgraph]"
python examples/langgraph/starter_app/app.py
```

## Run

pip install -e ".[langgraph]"
python examples/langgraph/demo.py

The script prints:
- Final graph state (minus internal context)
- Committed memory entries count
- Recorded trace decisions
- Journal event types

## Parallel Branch Demo

pip install -e ".[langgraph]"
python examples/langgraph/parallel_demo.py

The script prints:
- Final graph state after branch merge
- Committed memory entries count
- Recorded trace decisions

## Streaming Demo

pip install -e ".[langgraph]"
python examples/langgraph/stream_demo.py

The script prints:
- Streamed state updates
- Transaction status
- Committed memory entries count

## Reference Demo

pip install -e ".[langgraph]"
python examples/langgraph/reference_demo.py

The script prints:
- End-to-end state including subgraph results
- Parent and subgraph edge paths
- Correlation ID propagation
- Metrics hook summary

## Async Demo (Adapter)

Use `ainvoke` and `wrap_node_async` with async graphs:

```python
from agent_artifacts.adapters.langgraph import LangGraphAdapter

adapter = LangGraphAdapter(storage)

async def node(state, ctx):
    return {"answer": "async ok"}

graph.add_node("node", adapter.wrap_node_async(node))
app = graph.compile()

result, ctx = await adapter.ainvoke(app, {"input": "hi"}, actor="demo", reason="async run")
```

## Streaming Demo (Adapter)

Stream updates from a compiled graph:

```python
for update in adapter.stream(app, {"input": "hi"}, actor="demo", reason="stream"):
    print(update)
```

## Transaction Scope Policy

By default the adapter uses one transaction per graph run (`tx_scope="run"`). For subgraphs
that need their own transaction, call `adapter.invoke` with `tx_scope="subgraph"`. The adapter
will create a child transaction, tag lineage with `parent_tx_id`, and restore the parent
context after the subgraph finishes.

```python
def run_subgraph(state: State, ctx: LangGraphContext) -> dict:
    result, _ = adapter.invoke(
        subgraph_app,
        state,
        tx_scope="subgraph",
    )
    return result
```

## Adapter API Contract

The stable adapter contract (context keys, tx_scope semantics, trace metadata) is documented in:
[LangGraph adapter guide](../../docs/langgraph-adapter.md).

The ergonomics RFC is tracked in:
[LangGraph adapter ergonomics RFC](../../docs/rfcs/0001-langgraph-adapter-ergonomics.md).

## Metrics Hook

Provide a lightweight metrics hook to capture adapter events:

```python
from agent_artifacts.adapters.langgraph import (
    LangGraphAdapter,
    LANGGRAPH_METRIC_MEMORY_STAGED,
    LANGGRAPH_METRIC_TX_COMMITTED,
    LANGGRAPH_METRIC_TX_ROLLED_BACK,
)


class Metrics:
    def increment(self, name: str, value: int = 1, *, tags: dict | None = None) -> None:
        print("metric", name, value, tags)


adapter = LangGraphAdapter(storage, metrics_hook=Metrics())
```
