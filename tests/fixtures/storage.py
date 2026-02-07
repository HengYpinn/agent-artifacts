from __future__ import annotations

from agent_artifacts.storage.base import StorageBackend


class DummyBackend(StorageBackend):
    def __init__(self, **config: object) -> None:
        self.config = config

    def initialize(self) -> None:
        raise NotImplementedError

    def upsert_skill(self, skill) -> None:
        raise NotImplementedError

    def list_skills(self, name=None):
        raise NotImplementedError

    def get_skill(self, name, version=None):
        raise NotImplementedError

    def begin_transaction(self, actor, reason, metadata=None, *, idempotency_key=None, lineage=None):
        raise NotImplementedError

    def get_transaction(self, tx_id):
        raise NotImplementedError

    def stage_memory(self, tx_id, entry):
        raise NotImplementedError

    def list_staged_memory(
        self,
        tx_id,
        key=None,
        entry_type=None,
        source=None,
        min_confidence=None,
        max_confidence=None,
        limit=100,
    ):
        raise NotImplementedError

    def list_memory(
        self,
        key=None,
        entry_type=None,
        source=None,
        created_after=None,
        created_before=None,
        min_confidence=None,
        max_confidence=None,
        limit=100,
    ):
        raise NotImplementedError

    def get_memory_entry(self, entry_id):
        raise NotImplementedError

    def redact_memory(self, entry_id, *, redacted_value, metadata):
        raise NotImplementedError

    def validate_transaction(self, tx_id, validation):
        raise NotImplementedError

    def commit_transaction(self, tx_id, validation=None, *, supersede=False):
        raise NotImplementedError

    def rollback_transaction(self, tx_id, reason):
        raise NotImplementedError

    def record_trace(self, trace):
        raise NotImplementedError

    def list_traces(
        self,
        limit=100,
        tx_id=None,
        decision=None,
        skill_ref=None,
        result=None,
        created_after=None,
        created_before=None,
        correlation_id=None,
    ):
        raise NotImplementedError

    def list_journal(self, limit=100, tx_id=None, event_type=None, entity_type=None, entity_id=None):
        raise NotImplementedError
