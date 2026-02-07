from agent_artifacts.api import validate_with_pipeline
from agent_artifacts.memory import MemoryEntry, ValidationPolicy
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_policy_from_yaml(tmp_path):
    policy_yaml = """
version: "1.0"
rules:
  - name: confidence_threshold
    on_fail: reject
    config:
      threshold: 0.9
"""
    policy_path = tmp_path / "policy.yaml"
    policy_path.write_text(policy_yaml.strip(), encoding="utf-8")
    policy = ValidationPolicy.from_file(policy_path)
    assert policy.rules[0].name == "confidence_threshold"


def test_policy_requires_human_approval(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="human approval required")
    entry = MemoryEntry.new(
        key="user.preference.mode",
        value="safe",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_id, entry)

    policy = ValidationPolicy.from_dict(
        {
            "version": "1.0",
            "require_human_approval": True,
            "rules": [
                {"name": "confidence_threshold", "config": {"threshold": 0.8}},
            ],
        }
    )
    record = validate_with_pipeline(storage, tx_id=tx_id, pipeline=policy.build_pipeline())
    assert record.status == "needs_review"
    assert record.metadata.get("approval_required") is True


def test_policy_pii_check_needs_review(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="pii check")
    entry = MemoryEntry.new(
        key="user.contact",
        value={"email": "test@example.com"},
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_id, entry)

    policy = ValidationPolicy.from_dict(
        {
            "version": "1.0",
            "rules": [
                {"name": "pii_check", "on_fail": "needs_review"},
            ],
        }
    )
    record = validate_with_pipeline(storage, tx_id=tx_id, pipeline=policy.build_pipeline())
    assert record.status == "needs_review"
