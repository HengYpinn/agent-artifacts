import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("langgraph")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module spec from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_starter_app_smoke(tmp_path):
    app_path = (
        Path(__file__).resolve().parents[2]
        / "examples"
        / "langgraph"
        / "starter_app"
        / "app.py"
    )
    module_dir = app_path.parent
    sys.path.insert(0, str(module_dir))
    try:
        module = _load_module("starter_app", app_path)
        summary = module.run(
            "Deploy with docker compose.",
            db_path=tmp_path / "starter.db",
        )
    finally:
        sys.path.pop(0)
        sys.modules.pop("starter_app", None)

    assert summary["output"]["deploy_mode"] == "docker_compose"
    assert summary["output"]["tx_status"] == "committed"
    assert summary["memory_entries"] == 1
    assert "execute_skill" in summary["trace_decisions"]
