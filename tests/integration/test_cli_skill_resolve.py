from __future__ import annotations

import json
import subprocess
import sys
import os
from pathlib import Path


def _run(cmd: list[str], *, cwd: Path) -> str:
    env = os.environ.copy()
    pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(cwd) if not pythonpath else f"{cwd}{os.pathsep}{pythonpath}"
    result = subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=cwd, env=env)
    return result.stdout


def test_cli_artifact_resolve_path(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    skill_path = root / "examples" / "skills" / "deploy_fastapi_service.yaml"

    command = (
        "from agent_artifacts.cli import main; "
        "raise SystemExit(main(['artifact','resolve','--path',r'"
        + str(skill_path)
        + "','--mode','summary','--format','json','--include-inputs','--io-schema-mode','schema']))"
    )
    cmd = [
        sys.executable,
        "-c",
        command,
    ]
    stdout = _run(cmd, cwd=root)
    assert "Skill Context" in stdout
    assert "inputs_schema" in stdout
    payload = stdout.splitlines()[-1]
    assert json.loads(payload)
