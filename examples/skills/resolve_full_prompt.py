from __future__ import annotations

from pathlib import Path

from agent_artifacts.skills import SkillResolutionConfig, load_skill_file, resolve_skills


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    skill_path = root / "examples" / "skills" / "deploy_fastapi_service.yaml"
    skill = load_skill_file(skill_path)

    full_section = resolve_skills(
        [skill],
        SkillResolutionConfig(
            mode="full",
            format="json",
            section_title="Skill Context",
        ),
    )

    base_prompt = "You are a deployment assistant. Follow the provided skill spec."
    prompt = f"{base_prompt}\n\n{full_section}"
    print(prompt)
    print("\n---\n")

    summary_section = resolve_skills(
        [skill],
        SkillResolutionConfig(
            mode="summary",
            format="json",
            include_inputs=True,
            include_outputs=True,
            include_steps=True,
            io_schema_mode="schema",
        ),
    )
    summary_prompt = f"{base_prompt}\n\n{summary_section}"
    print(summary_prompt)


if __name__ == "__main__":
    main()
