# LangGraph + Agent Artifacts Starter App

This starter app shows a minimal LangGraph graph wired to Agent Artifacts transactional memory,
skill artifacts, and decision traces.

## Run

```bash
pip install -e ".[langgraph]"
python examples/langgraph/starter_app/app.py --input "Deploy with docker compose."
```

By default it writes a local SQLite DB next to the script. Override with `--db` or `AGENT_ARTIFACTS_DB`.

## What it does

- Publishes a prompt skill from `skills/confirm_deploy.yaml`
- Stages a memory entry for the user deploy preference
- Validates and commits (or rolls back) the transaction
- Renders the prompt skill and records decision traces
