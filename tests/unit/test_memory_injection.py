from pathlib import Path

from agent_artifacts.adapters.langgraph import LangGraphAdapter
from agent_artifacts.memory import (
    MemoryEntry,
    MemoryInjectionConfig,
    MemoryInjectionHook,
    MemoryQueryConfig,
    ValidationRecord,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


def _commit_entries(storage: SQLiteStorage, entries: list[MemoryEntry]) -> None:
    tx_id = storage.begin_transaction(actor="tester", reason="inject")
    for entry in entries:
        storage.stage_memory(tx_id, entry)
    storage.commit_transaction(
        tx_id,
        ValidationRecord(
            status="approved",
            confidence=0.9,
            evidence="unit test",
            validator="pytest",
        ),
    )


def test_memory_injection_hook_basic(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    entry = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.preference.color",
        value="blue",
        type="preference",
        source="unit",
        confidence=0.9,
        created_at="2026-01-07T00:00:00+00:00",
    )
    _commit_entries(storage, [entry])

    adapter = LangGraphAdapter(
        storage,
        memory_injection=MemoryInjectionHook(
            query=MemoryQueryConfig(keys=["user.preference.color"], limit=10),
            config=MemoryInjectionConfig(max_tokens=120, max_entries=5),
        ),
    )
    context = adapter.start_context(actor="tester", reason="prompt")

    result = adapter.prepare_prompt("Base prompt.", context)
    assert "Memory Context" in result
    assert "user.preference.color" in result


def test_memory_injection_conflict_strategy(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    entry_one = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.preference.mode",
        value="fast",
        type="preference",
        source="unit",
        confidence=0.4,
        created_at="2026-01-08T00:00:00+00:00",
    )
    entry_two = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.preference.mode",
        value="safe",
        type="preference",
        source="unit",
        confidence=0.9,
        created_at="2026-01-09T00:00:00+00:00",
    )
    _commit_entries(storage, [entry_one, entry_two])

    adapter = LangGraphAdapter(
        storage,
        memory_injection=MemoryInjectionHook(
            query=MemoryQueryConfig(keys=["user.preference.mode"], limit=10),
            config=MemoryInjectionConfig(max_tokens=120, max_entries=5),
            conflict_strategy="highest_confidence",
        ),
    )
    context = adapter.start_context(actor="tester", reason="prompt")

    result = adapter.prepare_prompt("Base prompt.", context)
    assert "safe" in result
    assert "fast" not in result


def test_memory_injection_token_budget(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    entries = [
        MemoryEntry(
            entry_id="",
            idempotency_key="",
            key=f"user.preference.item_{idx}",
            value="value",
            type="preference",
            source="unit",
            confidence=0.9,
            created_at=f"2026-01-10T00:00:0{idx}+00:00",
        )
        for idx in range(3)
    ]
    _commit_entries(storage, entries)

    adapter = LangGraphAdapter(
        storage,
        memory_injection=MemoryInjectionHook(
            query=MemoryQueryConfig(key_prefixes=["user.preference.item_"], limit=10),
            config=MemoryInjectionConfig(max_tokens=12, max_entries=10),
        ),
    )
    context = adapter.start_context(actor="tester", reason="prompt")

    result = adapter.prepare_prompt("Base prompt.", context)
    assert "Memory Context" not in result
