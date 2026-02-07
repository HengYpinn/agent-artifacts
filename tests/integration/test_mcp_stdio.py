import json
import subprocess
import sys
import threading
from pathlib import Path

from agent_artifacts.mcp.server import (
    DEFAULT_PROTOCOL_VERSION,
    JSONRPC_INVALID_REQUEST,
    JSONRPC_RESOURCE_NOT_FOUND,
)
from agent_artifacts.skills import SkillArtifact
from agent_artifacts.storage.sqlite import SQLiteStorage


def _readline_with_timeout(stream, timeout: float = 3.0) -> str:
    line: list[str] = []

    def _reader() -> None:
        value = stream.readline()
        line.append(value)

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError("Timed out waiting for MCP response.")
    return line[0]


def _send_request(
    proc: subprocess.Popen[str], payload: dict, *, timeout: float = 3.0
) -> tuple[dict, list[dict]]:
    assert proc.stdin is not None
    assert proc.stdout is not None
    proc.stdin.write(json.dumps(payload) + "\n")
    proc.stdin.flush()
    notifications: list[dict] = []
    while True:
        line = _readline_with_timeout(proc.stdout, timeout=timeout)
        if not line:
            raise AssertionError("No response from MCP server.")
        message = json.loads(line)
        if message.get("id") == payload.get("id"):
            return message, notifications
        if isinstance(message.get("method"), str) and message["method"].startswith("notifications/"):
            notifications.append(message)
            continue


def _send_notification(proc: subprocess.Popen[str], payload: dict) -> None:
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(payload) + "\n")
    proc.stdin.flush()


def _start_server(db_path: Path) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "agent_artifacts.mcp.server",
            "--backend",
            "sqlite",
            "--db",
            str(db_path),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )


def test_mcp_stdio_end_to_end(tmp_path: Path) -> None:
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()
    storage.upsert_skill(
        SkillArtifact(
            name="summarize",
            version="1.0.0",
            type="prompt",
            kind="Skill",
            spec={
                "kind": "Skill",
                "name": "summarize",
                "version": "1.0.0",
                "type": "prompt",
                "description": "Summarize text.",
                "inputs": {"text": "string"},
                "content": "Summarize: {{ text }}",
            },
        )
    )

    proc = _start_server(db_path)
    try:
        response, _ = _send_request(
            proc,
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert response["error"]["code"] == JSONRPC_INVALID_REQUEST

        init, _ = _send_request(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "initialize",
                "params": {"protocolVersion": DEFAULT_PROTOCOL_VERSION},
            },
        )
        assert init["result"]["protocolVersion"] == DEFAULT_PROTOCOL_VERSION

        _send_notification(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})

        tools, _ = _send_request(
            proc,
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        )
        tool_names = {tool["name"] for tool in tools["result"]["tools"]}
        assert "skills.list" in tool_names

        prompts, _ = _send_request(
            proc,
            {"jsonrpc": "2.0", "id": 4, "method": "prompts/list"},
        )
        prompt_names = {prompt["name"] for prompt in prompts["result"]["prompts"]}
        assert "summarize" in prompt_names

        prompt, _ = _send_request(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "prompts/get",
                "params": {"name": "summarize", "arguments": {"text": "hello"}},
            },
        )
        assert "Summarize: hello" in prompt["result"]["messages"][0]["content"]

        executed, _ = _send_request(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "skills.execute",
                    "arguments": {"ref": "summarize@1.0.0", "inputs": {"text": "hello"}},
                },
            },
        )
        structured = executed["result"]["structuredContent"]
        assert structured["status"] == "success"

        templates, _ = _send_request(
            proc,
            {"jsonrpc": "2.0", "id": 7, "method": "resources/templates/list"},
        )
        assert templates["result"]["resourceTemplates"]

        subscribe, _ = _send_request(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "resources/subscribe",
                "params": {"uri": "agent-artifacts://skills?limit=1"},
            },
        )
        assert subscribe["result"] == {}

        subscribe_traces, _ = _send_request(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "resources/subscribe",
                "params": {"uri": "agent-artifacts://traces"},
            },
        )
        assert subscribe_traces["result"] == {}

        missing, _ = _send_request(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "resources/read",
                "params": {"uri": "agent-artifacts://missing"},
            },
        )
        assert missing["error"]["code"] == JSONRPC_RESOURCE_NOT_FOUND

        trace, notifications = _send_request(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {
                    "name": "trace.log",
                    "arguments": {
                        "decision": "test",
                        "reason": "integration",
                        "confidence": 1.0,
                        "result": "success",
                    },
                },
            },
        )
        assert trace["result"]["structuredContent"]["trace_id"]
        assert any(
            note.get("method") == "notifications/resources/updated" for note in notifications
        )
    finally:
        proc.kill()
        proc.wait(timeout=5)
