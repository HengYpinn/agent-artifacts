import pytest

from agent_artifacts.mcp.server import DEFAULT_PROTOCOL_VERSION
from agent_artifacts.storage.sqlite import SQLiteStorage


def test_mcp_http_basic_flow(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from agent_artifacts.mcp.http import create_app

    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()
    app = create_app(
        storage,
        enable_sse=False,
        enable_legacy_sse=False,
        allowed_origins=["*"],
    )
    client = TestClient(app)

    init = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": DEFAULT_PROTOCOL_VERSION},
        },
    )
    assert init.status_code == 200
    assert init.json()["result"]["protocolVersion"] == DEFAULT_PROTOCOL_VERSION

    notified = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    assert notified.status_code == 202

    tools = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    assert tools.status_code == 200
    assert tools.json()["result"]["tools"]


def test_mcp_http_origin_allowlist(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from agent_artifacts.mcp.http import create_app

    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()
    app = create_app(
        storage,
        enable_sse=False,
        enable_legacy_sse=False,
        allowed_origins=["http://localhost"],
    )
    client = TestClient(app)

    response = client.post(
        "/mcp",
        headers={"origin": "http://evil.example"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert response.status_code == 403
