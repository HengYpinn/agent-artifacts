from __future__ import annotations

import json
import tempfile
from pathlib import Path

from agent_artifacts.skills import (
    SkillQueryConfig,
    SkillToolConfig,
    SkillToolRegistry,
    execute_tool_call,
    load_skill_file,
    to_anthropic_tools,
    to_gemini_tools,
    to_openai_tools,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    skill_path = root / "examples" / "prompt_skills" / "api-tester.md"

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "agent-artifacts.db"
        storage = SQLiteStorage(db_path)
        storage.initialize()

        artifact = load_skill_file(skill_path)
        storage.upsert_skill(artifact)

        registry = SkillToolRegistry.from_storage(
            storage,
            query=SkillQueryConfig(refs=[artifact.ref()]),
            config=SkillToolConfig(name_strategy="name_version"),
        )

        tool_defs = registry.definitions()
        print("OpenAI tools:\n", json.dumps(to_openai_tools(tool_defs), indent=2))
        print("\nAnthropic tools:\n", json.dumps(to_anthropic_tools(tool_defs), indent=2))
        print("\nGemini tools:\n", json.dumps(to_gemini_tools(tool_defs), indent=2))

        # Example tool execution (simulate the model selecting the first tool)
        tool_name = tool_defs[0]["name"]
        result = execute_tool_call(storage, tool_name, {}, registry=registry)
        print("\nTool execution result:\n", json.dumps(result.to_dict(), indent=2))


if __name__ == "__main__":
    main()
