from __future__ import annotations

import os

from agent_artifacts.skills.trace import load_skill_trace_config


def test_load_skill_trace_config_from_env(monkeypatch):
    monkeypatch.setenv("AGENT_ARTIFACTS_TOOLS_TRACE_INPUTS_PREVIEW", "1")
    monkeypatch.setenv("AGENT_ARTIFACTS_TOOLS_TRACE_OUTPUT_PREVIEW", "true")
    monkeypatch.setenv("AGENT_ARTIFACTS_TOOLS_TRACE_PREVIEW_MAX_CHARS", "42")

    config = load_skill_trace_config()
    assert config.include_inputs_preview is True
    assert config.include_output_preview is True
    assert config.preview_max_chars == 42
