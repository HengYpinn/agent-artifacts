from agent_artifacts.skills import SkillArtifact
from agent_artifacts.audit import DecisionTrace
from agent_artifacts.memory import MemoryEntry, ValidationRecord
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_skill_roundtrip(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.0.0",
        "type": "workflow",
        "steps": [{"run": "echo hello"}],
    }
    skill = SkillArtifact(
        name="sample",
        version="1.0.0",
        type="workflow",
        kind="Skill",
        spec=spec,
    )

    storage.upsert_skill(skill)
    loaded = storage.get_skill("sample", "1.0.0")

    assert loaded.name == "sample"
    assert loaded.version == "1.0.0"
    assert loaded.type == "workflow"
    assert loaded.spec["steps"][0]["run"] == "echo hello"
    assert loaded.artifact_id
    assert loaded.idempotency_key == "sample@1.0.0"


def test_trace_roundtrip(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    trace = DecisionTrace.new(
        decision="execute_skill",
        skill_ref="sample@1.0.0",
        reason="unit test",
        confidence=0.5,
        result="success",
    )
    storage.record_trace(trace)

    traces = list(storage.list_traces())
    assert traces
    assert traces[0].trace_id == trace.trace_id
    assert traces[0].idempotency_key


def test_trace_append_only_and_filters(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    trace_one = DecisionTrace.new(
        decision="execute_skill",
        skill_ref="sample@1.0.0",
        reason="unit test",
        confidence=0.6,
        result="success",
    )
    trace_two = DecisionTrace.new(
        decision="execute_skill",
        skill_ref="sample@1.0.0",
        reason="unit test",
        confidence=0.6,
        result="success",
    )
    trace_three = DecisionTrace(
        trace_id="trace-3",
        idempotency_key="trace-3",
        timestamp="2024-01-02T00:00:00+00:00",
        decision="execute_skill",
        skill_ref="other@1.0.0",
        reason="filter test",
        confidence=0.9,
        result="failure",
        metadata={"correlation_id": "corr-1"},
        lineage={"correlation_id": "corr-1"},
    )
    trace_four = DecisionTrace(
        trace_id="trace-4",
        idempotency_key="trace-4",
        timestamp="2024-01-01T00:00:00+00:00",
        decision="execute_skill",
        skill_ref="other@1.0.0",
        reason="filter test",
        confidence=0.9,
        result="success",
    )

    storage.record_trace(trace_one)
    storage.record_trace(trace_two)
    storage.record_trace(trace_three)
    storage.record_trace(trace_four)

    same_skill = list(storage.list_traces(skill_ref="sample@1.0.0", limit=10))
    assert len(same_skill) == 2

    failures = list(storage.list_traces(result="failure", limit=10))
    assert len(failures) == 1
    assert failures[0].trace_id == "trace-3"

    before = list(
        storage.list_traces(created_before="2024-01-01T23:59:59+00:00", limit=10)
    )
    assert len(before) == 1
    assert before[0].trace_id == "trace-4"

    correlated = list(storage.list_traces(correlation_id="corr-1", limit=10))
    assert len(correlated) == 1
    assert correlated[0].trace_id == "trace-3"


def test_skill_tag_resolution(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    stable_spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.0.0",
        "type": "workflow",
        "tags": ["stable"],
        "steps": [{"run": "echo stable"}],
    }
    latest_spec = {
        "kind": "Skill",
        "name": "sample",
        "version": "1.1.0",
        "type": "workflow",
        "tags": ["latest"],
        "steps": [{"run": "echo latest"}],
    }
    storage.upsert_skill(
        SkillArtifact(
            name="sample",
            version="1.0.0",
            type="workflow",
            kind="Skill",
            spec=stable_spec,
        )
    )
    storage.upsert_skill(
        SkillArtifact(
            name="sample",
            version="1.1.0",
            type="workflow",
            kind="Skill",
            spec=latest_spec,
        )
    )

    tagged = storage.get_skill("sample", "stable")
    assert tagged.version == "1.0.0"


def test_transaction_commit(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="unit test")
    entry = MemoryEntry.new(
        key="user_preference.deploy_mode",
        value="docker_compose",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_id, entry)
    validation = ValidationRecord(
        status="approved",
        confidence=0.95,
        evidence="unit test",
        validator="pytest",
    )
    storage.commit_transaction(tx_id, validation)

    tx = storage.get_transaction(tx_id)
    assert tx.status == "COMMITTED"
    assert tx.committed_at
    assert tx.validation

    import sqlite3

    conn = sqlite3.connect(db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM memory").fetchone()[0]
        entry = conn.execute("SELECT entry_id, idempotency_key FROM memory").fetchone()
    finally:
        conn.close()

    assert count == 1
    assert entry[0]
    assert entry[1]


def test_transaction_scoped_idempotency(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_one = storage.begin_transaction(actor="tester", reason="first write")
    entry_one = MemoryEntry.new(
        key="user.preference.deploy_mode",
        value="docker_compose",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_one, entry_one)
    storage.commit_transaction(tx_one, _approved_validation("first write"))

    tx_two = storage.begin_transaction(actor="tester", reason="second write")
    entry_two = MemoryEntry.new(
        key="user.preference.deploy_mode",
        value="docker_compose",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    storage.stage_memory(tx_two, entry_two)
    storage.commit_transaction(tx_two, _approved_validation("second write"))

    memory = list(storage.list_memory(key="user.preference.deploy_mode", limit=10))
    assert len(memory) == 2
    assert memory[0].idempotency_key != memory[1].idempotency_key


def test_supersede_strategy_marks_prior_entries(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_one = storage.begin_transaction(actor="tester", reason="first write")
    entry_one = MemoryEntry.new(
        key="user.preference.theme",
        value="light",
        type="preference",
        source="user",
        confidence=0.9,
    )
    storage.stage_memory(tx_one, entry_one)
    storage.commit_transaction(tx_one, _approved_validation("first write"))

    tx_two = storage.begin_transaction(actor="tester", reason="second write")
    entry_two = MemoryEntry.new(
        key="user.preference.theme",
        value="dark",
        type="preference",
        source="user",
        confidence=0.95,
    )
    storage.stage_memory(tx_two, entry_two)
    storage.commit_transaction(tx_two, _approved_validation("second write"), supersede=True)

    memory = list(storage.list_memory(key="user.preference.theme", limit=10))
    assert len(memory) == 2
    latest = memory[0]
    prior = memory[1]
    assert latest.entry_id == entry_two.entry_id
    assert prior.metadata.get("superseded") is True
    assert prior.metadata.get("superseded_by") == entry_two.entry_id
    assert prior.metadata.get("superseded_by_tx_id") == tx_two


def test_staged_memory_filters(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="staged filter")
    entry_one = MemoryEntry.new(
        key="user.preference.language",
        value="fr",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    entry_two = MemoryEntry.new(
        key="user.preference.timezone",
        value="utc",
        type="preference",
        source="system",
        confidence=0.6,
    )
    storage.stage_memory(tx_id, entry_one)
    storage.stage_memory(tx_id, entry_two)

    by_source = list(storage.list_staged_memory(tx_id, source="unit test", limit=10))
    assert len(by_source) == 1
    assert by_source[0].entry_id == entry_one.entry_id

    by_confidence = list(storage.list_staged_memory(tx_id, min_confidence=0.8, limit=10))
    assert len(by_confidence) == 1
    assert by_confidence[0].entry_id == entry_one.entry_id


def test_memory_query_filters(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="memory filters")
    entry_one = MemoryEntry.new(
        key="user.preference.locale",
        value="en",
        type="preference",
        source="user",
        confidence=0.9,
    )
    entry_two = MemoryEntry.new(
        key="user.preference.locale",
        value="es",
        type="preference",
        source="system",
        confidence=0.4,
    )
    storage.stage_memory(tx_id, entry_one)
    storage.stage_memory(tx_id, entry_two)
    storage.commit_transaction(tx_id, _approved_validation("memory filters"))

    by_source = list(storage.list_memory(source="user", limit=10))
    assert len(by_source) == 1
    assert by_source[0].source == "user"

    by_confidence = list(storage.list_memory(min_confidence=0.5, limit=10))
    assert len(by_confidence) == 1
    assert by_confidence[0].confidence >= 0.5


def test_journal_append_only(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="journal test")
    entry = MemoryEntry.new(
        key="user.preference.language",
        value="fr",
        type="preference",
        source="unit test",
        confidence=0.8,
    )
    storage.stage_memory(tx_id, entry)
    storage.commit_transaction(tx_id, _approved_validation("replay test"))

    events = list(storage.list_journal(tx_id=tx_id, limit=10))
    event_types = [event.event_type for event in events]
    assert "transaction.begin" in event_types
    assert "memory.stage" in event_types
    assert "transaction.commit" in event_types

    import sqlite3

    conn = sqlite3.connect(db_path)
    try:
        events = conn.execute(
            "SELECT event_type FROM journal WHERE tx_id = ? ORDER BY seq", (tx_id,)
        ).fetchall()
    finally:
        conn.close()

    event_types = [row[0] for row in events]
    assert "transaction.begin" in event_types
    assert "memory.stage" in event_types
    assert "transaction.commit" in event_types


def test_journal_replay_order(tmp_path):
    from agent_artifacts.api import journal_replay

    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    tx_id = storage.begin_transaction(actor="tester", reason="replay test")
    entry = MemoryEntry.new(
        key="user.preference.locale",
        value="en",
        type="preference",
        source="unit test",
        confidence=0.7,
    )
    storage.stage_memory(tx_id, entry)
    storage.commit_transaction(tx_id, _approved_validation("journal test"))

    replayed = list(journal_replay(storage, tx_id=tx_id, limit=10))
    replay_types = [event.event_type for event in replayed]
    replay_seqs = [event.seq for event in replayed if event.seq is not None]
    assert replay_seqs == sorted(replay_seqs)

    import sqlite3

    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT event_type FROM journal WHERE tx_id = ? ORDER BY seq", (tx_id,)
        ).fetchall()
    finally:
        conn.close()

    ordered_types = [row[0] for row in rows]
    assert replay_types == ordered_types


def _approved_validation(reason: str) -> ValidationRecord:
    return ValidationRecord(
        status="approved",
        confidence=0.95,
        evidence=reason,
        validator="pytest",
    )
