"""Starter LangGraph graph wired to Agent Artifacts transactional memory."""

from __future__ import annotations

from typing import Annotated, TypedDict

from agent_artifacts.adapters.langgraph import (
    LangGraphAdapter,
    LangGraphContext,
    merge_context,
    merge_context_token,
)
from agent_artifacts.memory import ValidationPipeline
from agent_artifacts.skills import render_template
from agent_artifacts.storage.base import StorageBackend


def _require_langgraph():
    try:
        from langgraph.graph import END, StateGraph
    except ImportError as exc:
        raise SystemExit(
            "LangGraph is required. Install with: pip install \"agent-artifacts[langgraph]\""
        ) from exc
    return StateGraph, END


def _parse_skill_ref(ref: str) -> tuple[str, str]:
    if "@" in ref:
        return ref.split("@", 1)
    return ref, "latest"


class State(TypedDict, total=False):
    _agent_artifacts: Annotated[LangGraphContext, merge_context]
    _agent_artifacts_tx_id: Annotated[str, merge_context_token]
    input: str
    deploy_mode: str
    validation_status: str
    tx_status: str
    output: str


def build_graph(
    adapter: LangGraphAdapter,
    storage: StorageBackend,
    skill_ref: str,
):
    StateGraph, END = _require_langgraph()
    skill_name, skill_version = _parse_skill_ref(skill_ref)

    def extract_preferences(state: State, ctx: LangGraphContext) -> dict:
        text = state.get("input", "")
        deploy_mode = "docker_compose" if "docker" in text else "manual"
        entry = adapter.stage(
            ctx,
            key="user.preference.deploy_mode",
            value=deploy_mode,
            entry_type="preference",
            source="starter-app",
            confidence=0.9,
        )
        adapter.trace(
            ctx,
            decision="stage_memory",
            skill_ref=None,
            reason="Parsed deploy mode from user input.",
            confidence=0.8,
            result="staged",
            metadata={"key": entry.key, "value": deploy_mode},
        )
        return {"deploy_mode": deploy_mode}

    def validate_tx(state: State, ctx: LangGraphContext) -> dict:
        pipeline = ValidationPipeline.default(confidence_threshold=0.85)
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

    def finalize_tx(state: State, ctx: LangGraphContext) -> dict:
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

    def execute_skill(state: State, ctx: LangGraphContext) -> dict:
        skill = storage.get_skill(skill_name, skill_version)
        deploy_mode = state.get("deploy_mode", "unknown")
        base_prompt = render_template(
            skill.spec.get("content", ""),
            {"deploy_mode": deploy_mode},
        )
        rendered = adapter.prepare_prompt(base_prompt, ctx)
        adapter.trace(
            ctx,
            decision="execute_skill",
            skill_ref=skill.ref(),
            reason="Render confirmation prompt.",
            confidence=0.9,
            result="success",
            metadata={"rendered": rendered},
        )
        return {"output": rendered}

    graph = StateGraph(State)
    graph.add_node("extract", adapter.wrap_node(extract_preferences))
    graph.add_node("validate", adapter.wrap_node(validate_tx))
    graph.add_node("finalize", adapter.wrap_node(finalize_tx))
    graph.add_node("execute", adapter.wrap_node(execute_skill))
    graph.set_entry_point("extract")
    graph.add_edge("extract", "validate")
    graph.add_edge("validate", "finalize")
    graph.add_edge("finalize", "execute")
    graph.add_edge("execute", END)
    return graph.compile()
