# Tool Integrations

This guide shows how to expose skills as provider-specific tool definitions and how to
execute tool calls through the Agent Artifacts runtime.

## Build tool definitions from skills

```python
from agent_artifacts.skills import SkillQueryConfig, SkillToolConfig, SkillToolRegistry

registry = SkillToolRegistry.from_storage(
    storage,
    query=SkillQueryConfig(tags=["stable"]),
    config=SkillToolConfig(name_strategy="name_version"),
)

tool_defs = registry.definitions()
```

## Provider adapters

```python
from agent_artifacts.skills import to_anthropic_tools, to_gemini_tools, to_openai_tools

openai_tools = to_openai_tools(tool_defs)  # OpenAI Responses API schema
openai_chat_tools = to_openai_tools(tool_defs, style="chat_completions")
anthropic_tools = to_anthropic_tools(tool_defs)
gemini_tools = to_gemini_tools(tool_defs)  # tools=[{"function_declarations":[...]}]
```

## Execute a tool call

```python
from agent_artifacts.skills import execute_tool_call

# tool_name and tool_arguments come from your model's tool call
result = execute_tool_call(storage, tool_name, tool_arguments, registry=registry)
print(result.to_dict())
```

## Trace metadata (tool calls)

When a skill is executed via tool calls, the result metadata includes standardized fields:

- `tool_name`
- `skill_ref`
- `status`
- `inputs_hash` (sha256 of canonical JSON inputs)
- `duration_ms`
- `attempt` / `max_attempts`
- `idempotency_key` (optional, if provided in `SkillRunConfig`)
- Optional previews: `inputs_preview`, `output_preview` (configurable)

## Retries and timeouts

Use `SkillRunConfig` to apply retries or timeouts during execution:

```python
from agent_artifacts.skills import SkillRunConfig, execute_tool_call

run_config = SkillRunConfig(
    max_attempts=3,
    retry_on=["timeout", "failure"],
    backoff_ms=[250, 500],
    total_timeout_s=60,
    step_timeout_s=10,
    idempotency_key="deploy-2026-01-27-001",
)

result = execute_tool_call(
    storage,
    tool_name,
    tool_arguments,
    registry=registry,
    run_config=run_config,
)
```

CLI example:

```bash
agent-artifacts run deploy_fastapi@1.0.0 --inputs "{\"repo_path\": \".\", \"retries\": 1}" --max-attempts 3 --retry-on timeout,failure --backoff-ms 250,500 --total-timeout-s 60 --step-timeout-s 10 --idempotency-key deploy-2026-01-27-001 --trace-inputs-preview --trace-output-preview --trace-preview-max-chars 120
```

## Timeouts + retries FAQ

**What happens on a step timeout?**  
The workflow returns `status="timeout"` and sets `metadata.timeout=true`. The failed step
is recorded as `failed_step`/`failed_command`. Retries occur only if `"timeout"` is in
`retry_on`.

**What happens on total timeout?**  
The workflow returns `status="timeout"` and sets `metadata.timeout=true` once the total
budget is exceeded (even if a step would otherwise succeed).

**What counts as a retry?**  
Each failed or timed-out run increments `attempt` until `max_attempts` is reached. The
final attempt number is recorded in trace metadata along with `max_attempts`.

**What happens if `retry_on` is empty?**  
Only the first attempt runs. No retries are performed.

**Should I retry non-idempotent tools?**  
Avoid retries for non-idempotent actions (e.g., deploy, payments). If you need retries,
add an idempotency key in the tool inputs and ensure the skill honors it.

## Trace preview config (env + config file)

Config file (`~/.agent-artifacts/agent-artifacts.yaml`):

```yaml
tools:
  trace:
    inputs_preview: true
    output_preview: false
    preview_max_chars: 120
```

Env vars:

```
AGENT_ARTIFACTS_TOOLS_TRACE_INPUTS_PREVIEW=1
AGENT_ARTIFACTS_TOOLS_TRACE_OUTPUT_PREVIEW=0
AGENT_ARTIFACTS_TOOLS_TRACE_PREVIEW_MAX_CHARS=120
```

## Automatic selection + execution (minimal wiring)

```python
from agent_artifacts.skills import auto_execute_with_model

def model_call(request: str, tools):
    # Replace with your provider SDK call; return the raw response dict.
    return {
        "output": [
            {"type": "function_call", "name": "skill_echo", "arguments": {"text": "hi"}}
        ]
    }

results = auto_execute_with_model(
    storage,
    registry,
    request="Use the echo skill.",
    provider="openai",
    model_call=model_call,
)
print(results[0].to_dict())
```

## SDK call examples

```python
# OpenAI (Responses API)
from openai import OpenAI
from agent_artifacts.skills import to_openai_tools

client = OpenAI()
openai_tools = to_openai_tools(tool_defs)
response = client.responses.create(
    model="YOUR_MODEL",
    input="Use the deploy skill.",
    tools=openai_tools,
)
```

```python
# OpenAI (Chat Completions API)
openai_chat_tools = to_openai_tools(tool_defs, style="chat_completions")
response = client.chat.completions.create(
    model="YOUR_MODEL",
    messages=[{"role": "user", "content": "Use the deploy skill."}],
    tools=openai_chat_tools,
)
```

```python
# Anthropic (Claude)
import anthropic
from agent_artifacts.skills import to_anthropic_tools

client = anthropic.Anthropic()
anthropic_tools = to_anthropic_tools(tool_defs)
response = client.messages.create(
    model="YOUR_MODEL",
    max_tokens=1024,
    messages=[{"role": "user", "content": "Use the deploy skill."}],
    tools=anthropic_tools,
)
```

```python
# Gemini (google-genai)
from google import genai
from google.genai import types
from agent_artifacts.skills import to_gemini_tools

client = genai.Client()
gemini_tools = to_gemini_tools(tool_defs)
response = client.models.generate_content(
    model="YOUR_MODEL",
    contents="Use the deploy skill.",
    config=types.GenerateContentConfig(tools=gemini_tools),
)
```

## Provider example scripts

Each demo prints provider tool schemas and can optionally execute a live call by setting
`AGENT_ARTIFACTS_RUN_LLM=1`.

- [OpenAI tools demo](../examples/skills/openai_tools_demo.py)
- [Anthropic tools demo](../examples/skills/anthropic_tools_demo.py)
- [Gemini tools demo](../examples/skills/gemini_tools_demo.py)
