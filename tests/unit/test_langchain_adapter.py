import uuid

import pytest

from agent_artifacts.adapters.langchain import (
    LangChainAdapter,
    LANGCHAIN_CONTEXT_KEY,
    LANGCHAIN_CONTEXT_TOKEN_KEY,
)
from agent_artifacts.memory import (
    TX_COMMITTED,
    TX_ROLLED_BACK,
    TX_SCOPE_SUBGRAPH,
    ValidationPipeline,
)
from agent_artifacts.storage.sqlite import SQLiteStorage

pytest.importorskip("langchain")


def test_langchain_finalize_commits(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    pipeline = ValidationPipeline.default(
        confidence_threshold=0.5,
        enable_contradiction_check=False,
        enable_staged_conflict_check=False,
    )
    adapter = LangChainAdapter(storage, default_validation=pipeline)
    handler = adapter.callback_handler(
        actor="tester",
        reason="langchain finalize",
        finalize=True,
    )

    run_id = uuid.uuid4()
    handler.on_chain_start({"name": "demo"}, {}, run_id)
    handler.on_chain_end({}, run_id)

    tx_id = handler.root_tx_id
    assert tx_id is not None
    tx = storage.get_transaction(tx_id)
    assert tx.status == TX_COMMITTED


def test_langchain_error_rolls_back(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    pipeline = ValidationPipeline.default(
        confidence_threshold=0.5,
        enable_contradiction_check=False,
        enable_staged_conflict_check=False,
    )
    adapter = LangChainAdapter(storage, default_validation=pipeline)
    handler = adapter.callback_handler(
        actor="tester",
        reason="langchain error",
        finalize=True,
    )

    run_id = uuid.uuid4()
    handler.on_chain_start({"name": "demo"}, {}, run_id)
    handler.on_chain_error(RuntimeError("boom"), run_id)

    tx_id = handler.root_tx_id
    assert tx_id is not None
    tx = storage.get_transaction(tx_id)
    assert tx.status == TX_ROLLED_BACK


def test_langchain_metadata_context_reuse(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangChainAdapter(storage)
    context = adapter.start_context(actor="tester", reason="manual")

    metadata = {}
    adapter.attach_context(metadata, context)

    handler = adapter.callback_handler()
    run_id = uuid.uuid4()
    handler.on_chain_start({"name": "demo"}, {}, run_id, metadata=metadata)

    resolved = adapter.get_context_for_run(run_id)
    assert resolved is not None
    assert resolved.tx_id == context.tx_id
    assert metadata[LANGCHAIN_CONTEXT_KEY] is context
    assert metadata[LANGCHAIN_CONTEXT_TOKEN_KEY] == context.tx_id


def test_langchain_subgraph_scope_spawns_child(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangChainAdapter(storage)
    handler = adapter.callback_handler(
        actor="tester",
        reason="subgraph",
        tx_scope=TX_SCOPE_SUBGRAPH,
    )

    root_run = uuid.uuid4()
    child_run = uuid.uuid4()
    handler.on_chain_start({"name": "root"}, {}, root_run)
    handler.on_chain_start({"name": "child"}, {}, child_run, parent_run_id=root_run)

    parent_ctx = adapter.get_context_for_run(root_run)
    child_ctx = adapter.get_context_for_run(child_run)

    assert parent_ctx is not None
    assert child_ctx is not None
    assert child_ctx.tx_id != parent_ctx.tx_id
    assert child_ctx.lineage.get("parent_tx_id") == parent_ctx.tx_id
