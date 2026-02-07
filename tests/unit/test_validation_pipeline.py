from agent_artifacts.api import validate_with_pipeline
from agent_artifacts.memory import (
    MemoryEntry,
    StaticVerifier,
    ValidationPipeline,
    ValidationRecord,
    VerifierResult,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_validation_pipeline_approves(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="pipeline approval")
    entry = MemoryEntry.new(
        key="user.preference.theme",
        value="light",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_id, entry)

    pipeline = ValidationPipeline.default(confidence_threshold=0.8)
    record = validate_with_pipeline(storage, tx_id=tx_id, pipeline=pipeline)

    assert record.status == "approved"
    tx = storage.get_transaction(tx_id)
    assert tx.status == "VALIDATED"


def test_validation_pipeline_detects_contradiction(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    existing_tx = storage.begin_transaction(actor="tester", reason="seed memory")
    existing_entry = MemoryEntry.new(
        key="user.preference.language",
        value="fr",
        type="preference",
        source="unit test",
        confidence=0.95,
    )
    storage.stage_memory(existing_tx, existing_entry)
    storage.commit_transaction(
        existing_tx,
        ValidationRecord(
            status="approved",
            confidence=0.95,
            evidence="seed memory",
            validator="pytest",
        ),
    )

    tx_id = storage.begin_transaction(actor="tester", reason="contradiction")
    entry = MemoryEntry.new(
        key="user.preference.language",
        value="en",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_id, entry)

    pipeline = ValidationPipeline.default(confidence_threshold=0.8, enable_contradiction_check=True)
    record = validate_with_pipeline(storage, tx_id=tx_id, pipeline=pipeline)

    assert record.status == "rejected"


def test_validation_pipeline_uses_verifier(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="verifier review")
    entry = MemoryEntry.new(
        key="user.preference.deploy_mode",
        value="docker",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_id, entry)

    verifier = StaticVerifier(
        VerifierResult(status="needs_review", confidence=0.4, evidence="manual review required")
    )
    pipeline = ValidationPipeline.default(confidence_threshold=0.8, verifier=verifier)
    record = validate_with_pipeline(storage, tx_id=tx_id, pipeline=pipeline)

    assert record.status == "needs_review"


def test_validation_pipeline_detects_staged_conflict(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="staged conflict")
    entry_one = MemoryEntry.new(
        key="user.preference.language",
        value="fr",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    entry_two = MemoryEntry.new(
        key="user.preference.language",
        value="en",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_id, entry_one)
    storage.stage_memory(tx_id, entry_two)

    pipeline = ValidationPipeline.default()
    record = validate_with_pipeline(storage, tx_id=tx_id, pipeline=pipeline)

    assert record.status == "rejected"
