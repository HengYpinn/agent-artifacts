# Storage Service

Agent Artifacts exposes a thin HTTP JSON service for skills, transactions, traces, and the audit journal.
The service is stateless and uses the configured storage backend for persistence.

## Running

```bash
pip install "agent-artifacts[postgres,service]"
agent-artifacts serve --backend postgres --backend-config "{\"dsn\": \"postgresql://user:pass@localhost:5432/agent_artifacts\"}"
```

You can also use the `agent-artifacts-service` entrypoint if you prefer a dedicated command.

## Docker Compose

```bash
# macOS/Linux
cp .env.example .env

# Windows PowerShell
Copy-Item .env.example .env

docker compose up --build
```

## Configuration

Config precedence: CLI args > env vars > config file > defaults.

Environment variables:
- `AGENT_ARTIFACTS_BACKEND`: backend name (`sqlite` or `postgres`)
- `AGENT_ARTIFACTS_BACKEND_CONFIG`: JSON config for the backend (e.g., `{"dsn":"..."}`)
- `AGENT_ARTIFACTS_DB`: SQLite path override
- `AGENT_ARTIFACTS_CONFIG`: config file path (default: `~/.agent-artifacts/agent-artifacts.yaml`)

Config file example:

```yaml
storage:
  backend: sqlite
  db: ~/.agent-artifacts/agent-artifacts.db
  backend_config: {}
```

Starter template: [config template](../configs/agent-artifacts.yaml). To inspect the resolved config (and sources), run:

```bash
agent-artifacts config show --format json
```

## Endpoints

- `GET /health`
- `POST /skills` (body: `spec` or `path`)
- `GET /skills?name=...`
- `GET /skills/{name}?version=...`
- `POST /transactions` (body: `actor`, `reason`, `metadata`, `lineage`)
- `GET /transactions/{tx_id}`
- `GET /transactions/{tx_id}/memory` (query params: `key`, `entry_type`, `source`, `min_confidence`, `max_confidence`, `limit`)
- `POST /transactions/{tx_id}/memory`
- `POST /transactions/{tx_id}/validate` (manual or `pipeline=default`)
- `POST /transactions/{tx_id}/validate` (policy: `{ "policy": { ... } }`)
- `POST /transactions/{tx_id}/approve`
- `POST /transactions/{tx_id}/reject`
- `POST /transactions/{tx_id}/commit` (optional body: `supersede: true`)

Example (supersede):

```bash
curl -X POST http://localhost:8000/transactions/<tx_id>/commit \
  -H "Content-Type: application/json" \
  -d "{\"supersede\":true}"
```
- `POST /transactions/{tx_id}/rollback`
- `POST /traces`
- `GET /traces` (query params: `limit`, `tx_id`, `decision`, `skill_ref`, `result`, `created_after`, `created_before`, `correlation_id`)
- `GET /journal`
- `GET /memory` (query params: `key`, `entry_type`, `source`, `created_after`, `created_before`, `min_confidence`, `max_confidence`, `limit`)
- `POST /memory/resolve`
- `POST /memory/pii/scan`
- `POST /memory/redact`
- `POST /memory/redact/policy`
- `POST /memory/snapshot`
- `GET /memory/types`
- `POST /memory/types`

## Example

```bash
curl -X POST http://localhost:8000/transactions \\
  -H "Content-Type: application/json" \\
  -d "{\"actor\":\"agent\",\"reason\":\"user requested deploy\"}"
```
