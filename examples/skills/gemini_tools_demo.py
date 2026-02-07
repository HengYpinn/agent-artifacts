from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from google import genai
from google.genai import types

from agent_artifacts.skills import (
    SkillQueryConfig,
    SkillToolConfig,
    SkillToolRegistry,
    execute_tool_calls,
    extract_gemini_tool_calls,
    load_skill_file,
    to_gemini_tools,
)
from agent_artifacts.storage.sqlite import SQLiteStorage

RUN_LLM = os.getenv("AGENT_ARTIFACTS_RUN_LLM") == "1"
MODEL = os.getenv("GEMINI_MODEL", "YOUR_MODEL")


def _to_dict(obj):
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    return json.loads(obj.json()) if hasattr(obj, "json") else {}


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    skill_path = root / "examples" / "prompt_skills" / "api-tester.md"

    with tempfile.TemporaryDirectory() as tmpdir:
        storage = SQLiteStorage(Path(tmpdir) / "agent-artifacts.db")
        storage.initialize()
        artifact = load_skill_file(skill_path)
        storage.upsert_skill(artifact)

        registry = SkillToolRegistry.from_storage(
            storage,
            query=SkillQueryConfig(refs=[artifact.ref()]),
            config=SkillToolConfig(name_strategy="name_version"),
        )

        tool_defs = registry.definitions()
        tools = to_gemini_tools(tool_defs)
        print("Gemini tools:\n", json.dumps(tools, indent=2))

        if not RUN_LLM:
            print("\nSet AGENT_ARTIFACTS_RUN_LLM=1 to execute a live call.")
            return

        client = genai.Client()
        response = client.models.generate_content(
            model=MODEL,
            contents="Use the api_tester skill.",
            config=types.GenerateContentConfig(tools=tools),
        )
        response_dict = _to_dict(response)
        calls = extract_gemini_tool_calls(response_dict)
        if not calls:
            print("No tool calls in response.")
            return

        results = execute_tool_calls(registry, storage, calls)
        print("\nTool execution results:\n", json.dumps([r.to_dict() for r in results], indent=2))


if __name__ == "__main__":
    main()
