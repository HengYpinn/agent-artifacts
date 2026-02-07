from __future__ import annotations

import sys
from pathlib import Path

from agent_artifacts.skills import SkillArtifact
from agent_artifacts.skills.runtime import SkillRunConfig, run_skill


def _workflow_skill(command: str):
    spec = {
        "kind": "Skill",
        "name": "runner",
        "version": "1.0.0",
        "type": "workflow",
        "steps": [{"run": command}],
    }
    return SkillArtifact(
        name="runner",
        version="1.0.0",
        type="workflow",
        kind="Skill",
        spec=spec,
    )


def test_run_skill_timeout_step():
    command = f"\"{sys.executable}\" -c \"import time; time.sleep(0.2)\""
    skill = _workflow_skill(command)
    cfg = SkillRunConfig(step_timeout_s=0.05)
    result = run_skill(skill, {}, False, cfg)
    assert result.run.status == "timeout"


def test_run_skill_retry_on_failure():
    command = f"\"{sys.executable}\" -c \"import sys; sys.exit(1)\""
    skill = _workflow_skill(command)
    cfg = SkillRunConfig(max_attempts=2, retry_on=["failure"], backoff_ms=[0])
    result = run_skill(skill, {}, False, cfg)
    assert result.run.status == "failure"
    assert result.attempt == 2
    assert result.max_attempts == 2
