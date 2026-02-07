import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import pytest

from agent_artifacts.mcp.server import DEFAULT_PROTOCOL_VERSION


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _post_json(url: str, payload: dict, *, timeout: float = 2.0) -> tuple[int, dict | None]:
    data = json.dumps(payload).encode("utf-8")
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
        return resp.getcode(), json.loads(body) if body else None


def _wait_for_server(host: str, port: int, timeout_s: float = 8.0) -> None:
    start = time.monotonic()
    while time.monotonic() - start < timeout_s:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return
        except OSError:
            time.sleep(0.2)
    raise AssertionError("MCP HTTP server did not start in time.")


def test_mcp_http_server_integration(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    pytest.importorskip("uvicorn")

    db_path = tmp_path / "agent-artifacts.db"
    port = _pick_free_port()
    host = "127.0.0.1"
    url = f"http://{host}:{port}/mcp"

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "agent_artifacts.mcp.http",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--backend",
            "sqlite",
            "--db",
            str(db_path),
            "--disable-sse",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_for_server(host, port)

        status, init = _post_json(
            url,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": DEFAULT_PROTOCOL_VERSION},
            },
        )
        assert status == 200
        assert init is not None
        assert init["result"]["protocolVersion"] == DEFAULT_PROTOCOL_VERSION

        status, _ = _post_json(
            url,
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert status == 202

        status, tools = _post_json(
            url,
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert status == 200
        assert tools is not None
        assert tools["result"]["tools"]
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
