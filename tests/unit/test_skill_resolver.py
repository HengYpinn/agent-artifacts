from agent_artifacts.skills import SkillArtifact, SkillResolutionConfig, resolve_skills


def _workflow_skill():
    spec = {
        "kind": "Skill",
        "name": "deploy",
        "version": "1.0.0",
        "type": "workflow",
        "description": "Deploy service.",
        "tags": ["stable"],
        "steps": [{"run": "echo hello"}],
    }
    return SkillArtifact(
        name="deploy",
        version="1.0.0",
        type="workflow",
        kind="Skill",
        spec=spec,
    )


def test_skill_resolver_ref_only():
    skill = _workflow_skill()
    config = SkillResolutionConfig(mode="ref", format="bullets")
    section = resolve_skills([skill], config)
    assert "deploy@1.0.0" in section
    assert "Deploy service" not in section


def test_skill_resolver_summary_default():
    skill = _workflow_skill()
    config = SkillResolutionConfig()
    section = resolve_skills([skill], config)
    assert "deploy@1.0.0" in section
    assert "Deploy service" in section


def test_skill_resolver_full_json_contains_steps():
    skill = _workflow_skill()
    config = SkillResolutionConfig(mode="full", format="json")
    section = resolve_skills([skill], config)
    assert "\"steps\"" in section
    assert "\"run\"" in section


def test_skill_resolver_summary_with_io_and_steps():
    skill = _workflow_skill()
    skill.spec["inputs"] = {"repo_path": "string", "retries": "integer"}
    skill.spec["outputs"] = {"status": "string"}
    config = SkillResolutionConfig(
        include_inputs=True,
        include_outputs=True,
        include_steps=True,
    )
    section = resolve_skills([skill], config)
    assert "inputs" in section
    assert "outputs" in section
    assert "steps" in section


def test_skill_resolver_summary_schema_mode():
    skill = _workflow_skill()
    skill.spec["inputs"] = {"repo_path": "string", "retries": "integer"}
    config = SkillResolutionConfig(
        include_inputs=True,
        io_schema_mode="schema",
        format="json",
    )
    section = resolve_skills([skill], config)
    assert "inputs_schema" in section
    assert "properties" in section


def test_skill_resolver_adaptive_falls_back_to_ref():
    skill = _workflow_skill()
    skill.spec["content"] = "x" * 5000
    config = SkillResolutionConfig(
        mode="adaptive",
        max_tokens=10,
        format="bullets",
        adaptive_order=["full", "summary", "ref"],
    )
    section = resolve_skills([skill], config)
    assert "deploy@1.0.0" in section
    assert "\"spec\"" not in section
