from pathlib import Path

from agent_artifacts.adapters.langgraph import LangGraphAdapter
from agent_artifacts.skills import (
    SkillArtifact,
    SkillInjectionConfig,
    SkillInjectionHook,
    SkillQueryConfig,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_skill_injection_by_ref(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.0.0",
        "type": "workflow",
        "description": "Deploy service.",
        "tags": ["stable"],
        "steps": [{"run": "echo hello"}],
    }
    storage.upsert_skill(
        SkillArtifact(
            name="sample",
            version="1.0.0",
            type="workflow",
            kind="Skill",
            spec=spec,
        )
    )

    adapter = LangGraphAdapter(storage)
    adapter.pipeline.register(
        SkillInjectionHook(
            query=SkillQueryConfig(refs=["sample@1.0.0"]),
            config=SkillInjectionConfig(max_tokens=120, max_entries=5),
        )
    )
    context = adapter.start_context(actor="tester", reason="prompt")

    result = adapter.prepare_prompt("Base prompt.", context)
    assert "Skill Context" in result
    assert "sample@1.0.0" in result


def test_skill_injection_by_tag(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    stable_spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.0.0",
        "type": "workflow",
        "tags": ["stable"],
        "steps": [{"run": "echo stable"}],
    }
    beta_spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.1.0",
        "type": "workflow",
        "tags": ["beta"],
        "steps": [{"run": "echo beta"}],
    }
    storage.upsert_skill(
        SkillArtifact(
            name="sample",
            version="1.0.0",
            type="workflow",
            kind="Skill",
            spec=stable_spec,
        )
    )
    storage.upsert_skill(
        SkillArtifact(
            name="sample",
            version="1.1.0",
            type="workflow",
            kind="Skill",
            spec=beta_spec,
        )
    )

    adapter = LangGraphAdapter(storage)
    adapter.pipeline.register(
        SkillInjectionHook(
            query=SkillQueryConfig(tags=["stable"], limit=5),
            config=SkillInjectionConfig(max_tokens=120, max_entries=5),
        )
    )
    context = adapter.start_context(actor="tester", reason="prompt")

    result = adapter.prepare_prompt("Base prompt.", context)
    assert "sample@1.0.0" in result
    assert "sample@1.1.0" not in result
