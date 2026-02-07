from pathlib import Path

from agent_artifacts.adapters.langgraph import LangGraphAdapter
from agent_artifacts.audit import (
    DecisionTrace,
    TraceInjectionConfig,
    TraceInjectionHook,
    TraceQueryConfig,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_trace_injection_hook(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    trace = DecisionTrace.new(
        decision="execute_skill",
        skill_ref="sample@1.0.0",
        reason="run tests",
        confidence=0.8,
        result="success",
    )
    storage.record_trace(trace)

    adapter = LangGraphAdapter(storage)
    adapter.pipeline.register(
        TraceInjectionHook(
            query=TraceQueryConfig(decisions=["execute_skill"], limit=5),
            config=TraceInjectionConfig(max_tokens=120, max_entries=5),
        )
    )
    context = adapter.start_context(actor="tester", reason="prompt")

    result = adapter.prepare_prompt("Base prompt.", context)
    assert "Trace Context" in result
    assert "execute_skill" in result
