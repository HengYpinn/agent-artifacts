from pathlib import Path

from agent_artifacts.api import memory_redact_with_policy
from agent_artifacts.memory import MemoryEntry, RedactionPolicy, ValidationRecord, apply_redaction
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_apply_redaction_policy_nested_path():
    policy = RedactionPolicy.from_dict(
        {
            "version": "1.0",
            "defaults": {"action": "replace", "replacement": "[REDACTED]"},
            "rules": [
                {
                    "name": "mask_email",
                    "key": "user.profile",
                    "paths": ["contact.email"],
                    "patterns": ["email"],
                    "action": "mask",
                    "config": {"keep_last": 3, "mask_char": "*"},
                }
            ],
        }
    )
    entry = MemoryEntry(
        entry_id="",
        idempotency_key="",
        key="user.profile",
        value={"contact": {"email": "user@example.com"}, "name": "Ada"},
        type="semantic",
        source="unit",
        confidence=0.9,
        created_at="2026-01-05T00:00:00+00:00",
    )
    report = apply_redaction([entry], policy=policy)
    assert report.changes
    redacted = report.changes[0].redacted_value
    assert redacted["contact"]["email"].endswith("com")
    assert redacted["contact"]["email"].startswith("***")


def test_memory_redact_with_policy_applies_updates(tmp_path: Path):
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
        created_at="2026-01-06T00:00:00+00:00",
    )
    tx_id = storage.begin_transaction(actor="tester", reason="redact policy")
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

    policy = RedactionPolicy.from_dict(
        {
            "version": "1.0",
            "rules": [
                {
                    "name": "hash_email",
                    "key": "user.contact.email",
                    "patterns": ["email"],
                    "action": "hash",
                }
            ],
        }
    )

    report = memory_redact_with_policy(
        storage,
        policy=policy,
        reason="policy test",
        dry_run=False,
    )
    assert report.changes
    updated = storage.get_memory_entry(entry.entry_id)
    assert updated.value != "user@example.com"
    assert updated.metadata.get("redacted") is True
