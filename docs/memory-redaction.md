# Memory Redaction Policies

Redaction policies define field-level rules for partial masking, hashing, or replacement.
They are expressed as JSON or YAML and can be applied via the CLI or storage service.

## Policy Schema

```yaml
version: "1.0"
defaults:
  action: replace
  replacement: "[REDACTED]"
rules:
  - name: mask_email
    key: user.contact.email
    paths: [""]           # empty path means the full value
    patterns: ["email"]
    action: mask
    config:
      keep_last: 4
      mask_char: "*"
  - name: hash_phone
    key: user.contact.profile
    paths: ["phone"]
    patterns: ["phone"]
    action: hash
```

## Paths

- Use dot paths for nested objects (`profile.email`)
- Use indices for lists (`phones[0]`)
- Use `""` or `.` to target the full value

## Actions

- `replace` (default): replace with `replacement`
- `mask`: mask characters with `keep_first`, `keep_last`, `mask_char`
- `keep_first` / `keep_last`: keep part of the value, mask the rest
- `truncate`: keep `length` and add `suffix`
- `hash`: SHA-256 hash of the value
- `drop`: remove the field (dict) or set list item to `null`
- `tokenize`: requires a custom tokenization hook (API only)

## CLI Usage

```bash
agent-artifacts memory redact --policy ./policies/redact.yaml --reason "PII policy" --dry-run --format json
agent-artifacts memory redact --policy ./policies/redact.yaml --reason "PII policy"
```

## Service Usage

`POST /memory/redact/policy` with body:

```json
{
  "policy": { "...": "..." },
  "reason": "PII policy",
  "actor": "admin",
  "dry_run": true
}
```
