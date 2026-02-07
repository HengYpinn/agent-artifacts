# Memory Consumption Pipeline

Agent Artifacts exposes a memory consumption pipeline that retrieves committed memory,
resolves conflicts, budgets tokens, and injects a structured memory section into prompts.

## Components

- `MemoryQueryConfig`: retrieval filters (key/type/time/confidence)
- `MemoryInjectionConfig`: formatting + token budgeting
- `MemoryInjectionHook`: `AdapterHooks` implementation for `AdapterPipeline.before_prompt`

## Example

```python
from agent_artifacts.adapters.langgraph import LangGraphAdapter
from agent_artifacts.memory import (
    MemoryInjectionHook,
    MemoryInjectionConfig,
    MemoryQueryConfig,
)

adapter = LangGraphAdapter(storage)
adapter.pipeline.register(
    MemoryInjectionHook(
        query=MemoryQueryConfig(keys=["user.preference.deploy_mode"], limit=10),
        config=MemoryInjectionConfig(max_tokens=120, max_entries=3),
    )
)

prompt = adapter.prepare_prompt(base_prompt, ctx)
```

## Conflict Resolution

The hook uses `resolve_conflicts` under the hood. Configure the strategy with
`conflict_strategy` (`latest`, `highest_confidence`, or `reject`).

## Token Budgeting

Token estimates are based on character count (`chars_per_token`, default 4).
The memory section is truncated to `max_tokens` and `max_entries`.

Note: injection always adds tokens relative to a base prompt. The budgeting and
summary/ref modes are intended to *cap overhead* and reduce tokens compared to
inlining full histories or skill specs, not to guarantee net token savings.
Token estimates are heuristic and may differ from provider tokenizers.

## Global Injection Budget

`AdapterPipeline` enforces a combined injection budget across all hooks via
`max_injected_tokens` (default 1000). Set `max_injected_tokens=None` when
constructing the pipeline to disable the global cap.

## Skill + Trace Injection

You can attach additional hooks to inject skill references or recent traces:

```python
from agent_artifacts.skills import SkillInjectionHook, SkillInjectionConfig, SkillQueryConfig
from agent_artifacts.audit import TraceInjectionHook, TraceInjectionConfig, TraceQueryConfig

adapter.pipeline.register(
    SkillInjectionHook(
        query=SkillQueryConfig(tags=["stable"], limit=5),
        config=SkillInjectionConfig(max_tokens=200, mode="summary"),
    )
)
adapter.pipeline.register(
    TraceInjectionHook(
        query=TraceQueryConfig(decisions=["execute_skill"], limit=5),
        config=TraceInjectionConfig(max_tokens=120),
    )
)
```

Skill resolution modes:

- `mode="ref"`: emit only `skill@version` references
- `mode="summary"`: emit references plus brief metadata (default)
- `mode="full"`: emit full skill specs
- `mode="adaptive"`: choose full/summary/ref per skill based on remaining token budget

Optional summary fields:

- `include_inputs=True`: include input field names
- `include_outputs=True`: include output field names
- `include_steps=True`: include workflow step summaries
- `io_schema_mode="schema"`: include compact input/output schema in JSON summaries
