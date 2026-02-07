from pathlib import Path

from agent_artifacts.skills import (
    SkillArtifact,
    SkillQueryConfig,
    SkillRunConfig,
    SkillToolConfig,
    SkillToolRegistry,
    execute_tool_call,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_skill_tool_execute_prompt(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    spec = {
        "kind": "Skill",
        "name": "summarize",
        "version": "1.0.0",
        "type": "prompt",
        "description": "Summarize text.",
        "inputs": {"text": "string"},
        "content": "Summarize: {{ text }}",
    }
    storage.upsert_skill(
        SkillArtifact(
            name="summarize",
            version="1.0.0",
            type="prompt",
            kind="Skill",
            spec=spec,
        )
    )

    registry = SkillToolRegistry.from_storage(
        storage,
        query=SkillQueryConfig(refs=["summarize@1.0.0"]),
        config=SkillToolConfig(name_strategy="name_version"),
    )
    tool_name = next(iter(registry.definitions()))["name"]

    result = execute_tool_call(
        storage,
        tool_name,
        {"text": "hello"},
        registry=registry,
    )

    assert result.status == "success"
    assert result.output and "Summarize: hello" in result.output
    assert "inputs_hash" in result.metadata
    assert "duration_ms" in result.metadata

    result_with_id = execute_tool_call(
        storage,
        tool_name,
        {"text": "hello"},
        registry=registry,
        run_config=SkillRunConfig(idempotency_key="trace-123"),
    )
    assert result_with_id.metadata.get("idempotency_key") == "trace-123"
