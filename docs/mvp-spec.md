# Agent Artifacts MVP Spec (v0.1)

## Goals
- Provide transactional memory writes with commit/rollback.
- Package procedural memory as skills.
- Record decision traces for audit/debug.

## Transaction Lifecycle
State model: OPEN -> VALIDATED -> COMMITTED | ROLLED_BACK.

Operations:
- begin_transaction(actor, reason, metadata) -> tx_id
- stage_memory(tx_id, memory_entry)
- commit_transaction(tx_id, validation)
- rollback_transaction(tx_id, reason)

Update strategy (optional):
- commit_transaction(..., supersede=true) marks prior entries with the same key/type as superseded.

MemoryEntry fields:
- key: string
- value: string | number | bool | object
- type: episodic | semantic | preference | procedural | decision_trace
- source: string
- confidence: float (0..1)
- created_at: ISO-8601
- metadata: map

Validation fields:
- status: approved | rejected | needs_review
- confidence: float (0..1)
- evidence: string
- validator: string

## Skill Artifact Schema
Required:
- kind: "Skill"
- name: string
- version: semver
- type: workflow | prompt

Optional:
- description: string
- tags: [string]
- inputs: map (simple type shorthand) or JSON Schema object
- outputs: map (simple type shorthand) or JSON Schema object
- steps: list (workflow only)
  - run: string (shell command)
  - note: string
- constraints: [string]
- success: { condition: string }
- fallback: [steps]
- content: string (prompt only)
- source: { path: string, checksum: string }

Success condition evaluation (CLI):
- Evaluated after workflow steps using a restricted expression evaluator.
- Allowed variables: `last_exit_code` (int), `steps_run` (int).
- Allowed operators: boolean (`and`, `or`, `not`), comparisons, arithmetic.
- Unknown names or invalid syntax cause the run to fail.
- If the condition is false, the run is treated as failure and fallback may execute.

Input/output schema behavior:
- Simple type shorthand values (`string`, `number`, `integer`, `boolean`, `object`, `array`) are
  expanded into a JSON Schema object with those properties marked as required.
- Full JSON Schema objects are accepted as-is (must validate as a Draft 2020-12 schema).
- `agent-artifacts run` validates inputs against the skill's `inputs` schema before execution.

Prompt skill files:
- Markdown skills may include YAML frontmatter to supply metadata (`name`, `version`, `tags`,
  `inputs`, `outputs`). Frontmatter is optional; CLI args can still override fields.

Templating:
- Workflow `run` commands and prompt `content` support Jinja2 (`{{ var }}`).
- Legacy `{var}` placeholders are supported with strict field validation.
- Missing inputs cause template rendering to fail fast.

## Decision Trace Schema
Fields:
- trace_id: string
- timestamp: ISO-8601
- decision: string
- skill_ref: string (name@version)
- reason: string
- confidence: float (0..1)
- result: success | failure | skipped
- metadata: map
- tx_id: string | null

## Storage Interface
Minimum operations:
- initialize()
- upsert_skill(skill)
- list_skills(filters)
- get_skill(name, version)
- begin_transaction(actor, reason, metadata) -> tx_id
- stage_memory(tx_id, entry)
- list_staged_memory(tx_id, filters)
- commit_transaction(tx_id, validation)
- rollback_transaction(tx_id, reason)
- record_trace(trace)
- list_traces(filters)
  - filters: tx_id, decision, skill_ref, result, created_after, created_before, correlation_id

Plugin registry:
- Storage backends can be registered via Python entry points
  group: `agent_artifacts.storage_backends`.

Memory query filters:
- `list_memory` supports key, entry_type, source, created_after, created_before,
  min_confidence, max_confidence, and limit.
- `list_staged_memory` supports key, entry_type, source, min_confidence, max_confidence, and limit.

## CLI Contract
- agent-artifacts import <path> [--backend NAME] [--backend-config JSON] [--db PATH]
  [--name NAME] [--version VER] [--type workflow|prompt]
- agent-artifacts list [--backend NAME] [--backend-config JSON] [--db PATH] [--format table|json]
- agent-artifacts run <skill_ref> [--backend NAME] [--backend-config JSON] [--db PATH]
  [--inputs JSON] [--reason TEXT] [--dry-run]
- agent-artifacts tx staged <tx_id> [--key KEY] [--type TYPE] [--source SOURCE]
  [--min-confidence FLOAT] [--max-confidence FLOAT] [--limit N] [--format table|json]

Behavior:
- import stores a skill artifact.
- list prints skills.
- run executes workflow steps or renders a prompt.
- run always records a decision trace.
- run validates inputs against the skill's input schema (if provided).

Exit codes:
- 0: success
- 1: invalid input
- 2: storage error
- 3: execution error
