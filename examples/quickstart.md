# Quickstart

1) Install locally

pip install -e .

2) Import a workflow skill

agent-artifacts import examples/skills/deploy_fastapi_service.yaml

3) List skills

agent-artifacts list

4) Run a workflow skill (dry-run)

agent-artifacts run deploy_fastapi_service@1.0.0 --dry-run

5) Import a prompt skill

You can either pass metadata on the CLI:

agent-artifacts import examples/prompt_skills/api-tester.md --name api_tester --version 0.1.0

Or embed metadata in YAML frontmatter:

```markdown
---
name: api_tester
version: 0.1.0
tags: [stable]
inputs:
  base_url: string
  endpoints:
    type: array
    items:
      type: string
---
You are an API tester. Validate endpoints and return a concise report.
```

6) Run a prompt skill

agent-artifacts run api_tester@0.1.0 --inputs "{\"base_url\": \"https://api.example.com\", \"endpoints\": [\"/health\"]}"

7) Review staged memory (before commit)

agent-artifacts tx staged <tx_id> --format table
