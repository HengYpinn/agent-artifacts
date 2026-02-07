import threading
from typing import Annotated, TypedDict
import pytest

from agent_artifacts.adapters.langgraph import (
    LangGraphAdapter,
    LangGraphAdapterError,
    LangGraphContext,
    LANGGRAPH_CONTEXT_KEY,
    LANGGRAPH_CONTEXT_TOKEN_KEY,
    LANGGRAPH_EDGE_PATH_KEY,
    LANGGRAPH_GRAPH_TRACE_DECISION,
    LANGGRAPH_METRIC_MEMORY_STAGED,
    LANGGRAPH_METRIC_TX_COMMITTED,
    LANGGRAPH_METRIC_TX_ROLLED_BACK,
    LANGGRAPH_NODE_TRACE_DECISION,
    merge_context,
    merge_context_token,
)
from agent_artifacts.memory import (
    MemoryEntry,
    TX_COMMITTED,
    TX_ROLLED_BACK,
    TX_SCOPE_RUN,
    TX_SCOPE_SUBGRAPH,
    ValidationPipeline,
    ValidationRecord,
)
from agent_artifacts.storage.sqlite import SQLiteStorage


class _FailingApp:
    def invoke(self, state):
        raise RuntimeError("boom")


class _EchoApp:
    def invoke(self, state):
        return dict(state)


class _CaptureContextApp:
    def invoke(self, state):
        ctx = state["_agent_artifacts"]
        return {"child_tx_id": ctx.tx_id}


class _AsyncEchoApp:
    async def ainvoke(self, state):
        return dict(state)


class _StreamApp:
    def __init__(self, adapter):
        self._adapter = adapter

    def stream(self, state):
        ctx = state[self._adapter.context_key]
        self._adapter.stage(
            ctx,
            key="user.preference.stream",
            value=True,
            entry_type="preference",
            source="unit test",
            confidence=0.9,
        )
        yield {"step": 1}
        yield {"step": 2}


class _AsyncStreamApp:
    async def astream(self, state):
        yield {"step": 1}
        yield {"step": 2}

class _StreamEventsApp:
    def stream(self, state):
        yield "tick"
        yield {"step": 1}


class _MetricsHook:
    def __init__(self):
        self.calls = []

    def increment(self, name, value=1, *, tags=None):
        self.calls.append((name, value, tags or {}))


def test_adapter_defaults_match_constants():
    adapter = LangGraphAdapter(SQLiteStorage(":memory:"))

    assert adapter.context_key == LANGGRAPH_CONTEXT_KEY
    assert adapter.context_token_key == LANGGRAPH_CONTEXT_TOKEN_KEY
    assert adapter.edge_path_key == LANGGRAPH_EDGE_PATH_KEY
    assert adapter.node_trace_decision == LANGGRAPH_NODE_TRACE_DECISION
    assert adapter.graph_trace_decision == LANGGRAPH_GRAPH_TRACE_DECISION


def test_wrap_node_traces_and_returns_delta(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage, trace_nodes=True)
    context = adapter.start_context(actor="tester", reason="trace node")

    state = {"value": 1, "input": "hello"}
    adapter.attach_context(state, context)

    def node(state, ctx):
        return {"value": state["value"] + 1}

    result = adapter.wrap_node(node)(state)

    assert result["value"] == 2
    assert result[adapter.context_key] is context
    assert result[adapter.edge_path_key] == ["node"]
    assert "input" not in result

    traces = list(storage.list_traces(tx_id=context.tx_id, limit=10))
    assert any(
        trace.decision == "graph.node" and trace.metadata.get("node") == "node"
        for trace in traces
    )


def test_wrap_node_rehydrates_missing_context(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    context = adapter.start_context(actor="tester", reason="rehydrate context")

    state = {adapter.context_token_key: context.tx_id}

    def node(state, ctx):
        return {"value": "ok"}

    result = adapter.wrap_node(node)(state)

    assert result["value"] == "ok"
    assert result[adapter.context_key] is context
    assert result[adapter.context_token_key] == context.tx_id
    assert result[adapter.edge_path_key] == ["node"]


def test_invoke_rolls_back_on_error(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    context = adapter.start_context(actor="tester", reason="failure path")

    try:
        adapter.invoke(_FailingApp(), {"input": "hi"}, context=context)
    except RuntimeError:
        pass

    tx = storage.get_transaction(context.tx_id)
    assert tx.status == TX_ROLLED_BACK


def test_metrics_hook_counts(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    hook = _MetricsHook()
    adapter = LangGraphAdapter(storage, metrics_hook=hook)
    context = adapter.start_context(actor="tester", reason="metrics")

    entry_one = MemoryEntry.new(
        key="user.preference.color",
        value="blue",
        type="preference",
        source="unit test",
        confidence=0.9,
        tx_id=context.tx_id,
    )
    entry_two = MemoryEntry.new(
        key="user.preference.size",
        value="medium",
        type="preference",
        source="unit test",
        confidence=0.9,
        tx_id=context.tx_id,
    )
    adapter.stage_entries(context, [entry_one, entry_two])
    adapter.commit(context, _approved_validation("metrics"))

    rollback_ctx = adapter.start_context(actor="tester", reason="rollback metrics")
    adapter.rollback(rollback_ctx, reason="metrics rollback")

    names = [call[0] for call in hook.calls]
    assert LANGGRAPH_METRIC_MEMORY_STAGED in names
    assert LANGGRAPH_METRIC_TX_COMMITTED in names
    assert LANGGRAPH_METRIC_TX_ROLLED_BACK in names

    staged = [call for call in hook.calls if call[0] == LANGGRAPH_METRIC_MEMORY_STAGED]
    assert staged and staged[0][1] == 2


def test_invoke_reuses_existing_context_when_scope_run(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage, tx_scope=TX_SCOPE_RUN)
    context = adapter.start_context(actor="tester", reason="scope run")

    state = {"input": "hi"}
    adapter.attach_context(state, context)

    result, resolved = adapter.invoke(_EchoApp(), state)

    assert resolved is context
    assert result[adapter.context_key] is context


def test_invoke_subgraph_spawns_child_and_restores_parent(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    parent = adapter.start_context(actor="tester", reason="parent run")

    state = {"input": "hi"}
    adapter.attach_context(state, parent)

    result, resolved = adapter.invoke(
        _CaptureContextApp(),
        state,
        tx_scope=TX_SCOPE_SUBGRAPH,
    )

    child_tx_id = result["child_tx_id"]
    assert child_tx_id != parent.tx_id
    assert resolved is parent
    assert result[adapter.context_key] is parent

    child_tx = storage.get_transaction(child_tx_id)
    assert child_tx.actor == parent.actor
    assert child_tx.reason == parent.reason
    assert child_tx.lineage.get("parent_tx_id") == parent.tx_id
    assert child_tx.lineage.get("tx_scope") == TX_SCOPE_SUBGRAPH


def test_invoke_sets_correlation_id(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage, trace_graph=True)
    result, context = adapter.invoke(
        _EchoApp(),
        {"input": "hi"},
        actor="tester",
        reason="corr",
        correlation_id="corr-1",
    )

    assert context.lineage.get("correlation_id") == "corr-1"

    traces = list(storage.list_traces(limit=10, tx_id=context.tx_id))
    assert traces
    assert traces[0].lineage.get("correlation_id") == "corr-1"


def test_stage_helper_scopes_entry(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    context = adapter.start_context(actor="tester", reason="stage helper")

    entry = adapter.stage(
        context,
        key="user.preference.theme",
        value="light",
        entry_type="preference",
        source="unit test",
        confidence=0.9,
    )

    assert entry.tx_id == context.tx_id
    assert entry.lineage.get("tx_id") == context.tx_id


def test_context_token_rehydrates_context(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    context = adapter.start_context(actor="tester", reason="token recovery")

    state = {adapter.context_token_key: context.tx_id}
    recovered = adapter.get_context(state)

    assert recovered is context
    assert state[adapter.context_key] is context


def test_context_rehydrates_from_storage(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    context = adapter.start_context(actor="tester", reason="rehydrate storage")

    new_adapter = LangGraphAdapter(storage)
    state = {new_adapter.context_token_key: context.tx_id}
    recovered = new_adapter.get_context(state)

    assert recovered.tx_id == context.tx_id
    assert recovered.actor == context.actor
    assert recovered.reason == context.reason


def test_invoke_finalize_commits(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    pipeline = ValidationPipeline.default(
        confidence_threshold=0.5,
        enable_contradiction_check=False,
        enable_staged_conflict_check=False,
    )
    adapter = LangGraphAdapter(storage, default_validation=pipeline)

    class _StagingApp:
        def __init__(self, adapter):
            self._adapter = adapter

        def invoke(self, state):
            ctx = state[self._adapter.context_key]
            self._adapter.stage(
                ctx,
                key="user.preference.language",
                value="en",
                entry_type="preference",
                source="unit test",
                confidence=0.9,
            )
            return {"ok": True}

    result, context = adapter.invoke(
        _StagingApp(adapter),
        {"input": "hi"},
        actor="tester",
        reason="finalize",
        finalize=True,
    )

    assert result["ok"] is True
    tx = storage.get_transaction(context.tx_id)
    assert tx.status == TX_COMMITTED


def test_context_token_mismatch_raises(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    context = adapter.start_context(actor="tester", reason="token mismatch")

    state = {
        adapter.context_key: context,
        adapter.context_token_key: "different-tx",
    }

    with pytest.raises(LangGraphAdapterError):
        adapter.get_context(state)


def test_parallel_stage_serializes_storage(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    context = adapter.start_context(actor="tester", reason="parallel stage")
    errors = []

    def worker(value):
        try:
            adapter.stage(
                context,
                key="user.preference.mode",
                value=value,
                entry_type="preference",
                source="unit test",
                confidence=0.9,
            )
        except Exception as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=worker, args=("fast",)),
        threading.Thread(target=worker, args=("safe",)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors

    adapter.commit(context, _approved_validation("parallel stage"))
    memory = list(storage.list_memory(key="user.preference.mode", limit=10))
    assert len(memory) == 2


def test_parallel_branches_merge_and_commit(tmp_path):
    langgraph = pytest.importorskip("langgraph.graph")
    StateGraph = langgraph.StateGraph
    END = langgraph.END

    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)

    def split(state, ctx):
        return {}

    def branch_a(state, ctx):
        adapter.stage(
            ctx,
            key="user.preference.color",
            value="blue",
            entry_type="preference",
            source="langgraph",
            confidence=0.9,
        )
        return {"branch_a": True}

    def branch_b(state, ctx):
        adapter.stage(
            ctx,
            key="user.preference.size",
            value="medium",
            entry_type="preference",
            source="langgraph",
            confidence=0.9,
        )
        return {"branch_b": True}

    def merge(state, ctx):
        assert state["branch_a"] is True
        assert state["branch_b"] is True
        adapter.commit(ctx, _approved_validation("parallel branches"))
        return {"merged": True}

    class State(TypedDict, total=False):
        _agent_artifacts: Annotated[LangGraphContext, merge_context]
        _agent_artifacts_tx_id: Annotated[str, merge_context_token]
        input: str
        branch_a: bool
        branch_b: bool
        merged: bool

    graph = StateGraph(State)
    graph.add_node("split", adapter.wrap_node(split))
    graph.add_node("branch_a", adapter.wrap_node(branch_a))
    graph.add_node("branch_b", adapter.wrap_node(branch_b))
    graph.add_node("merge", adapter.wrap_node(merge))
    graph.set_entry_point("split")
    graph.add_edge("split", "branch_a")
    graph.add_edge("split", "branch_b")
    graph.add_edge("branch_a", "merge")
    graph.add_edge("branch_b", "merge")
    graph.add_edge("merge", END)

    app = graph.compile()

    result, context = adapter.invoke(
        app,
        {"input": "parallel"},
        actor="tester",
        reason="parallel branches",
    )

    assert result["merged"] is True
    tx = storage.get_transaction(context.tx_id)
    assert tx.status == TX_COMMITTED


def test_trace_metadata_contract(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage, trace_nodes=True, trace_graph=True)
    context = adapter.start_context(actor="tester", reason="trace contract")

    state = {"value": 1}
    adapter.attach_context(state, context)

    def node(state, ctx):
        return {"value": state["value"] + 1}

    adapter.wrap_node(node)(state)
    adapter.invoke(_EchoApp(), {"input": "hi"}, actor="tester", reason="graph trace")

    traces = list(storage.list_traces(limit=20))
    node_traces = [
        trace for trace in traces if trace.decision == LANGGRAPH_NODE_TRACE_DECISION
    ]
    graph_traces = [
        trace for trace in traces if trace.decision == LANGGRAPH_GRAPH_TRACE_DECISION
    ]

    assert node_traces
    node_metadata = node_traces[0].metadata
    assert "node" in node_metadata
    assert "status" in node_metadata
    assert "duration_ms" in node_metadata
    assert "tx_scope" in node_metadata
    assert "edge_path" in node_metadata
    assert "edge_to" in node_metadata

    assert graph_traces
    graph_metadata = graph_traces[0].metadata
    assert "duration_ms" in graph_metadata
    assert "tx_scope" in graph_metadata


@pytest.mark.asyncio
async def test_wrap_node_async_traces_and_returns_delta(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage, trace_nodes=True)
    context = adapter.start_context(actor="tester", reason="async node")

    state = {"value": 1}
    adapter.attach_context(state, context)

    async def node(state, ctx):
        return {"value": state["value"] + 1}

    result = await adapter.wrap_node_async(node)(state)

    assert result["value"] == 2
    assert result[adapter.context_key] is context
    assert result[adapter.edge_path_key] == ["node"]

    traces = list(storage.list_traces(tx_id=context.tx_id, limit=10))
    assert any(
        trace.decision == "graph.node" and trace.metadata.get("node") == "node"
        for trace in traces
    )


@pytest.mark.asyncio
async def test_ainvoke_uses_async_app(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    result, context = await adapter.ainvoke(
        _AsyncEchoApp(),
        {"input": "hi"},
        actor="tester",
        reason="async",
    )

    assert result["input"] == "hi"
    assert result[adapter.context_key] is context


def test_stream_yields_updates_and_finalizes(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    pipeline = ValidationPipeline.default(
        confidence_threshold=0.5,
        enable_contradiction_check=False,
        enable_staged_conflict_check=False,
    )
    adapter = LangGraphAdapter(storage, default_validation=pipeline)

    updates = list(
        adapter.stream(
            _StreamApp(adapter),
            {"input": "hi"},
            actor="tester",
            reason="stream",
            finalize=True,
        )
    )

    assert updates and updates[0]["step"] == 1
    ctx = updates[-1][adapter.context_key]
    assert ctx.tx_id == updates[0][adapter.context_key].tx_id

    tx = storage.get_transaction(ctx.tx_id)
    assert tx.status == TX_COMMITTED


def test_stream_cancel_rolls_back(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    pipeline = ValidationPipeline.default(
        confidence_threshold=0.5,
        enable_contradiction_check=False,
        enable_staged_conflict_check=False,
    )
    adapter = LangGraphAdapter(storage, default_validation=pipeline)

    stream = adapter.stream(
        _StreamApp(adapter),
        {"input": "hi"},
        actor="tester",
        reason="stream cancel",
        finalize=True,
    )
    first = next(stream)
    ctx = first[adapter.context_key]
    stream.close()

    tx = storage.get_transaction(ctx.tx_id)
    assert tx.status == TX_ROLLED_BACK


def test_stream_allows_non_dict_events(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    updates = list(
        adapter.stream(
            _StreamEventsApp(),
            {"input": "hi"},
            actor="tester",
            reason="stream events",
        )
    )

    assert "tick" in updates


def test_stream_rejects_non_dict_events(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)
    with pytest.raises(LangGraphAdapterError):
        list(
            adapter.stream(
                _StreamEventsApp(),
                {"input": "hi"},
                actor="tester",
                reason="stream events",
                allow_non_dict_events=False,
            )
        )


@pytest.mark.asyncio
async def test_astream_yields_updates(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    adapter = LangGraphAdapter(storage)

    updates = []
    async for item in adapter.astream(
        _AsyncStreamApp(),
        {"input": "hi"},
        actor="tester",
        reason="astream",
    ):
        updates.append(item)

    assert updates and updates[0]["step"] == 1
    ctx = updates[-1][adapter.context_key]
    assert ctx.tx_id == updates[0][adapter.context_key].tx_id


@pytest.mark.asyncio
async def test_astream_cancel_rolls_back(tmp_path):
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()

    pipeline = ValidationPipeline.default(
        confidence_threshold=0.5,
        enable_contradiction_check=False,
        enable_staged_conflict_check=False,
    )
    adapter = LangGraphAdapter(storage, default_validation=pipeline)

    stream = adapter.astream(
        _AsyncStreamApp(),
        {"input": "hi"},
        actor="tester",
        reason="astream cancel",
        finalize=True,
    )
    first = await stream.__anext__()
    ctx = first[adapter.context_key]
    await stream.aclose()

    tx = storage.get_transaction(ctx.tx_id)
    assert tx.status == TX_ROLLED_BACK


def _approved_validation(reason: str) -> ValidationRecord:
    return ValidationRecord(
        status="approved",
        confidence=0.95,
        evidence=reason,
        validator="pytest",
    )
