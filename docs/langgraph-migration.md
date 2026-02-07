# LangGraph Migration Guide

This guide shows how to migrate a vanilla LangGraph app to use the stable Agent Artifacts
LangGraph adapter with transactional memory, skill artifacts, and decision traces.

## Prerequisites

```bash
pip install "agent-artifacts[langgraph]"
```

## Step 1: Extend your state with Agent Artifacts context keys

```python
from typing import Annotated, TypedDict

from agent_artifacts.adapters.langgraph import (
    LangGraphContext,
    merge_context,
    merge_context_token,
)


class State(TypedDict, total=False):
    _agent_artifacts: Annotated[LangGraphContext, merge_context]
    _agent_artifacts_tx_id: Annotated[str, merge_context_token]
    input: str
    deploy_mode: str
```

## Step 2: Create storage + adapter

```python
from pathlib import Path

from agent_artifacts.adapters.langgraph import LangGraphAdapter
from agent_artifacts.storage.registry import create_backend

storage = create_backend("sqlite", db_path=Path("agent-artifacts.db"))
storage.initialize()
adapter = LangGraphAdapter(storage, trace_nodes=True, trace_graph=True)
```

## Step 3: Wrap nodes and stage memory

```python
def extract(state: State, ctx: LangGraphContext) -> dict:
    text = state.get("input", "")
    deploy_mode = "docker_compose" if "docker" in text else "manual"
    adapter.stage(
        ctx,
        key="user.preference.deploy_mode",
        value=deploy_mode,
        entry_type="preference",
        source="langgraph",
        confidence=0.9,
    )
    return {"deploy_mode": deploy_mode}

graph.add_node("extract", adapter.wrap_node(extract))
```

## Step 4: Validate + finalize transactions

```python
from agent_artifacts.memory import ValidationPipeline

def validate_tx(state: State, ctx: LangGraphContext) -> dict:
    pipeline = ValidationPipeline.default(confidence_threshold=0.85)
    record = adapter.validate(ctx, pipeline=pipeline)
    return {"validation_status": record.status}

def finalize_tx(state: State, ctx: LangGraphContext) -> dict:
    if state.get("validation_status") == "approved":
        adapter.commit(ctx)
        return {"tx_status": "committed"}
    adapter.rollback(ctx, reason="validation not approved")
    return {"tx_status": "rolled_back"}
```

## Step 5: Invoke with transaction scope

```python
result, context = adapter.invoke(
    app,
    {"input": "Deploy with docker compose."},
    actor="langgraph-demo",
    reason="user request",
)
```

Use `tx_scope="subgraph"` for subgraphs that need their own transaction. The adapter
creates a child transaction and restores the parent context after the subgraph returns.

## Before/After Snapshot

Before (vanilla LangGraph):

```python
app = graph.compile()
result = app.invoke({"input": "Deploy with docker compose."})
```

After (Agent Artifacts adapter):

```python
app = graph.compile()
result, context = adapter.invoke(
    app,
    {"input": "Deploy with docker compose."},
    actor="langgraph-demo",
    reason="user request",
)
```

## Notes

- Use `agent_artifacts.adapters.langgraph` (stable). The `agent_artifacts.experimental.adapters` path
  is deprecated and maintained only as a shim.
- The adapter injects `_agent_artifacts` and `_agent_artifacts_tx_id` into state; do not overwrite them.
