import json

import pytest

from agent_artifacts.skills import (
    SkillValidationError,
    load_skill_file,
    load_skill_spec,
    validate_skill_inputs,
)


def _write_skill(tmp_path, spec):
    path = tmp_path / "skill.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def test_invalid_semver_is_rejected(tmp_path):
    spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.0",
        "type": "workflow",
        "steps": [{"run": "echo hi"}],
    }
    path = _write_skill(tmp_path, spec)
    with pytest.raises(SkillValidationError):
        load_skill_file(path)


def test_prompt_requires_content(tmp_path):
    spec = {
        "kind": "Skill",
        "name": "prompty",
        "version": "1.0.0",
        "type": "prompt",
    }
    path = _write_skill(tmp_path, spec)
    with pytest.raises(SkillValidationError):
        load_skill_file(path)


def test_valid_workflow_passes(tmp_path):
    spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.2.3",
        "type": "workflow",
        "steps": [{"run": "echo hi"}],
    }
    path = _write_skill(tmp_path, spec)
    skill = load_skill_file(path)
    assert skill.name == "sample"


def test_inline_skill_spec_sets_source():
    spec = {
        "kind": "Skill",
        "name": "inline",
        "version": "0.1.0",
        "type": "workflow",
        "steps": [{"run": "echo hi"}],
    }
    skill = load_skill_spec(spec)
    assert skill.spec["source"]["path"] == "<inline>"
    assert skill.spec["source"]["checksum"]


def test_prompt_frontmatter_parses_metadata(tmp_path):
    path = tmp_path / "skill.md"
    path.write_text(
        "\n".join(
            [
                "---",
                "name: api_tester",
                "version: 1.2.3",
                "description: Test APIs",
                "tags:",
                "  - stable",
                "inputs:",
                "  base_url: string",
                "---",
                "Hello {{ base_url }}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    skill = load_skill_file(path)
    assert skill.name == "api_tester"
    assert skill.version == "1.2.3"
    assert skill.spec["description"] == "Test APIs"
    assert skill.spec["tags"] == ["stable"]
    assert "Hello" in skill.spec["content"]


def test_inputs_schema_validation_requires_keys():
    spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.0.0",
        "type": "workflow",
        "inputs": {"repo_path": "string", "count": "integer"},
        "steps": [{"run": "echo hi"}],
    }
    skill = load_skill_spec(spec)
    validate_skill_inputs(skill.spec, {"repo_path": "ok", "count": 1})
    with pytest.raises(ValueError):
        validate_skill_inputs(skill.spec, {"repo_path": "ok"})
