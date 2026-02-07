# Validation Policy

Agent Artifacts validation policies let you configure rule behavior using JSON or YAML.
Policies can be used with the CLI (`agent-artifacts tx validate --policy ...`) or via the service API
(`POST /transactions/{tx_id}/validate` with a `policy` payload).

## Policy Schema

```yaml
version: "1.0"
require_human_approval: false
rules:
  - name: confidence_threshold
    enabled: true
    on_fail: reject
    config:
      threshold: 0.85
  - name: contradiction_check
    enabled: true
    on_fail: reject
  - name: staged_conflict_check
    enabled: true
    on_fail: reject
  - name: pii_check
    enabled: true
    on_fail: needs_review
    config:
      patterns: ["email", "phone", "ssn", "credit_card"]
      allowlist_keys: ["user.email"]
      allowlist_types: ["preference"]
      max_matches: 5
```

## Built-in Rules

- `confidence_threshold`: Rejects when any entry falls below `threshold`.
- `contradiction_check`: Rejects when staged memory conflicts with stored memory.
- `staged_conflict_check`: Rejects when staged entries conflict with each other for the same key.
- `pii_check`: Flags possible PII using regex patterns; defaults to email/phone/ssn/credit_card.

## Human Approval Flow

If a rule fails with `on_fail: needs_review` or `require_human_approval: true`, the pipeline
returns `status=needs_review` with metadata `approval_required=true`.
You can then approve or reject:

```bash
agent-artifacts tx approve <tx_id> --validator "alice" --evidence "reviewed"
agent-artifacts tx reject <tx_id> --validator "alice" --evidence "contains PII"
```
