"""Starter app for LangGraph + Agent Artifacts integration."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from agent_artifacts.adapters.langgraph import LangGraphAdapter
from agent_artifacts.memory import MemoryInjectionConfig, MemoryInjectionHook, MemoryQueryConfig
from agent_artifacts.skills import load_skill_file
from agent_artifacts.storage.registry import create_backend

from graph import build_graph


def _resolve_db_path(db_arg: str | None) -> Path:
    if db_arg:
        return Path(db_arg)
    env_value = os.getenv("AGENT_ARTIFACTS_DB")
    if env_value:
        return Path(env_value)
    return Path(__file__).with_name("starter_app.db")


def run(input_text: str, db_path: Path | None = None) -> dict:
    resolved_db = db_path or _resolve_db_path(None)
    storage = create_backend("sqlite", db_path=resolved_db)
    storage.initialize()

    skill_path = Path(__file__).parent / "skills" / "confirm_deploy.yaml"
    artifact = load_skill_file(skill_path)
    storage.upsert_skill(artifact)

    adapter = LangGraphAdapter(
        storage,
        trace_nodes=True,
        trace_graph=True,
        memory_injection=MemoryInjectionHook(
            query=MemoryQueryConfig(keys=["user.preference.deploy_mode"], limit=10),
            config=MemoryInjectionConfig(max_tokens=120, max_entries=3),
        ),
    )
    app = build_graph(adapter, storage, artifact.ref())

    result, context = adapter.invoke(
        app,
        {"input": input_text},
        actor="starter-app",
        reason="starter run",
    )

    internal_keys = {adapter.context_key, adapter.context_token_key, adapter.edge_path_key}
    output = {key: value for key, value in result.items() if key not in internal_keys}

    traces = list(storage.list_traces(limit=20, tx_id=context.tx_id))
    memory = list(storage.list_memory(key="user.preference.deploy_mode", limit=10))

    return {
        "output": output,
        "tx_id": context.tx_id,
        "memory_entries": len(memory),
        "trace_decisions": [trace.decision for trace in traces],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LangGraph + Agent Artifacts starter app")
    parser.add_argument(
        "--input",
        default="Deploy with docker compose.",
        help="User input to feed the graph",
    )
    parser.add_argument("--db", help="Path to SQLite DB (overrides AGENT_ARTIFACTS_DB)")
    args = parser.parse_args(argv)

    summary = run(args.input, db_path=_resolve_db_path(args.db))
    print("Final state:", summary["output"])
    print("Stored memory entries:", summary["memory_entries"])
    print("Traces:", summary["trace_decisions"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
