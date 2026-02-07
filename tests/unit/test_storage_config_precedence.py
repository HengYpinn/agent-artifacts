import json
from argparse import Namespace
from pathlib import Path

from agent_artifacts.cli import build_storage
from agent_artifacts.service.app import build_storage_from_env
from agent_artifacts.storage.registry import register_backend
from agent_artifacts.storage.sqlite import SQLiteStorage
from ..fixtures.storage import DummyBackend


def test_cli_storage_precedence_db(tmp_path, monkeypatch):
    config_path = tmp_path / "agent-artifacts.yaml"
    config_path.write_text(
        json.dumps(
            {"storage": {"backend": "sqlite", "db": str(tmp_path / "config.db")}}
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENT_ARTIFACTS_CONFIG", str(config_path))
    monkeypatch.setenv("AGENT_ARTIFACTS_DB", str(tmp_path / "env.db"))

    args = Namespace(backend=None, backend_config=None, db=str(tmp_path / "cli.db"))
    storage = build_storage(args)

    assert isinstance(storage, SQLiteStorage)
    assert storage.db_path == Path(args.db).expanduser()


def test_service_storage_precedence_env_overrides_config(tmp_path, monkeypatch):
    register_backend("dummy", lambda **config: DummyBackend(**config), overwrite=True)

    config_path = tmp_path / "agent-artifacts.yaml"
    config_path.write_text(
        json.dumps(
            {"storage": {"backend": "dummy", "db": str(tmp_path / "config.db")}}
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENT_ARTIFACTS_CONFIG", str(config_path))
    monkeypatch.setenv("AGENT_ARTIFACTS_BACKEND", "sqlite")
    monkeypatch.setenv("AGENT_ARTIFACTS_DB", str(tmp_path / "env.db"))

    storage = build_storage_from_env()

    assert isinstance(storage, SQLiteStorage)
    assert storage.db_path == Path(tmp_path / "env.db")
