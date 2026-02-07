from agent_artifacts.skills.runtime import RunResult
from agent_artifacts.skills.trace import SkillTraceConfig, build_skill_trace_metadata


def test_build_skill_trace_metadata_hash_and_preview():
    run_result = RunResult(status="success", metadata={}, output="ok")
    config = SkillTraceConfig(include_inputs_preview=True, include_output_preview=True, preview_max_chars=10)
    metadata = build_skill_trace_metadata(
        tool_name="skill_echo",
        skill_ref="echo@1.0.0",
        inputs={"text": "hello"},
        run_result=run_result,
        duration_ms=12,
        idempotency_key="key-123",
        config=config,
    )
    assert metadata["tool_name"] == "skill_echo"
    assert metadata["skill_ref"] == "echo@1.0.0"
    assert "inputs_hash" in metadata
    assert metadata["duration_ms"] == 12
    assert "inputs_preview" in metadata
    assert "output_preview" in metadata
    assert metadata["idempotency_key"] == "key-123"
