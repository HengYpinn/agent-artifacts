import importlib
import json
from pathlib import Path


def test_memory_type_registry_loads_config(tmp_path, monkeypatch):
    config_path = tmp_path / "agent-artifacts.yaml"
    config_path.write_text(
        json.dumps(
            {
                "memory_types": {
                    "mode": "warn",
                    "types": ["semantic", "preference"],
                    "custom_prefixes": ["org."],
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENT_ARTIFACTS_CONFIG", str(config_path))
    monkeypatch.delenv("AGENT_ARTIFACTS_MEMORY_TYPE_MODE", raising=False)

    types_module = importlib.import_module("agent_artifacts.memory.types")
    importlib.reload(types_module)

    registry = types_module.get_memory_type_registry()
    assert registry.mode == "warn"
    assert registry.is_allowed("semantic")
    assert registry.is_allowed("org.custom")
    assert not registry.is_allowed("unknown")
