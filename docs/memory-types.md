# Memory Type Registry

Agent Artifacts ships a configurable memory type registry. The five canonical types are:

- `episodic`
- `semantic`
- `preference`
- `procedural`
- `decision_trace`

By default enforcement is off, which keeps behavior backward-compatible. You can enable
validation in `warn` or `strict` mode and extend types using custom prefixes.

## Environment

Set a default mode for all processes:

```bash
set AGENT_ARTIFACTS_MEMORY_TYPE_MODE=warn
```

## Config File

Create `~/.agent-artifacts/agent-artifacts.yaml` (or set `AGENT_ARTIFACTS_CONFIG`):

```yaml
memory_types:
  mode: warn
  types: ["semantic", "preference"]
  custom_prefixes: ["custom.", "org."]
```

## Python API

```python
from agent_artifacts.memory import configure_memory_type_registry, register_memory_types

configure_memory_type_registry(mode="warn")
register_memory_types("custom.domain_fact")
```

## CLI

```bash
agent-artifacts memory types --format json
agent-artifacts memory types --mode warn
agent-artifacts memory types --add-types "[\"custom.domain_fact\"]"
agent-artifacts memory types --set-types "[\"semantic\",\"preference\"]" --mode strict
```

## Service

```bash
curl http://localhost:8000/memory/types

curl -X POST http://localhost:8000/memory/types ^
  -H "Content-Type: application/json" ^
  -d "{\"mode\":\"warn\",\"add_types\":[\"custom.domain_fact\"]}"
```

Notes:
- `types` replaces the allowed list (canonical defaults are not added automatically).
- `add_types` appends to the existing list.
- `custom_prefixes` can be set to allow namespaces like `org.*` or `custom.*`.
