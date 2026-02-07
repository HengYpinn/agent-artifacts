import os
import uuid

import pytest

psycopg = pytest.importorskip("psycopg")
from psycopg import sql

from agent_artifacts.memory import MemoryEntry, ValidationRecord
from agent_artifacts.skills import SkillArtifact
from agent_artifacts.storage.postgres import PostgresStorage


DSN = os.getenv("AGENT_ARTIFACTS_TEST_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(
    not DSN,
    reason="Set AGENT_ARTIFACTS_TEST_POSTGRES_DSN to run Postgres storage tests.",
)


@pytest.fixture()
def storage():
    # Postgres schema names cannot contain hyphens.
    schema = f"agent_artifacts_test_{uuid.uuid4().hex}"
    with psycopg.connect(DSN) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    storage = PostgresStorage(dsn=DSN, schema=schema)
    storage.initialize()
    yield storage
    with psycopg.connect(DSN) as conn:
        conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema)))


def test_postgres_skill_roundtrip(storage):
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


def test_postgres_transaction_commit(storage):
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
    assert tx.validation
    memory = list(storage.list_memory(key="user_preference.deploy_mode"))
    assert len(memory) == 1
