from __future__ import annotations

import sys
from pathlib import Path

from agent_artifacts.cli.commands.run import handle_run
from agent_artifacts.storage.sqlite import SQLiteStorage
from agent_artifacts.skills import SkillArtifact


class Args:
    skill_ref = "runner@1.0.0"
    inputs = "{}"
    reason = ""
    confidence = 0.8
    dry_run = True
    max_attempts = 2
    retry_on = "timeout,failure"
    backoff_ms = "0,0"
    total_timeout_s = None
    step_timeout_s = None
    idempotency_key = "trace-123"
    trace_inputs_preview = True
    trace_output_preview = True
    trace_preview_max_chars = 50


def test_run_cli_parses_retry_flags(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    command = f"\"{sys.executable}\" -c \"print('ok')\""
    spec = {
        "kind": "Skill",
        "name": "runner",
        "version": "1.0.0",
        "type": "workflow",
        "steps": [{"run": command}],
    }
    storage.upsert_skill(
        SkillArtifact(
            name="runner",
            version="1.0.0",
            type="workflow",
            kind="Skill",
            spec=spec,
        )
    )

    args = Args()
    assert handle_run(storage, args) == 0
