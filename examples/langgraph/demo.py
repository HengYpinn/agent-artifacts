"""LangGraph end-to-end demo for Agent Artifacts.

Run:
  pip install langgraph
  python examples/langgraph/demo.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Dict, TypedDict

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
    deploy_mode: str
    validation_status: str
    tx_status: str
    skill_output: str


def main() -> None:
    StateGraph, END = _require_langgraph()

    from agent_artifacts.memory import (
        MemoryEntry,
        MemoryInjectionConfig,
        MemoryInjectionHook,
        MemoryQueryConfig,
        ValidationPipeline,
    )
    from agent_artifacts.skills import load_skill_spec, render_template
    from agent_artifacts.storage.registry import create_backend

    db_path = Path(__file__).with_suffix(".db")
    storage = create_backend("sqlite", db_path=db_path)
    storage.initialize()

    skill_spec: Dict[str, Any] = {
        "kind": "Skill",
        "name": "confirm_deploy",
        "version": "1.0.0",
        "type": "prompt",
        "content": "Confirm deploy mode: {{ deploy_mode }}",
    }
    artifact = load_skill_spec(skill_spec)
    storage.upsert_skill(artifact)

    adapter = LangGraphAdapter(
        storage,
        trace_nodes=True,
        trace_graph=True,
        memory_injection=MemoryInjectionHook(
            query=MemoryQueryConfig(keys=["user.preference.deploy_mode"], limit=10),
            config=MemoryInjectionConfig(max_tokens=120, max_entries=3),
        ),
    )

    def extract_preferences(state: State, ctx: LangGraphContext) -> Dict[str, Any]:
        text = state.get("input", "")
        deploy_mode = "docker_compose" if "docker" in text else "unknown"
        entry = adapter.stage(
            ctx,
            key="user.preference.deploy_mode",
            value=deploy_mode,
            entry_type="preference",
            source="langgraph",
            confidence=0.9,
        )
        adapter.trace(
            ctx,
            decision="stage_memory",
            skill_ref=None,
            reason="Parsed deploy preference from user input.",
            confidence=0.8,
            result="staged",
            metadata={"key": entry.key, "value": deploy_mode},
        )
        return {"deploy_mode": deploy_mode}

    def validate_tx(state: State, ctx: LangGraphContext) -> Dict[str, Any]:
        pipeline = ValidationPipeline.default(confidence_threshold=0.8)
        record = adapter.validate(ctx, pipeline=pipeline)
        adapter.trace(
            ctx,
            decision="validate_transaction",
            skill_ref=None,
            reason="Apply default validation pipeline.",
            confidence=record.confidence,
            result=record.status,
        )
        return {"validation_status": record.status}

    def commit_tx(state: State, ctx: LangGraphContext) -> Dict[str, Any]:
        if state.get("validation_status") == "approved":
            adapter.commit(ctx)
            status = "committed"
        else:
            adapter.rollback(ctx, reason="validation not approved")
            status = "rolled_back"
        adapter.trace(
            ctx,
            decision="finalize_transaction",
            skill_ref=None,
            reason="Finalize staged memory updates.",
            confidence=0.9,
            result=status,
        )
        return {"tx_status": status}

    def execute_skill(state: State, ctx: LangGraphContext) -> Dict[str, Any]:
        skill = storage.get_skill(artifact.name, artifact.version)
        base_prompt = render_template(
            skill.spec.get("content", ""),
            {"deploy_mode": state["deploy_mode"]},
        )
        rendered = adapter.prepare_prompt(base_prompt, ctx)
        adapter.trace(
            ctx,
            decision="execute_skill",
            skill_ref=skill.ref(),
            reason="Provide a confirmation prompt for deployment.",
            confidence=0.9,
            result="success",
            metadata={"rendered": rendered},
        )
        return {"skill_output": rendered}

    graph = StateGraph(State)
    graph.add_node("extract", adapter.wrap_node(extract_preferences))
    graph.add_node("validate", adapter.wrap_node(validate_tx))
    graph.add_node("commit", adapter.wrap_node(commit_tx))
    graph.add_node("execute", adapter.wrap_node(execute_skill))
    graph.set_entry_point("extract")
    graph.add_edge("extract", "validate")
    graph.add_edge("validate", "commit")
    graph.add_edge("commit", "execute")
    graph.add_edge("execute", END)

    app = graph.compile()

    initial_state: State = {
        "input": "Please deploy using docker compose.",
    }
    result, context = adapter.invoke(
        app,
        initial_state,
        actor="langgraph-demo",
        reason="demo run",
    )

    internal_keys = {adapter.context_key, adapter.context_token_key, adapter.edge_path_key}
    output = {k: v for k, v in result.items() if k not in internal_keys}
    print("Final state:", output)

    memory = list(storage.list_memory(key="user.preference.deploy_mode", limit=10))
    traces = list(storage.list_traces(limit=20, tx_id=context.tx_id))
    journal = list(storage.list_journal(limit=20, tx_id=context.tx_id))

    print("Stored memory entries:", len(memory))
    print("Traces:", [trace.decision for trace in traces])
    print("Journal events:", [event.event_type for event in journal])


if __name__ == "__main__":
    main()
