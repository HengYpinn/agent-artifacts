"""LangGraph streaming demo for Agent Artifacts.

Run:
  pip install langgraph
  python examples/langgraph/stream_demo.py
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
    status: str
    reply: str


def main() -> None:
    StateGraph, END = _require_langgraph()

    from agent_artifacts.memory import ValidationPipeline
    from agent_artifacts.storage.registry import create_backend

    db_path = Path(__file__).with_suffix(".db")
    storage = create_backend("sqlite", db_path=db_path)
    storage.initialize()

    adapter = LangGraphAdapter(
        storage,
        trace_nodes=True,
        trace_graph=True,
        default_validation=ValidationPipeline.default(
            confidence_threshold=0.8,
            enable_contradiction_check=False,
            enable_staged_conflict_check=False,
        ),
    )

    def stage_memory(state: State, ctx: LangGraphContext) -> dict:
        adapter.stage(
            ctx,
            key="user.preference.stream_mode",
            value="enabled",
            entry_type="preference",
            source="langgraph",
            confidence=0.9,
        )
        return {"status": "staged"}

    def respond(state: State, ctx: LangGraphContext) -> dict:
        return {"reply": f"streamed: {state.get('input', '')}".strip()}

    graph = StateGraph(State)
    graph.add_node("stage", adapter.wrap_node(stage_memory))
    graph.add_node("respond", adapter.wrap_node(respond))
    graph.set_entry_point("stage")
    graph.add_edge("stage", "respond")
    graph.add_edge("respond", END)

    app = graph.compile()

    updates = list(
        adapter.stream(
            app,
            {"input": "hello stream"},
            actor="langgraph-stream-demo",
            reason="stream demo",
            finalize=True,
        )
    )

    internal_keys = {adapter.context_key, adapter.context_token_key, adapter.edge_path_key}
    for update in updates:
        output = {k: v for k, v in update.items() if k not in internal_keys}
        print("Update:", output)

    if updates:
        context = updates[-1][adapter.context_key]
        tx = storage.get_transaction(context.tx_id)
        memory = list(storage.list_memory(key="user.preference.stream_mode", limit=10))
        print("Transaction status:", tx.status)
        print("Stored memory entries:", len(memory))


if __name__ == "__main__":
    main()
