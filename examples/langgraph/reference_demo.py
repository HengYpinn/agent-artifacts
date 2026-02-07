"""LangGraph reference demo for Agent Artifacts.

Run:
  pip install langgraph
  python examples/langgraph/reference_demo.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, TypedDict

from agent_artifacts.adapters.langgraph import (
    LangGraphAdapter,
    LangGraphContext,
    LANGGRAPH_EDGE_PATH_KEY,
    merge_context,
    merge_context_token,
)


def _require_langgraph():
    try:
        from langgraph.graph import END, StateGraph
    except ImportError as exc:
        raise SystemExit("LangGraph is required. Install with: pip install langgraph") from exc
    return StateGraph, END


class Metrics:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int, dict]] = []

    def increment(self, name: str, value: int = 1, *, tags: dict | None = None) -> None:
        self.calls.append((name, value, tags or {}))

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for name, value, _tags in self.calls:
            counts[name] = counts.get(name, 0) + value
        return counts


class State(TypedDict, total=False):
    _agent_artifacts: Annotated[LangGraphContext, merge_context]
    _agent_artifacts_tx_id: Annotated[str, merge_context_token]
    _agent_artifacts_edge_path: list[str]
    input: str
    intent: str
    review_status: str
    review_tx_id: str
    audit_status: str
    audit_tx_id: str
    parent_status: str


def main() -> None:
    StateGraph, END = _require_langgraph()

    from agent_artifacts.storage.registry import create_backend

    db_path = Path(__file__).with_suffix(".db")
    storage = create_backend("sqlite", db_path=db_path)
    storage.initialize()

    metrics = Metrics()
    adapter = LangGraphAdapter(
        storage,
        trace_nodes=True,
        trace_graph=True,
        metrics_hook=metrics,
    )

    def ingest(state: State, ctx: LangGraphContext) -> dict:
        text = state.get("input", "")
        intent = "deploy" if "deploy" in text else "unknown"
        adapter.stage(
            ctx,
            key="user.intent",
            value=intent,
            entry_type="intent",
            source="reference-demo",
            confidence=0.9,
        )
        return {"intent": intent}

    def review_stage(state: State, ctx: LangGraphContext) -> dict:
        adapter.stage(
            ctx,
            key="review.note",
            value="approved",
            entry_type="review",
            source="reference-demo",
            confidence=0.95,
        )
        return {"review_status": "staged", "review_tx_id": ctx.tx_id}

    def review_commit(state: State, ctx: LangGraphContext) -> dict:
        adapter.commit(ctx)
        return {"review_status": "committed"}

    def audit_stage(state: State, ctx: LangGraphContext) -> dict:
        adapter.stage(
            ctx,
            key="audit.note",
            value="insufficient data",
            entry_type="audit",
            source="reference-demo",
            confidence=0.4,
        )
        return {"audit_status": "staged", "audit_tx_id": ctx.tx_id}

    def audit_rollback(state: State, ctx: LangGraphContext) -> dict:
        adapter.rollback(ctx, reason="audit rejected")
        return {"audit_status": "rolled_back"}

    def run_review_subgraph(state: State, ctx: LangGraphContext) -> dict:
        review_graph = StateGraph(State)
        review_graph.add_node("review_stage", adapter.wrap_node(review_stage))
        review_graph.add_node("review_commit", adapter.wrap_node(review_commit))
        review_graph.set_entry_point("review_stage")
        review_graph.add_edge("review_stage", "review_commit")
        review_graph.add_edge("review_commit", END)
        review_app = review_graph.compile()

        result, _ = adapter.invoke(
            review_app,
            state,
            tx_scope="subgraph",
        )
        return {
            "review_status": result.get("review_status", "unknown"),
            "review_tx_id": result.get("review_tx_id", ""),
        }

    def run_audit_subgraph(state: State, ctx: LangGraphContext) -> dict:
        audit_graph = StateGraph(State)
        audit_graph.add_node("audit_stage", adapter.wrap_node(audit_stage))
        audit_graph.add_node("audit_rollback", adapter.wrap_node(audit_rollback))
        audit_graph.set_entry_point("audit_stage")
        audit_graph.add_edge("audit_stage", "audit_rollback")
        audit_graph.add_edge("audit_rollback", END)
        audit_app = audit_graph.compile()

        result, _ = adapter.invoke(
            audit_app,
            state,
            tx_scope="subgraph",
        )
        return {
            "audit_status": result.get("audit_status", "unknown"),
            "audit_tx_id": result.get("audit_tx_id", ""),
        }

    def finalize_parent(state: State, ctx: LangGraphContext) -> dict:
        adapter.commit(ctx)
        return {"parent_status": "committed"}

    graph = StateGraph(State)
    graph.add_node("ingest", adapter.wrap_node(ingest))
    graph.add_node("review", adapter.wrap_node(run_review_subgraph))
    graph.add_node("audit", adapter.wrap_node(run_audit_subgraph))
    graph.add_node("finalize", adapter.wrap_node(finalize_parent))
    graph.set_entry_point("ingest")
    graph.add_edge("ingest", "review")
    graph.add_edge("review", "audit")
    graph.add_edge("audit", "finalize")
    graph.add_edge("finalize", END)

    app = graph.compile()

    initial_state: State = {"input": "Deploy the service when ready."}
    result, context = adapter.invoke(
        app,
        initial_state,
        actor="reference-demo",
        reason="reference run",
        correlation_id="ref-corr-001",
    )

    internal_keys = {adapter.context_key, adapter.context_token_key, adapter.edge_path_key}
    output = {key: value for key, value in result.items() if key not in internal_keys}
    print("Final state:", output)

    parent_traces = list(storage.list_traces(limit=20, tx_id=context.tx_id))
    parent_node = next(
        (trace for trace in parent_traces if trace.decision == adapter.node_trace_decision),
        None,
    )
    if parent_node:
        print("Parent edge path:", parent_node.metadata.get("edge_path"))

    for label, tx_id in (("review", output.get("review_tx_id")), ("audit", output.get("audit_tx_id"))):
        if not tx_id:
            continue
        child_traces = list(storage.list_traces(limit=20, tx_id=tx_id))
        child_node = next(
            (trace for trace in child_traces if trace.decision == adapter.node_trace_decision),
            None,
        )
        if child_node:
            print(f"{label} edge path:", child_node.metadata.get("edge_path"))
            print(f"{label} correlation:", child_node.metadata.get("correlation_id"))

    print("Metrics summary:", metrics.summary())

    memory = list(storage.list_memory(limit=20))
    print("Committed memory entries:", len(memory))
    print("Internal edge path key:", LANGGRAPH_EDGE_PATH_KEY)


if __name__ == "__main__":
    main()
