from pathlib import Path

from agent_artifacts.api import memory_redact, memory_snapshot
from agent_artifacts.memory import (
    MemoryConflictError,
    MemoryEntry,
    ValidationRecord,
    resolve_conflicts,
    scan_pii_entries,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


def _commit_entries(storage: SQLiteStorage, entries: list[MemoryEntry]) -> None:
    tx_id = storage.begin_transaction(actor="tester", reason="governance")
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


def test_memory_query_filters(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    entry_one = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.preference.color",
        value="blue",
        type="preference",
        source="unit",
        confidence=0.9,
        created_at="2026-01-01T00:00:00+00:00",
    )
    entry_two = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.profile.role",
        value="admin",
        type="semantic",
        source="unit",
        confidence=0.8,
        created_at="2026-01-02T00:00:00+00:00",
    )
    _commit_entries(storage, [entry_one, entry_two])

    by_type = list(storage.list_memory(entry_type="preference", limit=10))
    assert len(by_type) == 1
    assert by_type[0].key == "user.preference.color"

    by_time = list(
        storage.list_memory(
            created_after="2026-01-01T12:00:00+00:00",
            limit=10,
        )
    )
    assert len(by_time) == 1
    assert by_time[0].key == "user.profile.role"


def test_conflict_resolution():
    entry_one = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.preference.mode",
        value="fast",
        type="preference",
        source="unit",
        confidence=0.7,
        created_at="2026-01-01T00:00:00+00:00",
    )
    entry_two = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.preference.mode",
        value="safe",
        type="preference",
        source="unit",
        confidence=0.9,
        created_at="2026-01-02T00:00:00+00:00",
    )
    result = resolve_conflicts([entry_one, entry_two], strategy="latest")
    assert result.conflicts
    assert result.resolved[0].value == "safe"

    try:
        resolve_conflicts([entry_one, entry_two], strategy="reject")
    except MemoryConflictError:
        pass
    else:
        raise AssertionError("Expected MemoryConflictError for reject strategy.")


def test_pii_scan_and_redaction(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    entry = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.contact.email",
        value="user@example.com",
        type="semantic",
        source="unit",
        confidence=0.9,
        created_at="2026-01-03T00:00:00+00:00",
    )
    _commit_entries(storage, [entry])

    matches = scan_pii_entries(storage.list_memory(limit=10))
    assert matches
    assert matches[0]["key"] == "user.contact.email"

    redacted = memory_redact(
        storage,
        entry_id=entry.entry_id,
        reason="PII removal",
        actor="tester",
        redacted_value="[REDACTED]",
    )
    assert redacted.metadata.get("redacted") is True
    assert redacted.metadata.get("redaction_reason") == "PII removal"
    assert redacted.value == "[REDACTED]"


def test_memory_snapshot(tmp_path: Path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    entry = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.preference.language",
        value="en",
        type="preference",
        source="unit",
        confidence=0.9,
        created_at="2026-01-04T00:00:00+00:00",
    )
    _commit_entries(storage, [entry])

    snapshot = memory_snapshot(storage, key="user.preference.language", limit=10)
    assert snapshot["entries"]
    assert snapshot["filters"]["key"] == "user.preference.language"
