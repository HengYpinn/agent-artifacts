# LangChain Adapter API Contract (Stable)

This document describes the public adapter contract for `agent_artifacts.adapters.langchain`.
The adapter integrates Agent Artifacts transactions and traces with LangChain callbacks.

## Stable Defaults (Constants)

```python
from agent_artifacts.adapters.langchain import (
    LangChainAdapter,
    LangChainCallbackHandler,
    LANGCHAIN_CONTEXT_KEY,
    LANGCHAIN_CONTEXT_TOKEN_KEY,
    LANGCHAIN_CORRELATION_ID_KEY,
    LANGCHAIN_CHAIN_TRACE_DECISION,
    LANGCHAIN_LLM_TRACE_DECISION,
    LANGCHAIN_TOOL_TRACE_DECISION,
    LANGCHAIN_ERROR_TRACE_DECISION,
)
```

Defaults:
- `LANGCHAIN_CONTEXT_KEY = "_agent_artifacts"`
- `LANGCHAIN_CONTEXT_TOKEN_KEY = "_agent_artifacts_tx_id"`
- `LANGCHAIN_CORRELATION_ID_KEY = "correlation_id"`
- `LANGCHAIN_CHAIN_TRACE_DECISION = "chain.run"`
- `LANGCHAIN_LLM_TRACE_DECISION = "llm.run"`
- `LANGCHAIN_TOOL_TRACE_DECISION = "tool.run"`
- `LANGCHAIN_ERROR_TRACE_DECISION = "chain.error"`

## Transaction Scope (`tx_scope`)

`tx_scope` controls how transactions are created for nested runs:

- `run` (default): child runs reuse the parent transaction.
- `subgraph`: child runs create a new child transaction. The lineage records `parent_tx_id`.

The value is stored in transaction lineage as `tx_scope`.

## Callback Handler Usage

```python
from agent_artifacts.adapters.langchain import LangChainAdapter
from agent_artifacts.memory import ValidationPipeline

storage = ...

pipeline = ValidationPipeline.default(
    confidence_threshold=0.8,
    enable_contradiction_check=True,
    enable_staged_conflict_check=True,
)

adapter = LangChainAdapter(storage, default_validation=pipeline)
handler = adapter.callback_handler(
    actor="agent",
    reason="langchain run",
    finalize=True,
)

# Example invocation (exact API depends on your LangChain version)
# chain.invoke({"input": "hello"}, config={"callbacks": [handler]})
```

If you already have a transaction, you can attach it to LangChain metadata:

```python
ctx = adapter.start_context(actor="agent", reason="existing tx")
metadata = {}
adapter.attach_context(metadata, ctx)

handler = adapter.callback_handler()
# chain.invoke({"input": "hello"}, config={"callbacks": [handler], "metadata": metadata})
```

## Trace Contract

When enabled (`trace_chains`, `trace_llm`, `trace_tools`), the handler records traces with:

- `decision="chain.run"` for chains
- `decision="llm.run"` for LLM runs
- `decision="tool.run"` for tool runs
- `decision="chain.error"` for chain failures

Metadata includes:
- `run_id`
- `parent_run_id`
- `name`
- `duration_ms`
- Optional: `error`, `exception`

## Cleanup + Root Transaction ID

`LangChainCallbackHandler` tracks run state per root run id and clears only the related
run-to-context mappings after finalize or rollback. If you need to inspect the transaction
after callbacks complete, use `handler.root_tx_id` (last root) or `handler.get_root_tx_id(run_id)`
to fetch it from storage.

## Prompt Injection

Use `prepare_prompt` to apply the adapter pipeline before sending prompts:

```python
prompt = adapter.prepare_prompt(base_prompt, ctx)
```

You can register memory/skill/trace injection hooks on `adapter.pipeline`.

## Optional Dependency

Install LangChain support with:

```bash
pip install "agent-artifacts[langchain]"
```
