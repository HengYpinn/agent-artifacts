"""LangGraph parallel-branch demo for Agent Artifacts.

Run:
  pip install langgraph
  python examples/langgraph/parallel_demo.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, TypedDict

from agent_artifacts.adapters.langgraph import (
    LangGraphAdapter,
    LangGraphContext,
    merge_context,
    merge_context_token,
)


def _require_langgraph():
    try:
        from langgraph.graph import END, StateGraph
    except ImportError as exc:
        raise SystemExit("LangGraph is required. Install with: pip install langgraph") from exc
    return StateGraph, END


class State(TypedDict, total=False):
    _agent_artifacts: Annotated[LangGraphContext, merge_context]
    _agent_artifacts_tx_id: Annotated[str, merge_context_token]
    input: str
    color: str
    size: str
    merged: bool


def main() -> None:
    StateGraph, END = _require_langgraph()

    from agent_artifacts.storage.registry import create_backend

    db_path = Path(__file__).with_suffix(".db")
    storage = create_backend("sqlite", db_path=db_path)
    storage.initialize()

    adapter = LangGraphAdapter(storage, trace_nodes=True, trace_graph=True)

    def split(state: State, ctx: LangGraphContext) -> dict:
        return {}

    def branch_color(state: State, ctx: LangGraphContext) -> dict:
        adapter.stage(
            ctx,
            key="user.preference.color",
            value="blue",
            entry_type="preference",
            source="langgraph",
            confidence=0.9,
        )
        return {"color": "blue"}

    def branch_size(state: State, ctx: LangGraphContext) -> dict:
        adapter.stage(
            ctx,
            key="user.preference.size",
            value="medium",
            entry_type="preference",
            source="langgraph",
            confidence=0.9,
        )
        return {"size": "medium"}

    def merge(state: State, ctx: LangGraphContext) -> dict:
        adapter.commit(ctx)
        return {"merged": True}

    graph = StateGraph(State)
    graph.add_node("split", adapter.wrap_node(split))
    graph.add_node("color", adapter.wrap_node(branch_color))
    graph.add_node("size", adapter.wrap_node(branch_size))
    graph.add_node("merge", adapter.wrap_node(merge))
    graph.set_entry_point("split")
    graph.add_edge("split", "color")
    graph.add_edge("split", "size")
    graph.add_edge("color", "merge")
    graph.add_edge("size", "merge")
    graph.add_edge("merge", END)

    app = graph.compile()

    result, context = adapter.invoke(
        app,
        {"input": "parallel demo"},
        actor="langgraph-demo",
        reason="parallel branch demo",
    )

    internal_keys = {adapter.context_key, adapter.context_token_key, adapter.edge_path_key}
    output = {key: value for key, value in result.items() if key not in internal_keys}
    print("Final state:", output)

    memory = list(storage.list_memory(limit=10))
    traces = list(storage.list_traces(limit=20, tx_id=context.tx_id))

    print("Stored memory entries:", len(memory))
    print("Traces:", [trace.decision for trace in traces])


if __name__ == "__main__":
    main()
