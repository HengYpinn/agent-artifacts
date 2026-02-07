import json
from pathlib import Path

from agent_artifacts.mcp.server import (
    DEFAULT_PROTOCOL_VERSION,
    JSONRPC_INVALID_PARAMS,
    JSONRPC_RESOURCE_NOT_FOUND,
    MCPError,
    MCPServer,
)
from agent_artifacts.skills import SkillArtifact
from agent_artifacts.storage.sqlite import SQLiteStorage


def _tool_payload(response: dict) -> dict:
    assert response["result"]["isError"] is False
    content = response["result"]["content"][0]["text"]
    return json.loads(content)


def _tool_structured(response: dict) -> dict:
    return response["result"]["structuredContent"]


def _initialize_server(server: MCPServer, *, request_id: int = 0) -> dict:
    response = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "initialize",
            "params": {"protocolVersion": DEFAULT_PROTOCOL_VERSION},
        }
    )
    assert response is not None
    server.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"})
    return response


def _call_tool(server: MCPServer, tool_name: str, arguments: dict, *, request_id: int = 1) -> dict:
    request = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    response = server.handle_request(request)
    assert response is not None
    return response


def _call_resource(server: MCPServer, uri: str, *, request_id: int = 1) -> dict:
    request = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "resources/read",
        "params": {"uri": uri},
    }
    response = server.handle_request(request)
    assert response is not None
    return response


def _resource_payload(response: dict) -> dict:
    content = response["result"]["contents"][0]["text"]
    return json.loads(content)


def test_mcp_tools_list(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()
    server = MCPServer(storage)
    _initialize_server(server)

    response = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert response is not None
    tools = response["result"]["tools"]
    names = {tool["name"] for tool in tools}
    assert "skills.list" in names
    assert "memory.tx_begin" in names
    assert "trace.log" in names


def test_mcp_skill_execute(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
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
                "inputs": {
                    "type": "object",
                    "properties": {"text": {"type": "string", "description": "Text to summarize."}},
                    "required": ["text"],
                },
                "content": "Summarize: {{ text }}",
            },
        )
    )
    server = MCPServer(storage)
    _initialize_server(server)

    response = _call_tool(
        server,
        "skills.execute",
        {"ref": "summarize@1.0.0", "inputs": {"text": "hello"}},
    )
    payload = _tool_payload(response)
    structured = _tool_structured(response)
    assert payload["status"] == "success"
    assert "Summarize: hello" in (payload["output"] or "")
    assert "duration_ms" in payload["metadata"]
    assert structured["status"] == "success"


def test_mcp_resources_read_skills(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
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
                "inputs": {
                    "type": "object",
                    "properties": {"text": {"type": "string", "description": "Text to summarize."}},
                    "required": ["text"],
                },
                "content": "Summarize: {{ text }}",
            },
        )
    )
    server = MCPServer(storage)
    _initialize_server(server)

    response = _call_resource(server, "agent-artifacts://skills?limit=1")
    payload = _resource_payload(response)
    assert payload["skills"]


def test_mcp_memory_transaction(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()
    server = MCPServer(storage)
    _initialize_server(server)

    begin = _tool_payload(
        _call_tool(
            server,
            "memory.tx_begin",
            {"actor": "agent", "reason": "store preference"},
            request_id=1,
        )
    )
    tx_id = begin["tx_id"]

    _tool_payload(
        _call_tool(
            server,
            "memory.tx_stage",
            {
                "tx_id": tx_id,
                "entry": {
                    "key": "user.preference.mode",
                    "value": "docker",
                    "type": "preference",
                    "source": "user",
                    "confidence": 0.9,
                },
            },
            request_id=2,
        )
    )

    _tool_payload(
        _call_tool(
            server,
            "memory.tx_validate",
            {
                "tx_id": tx_id,
                "status": "approved",
                "confidence": 0.95,
                "evidence": "user confirmed",
                "validator": "human",
            },
            request_id=3,
        )
    )

    _tool_payload(
        _call_tool(
            server,
            "memory.tx_commit",
            {"tx_id": tx_id, "supersede": False},
            request_id=4,
        )
    )

    listed = _tool_payload(
        _call_tool(
            server,
            "memory.list",
            {"key": "user.preference.mode"},
            request_id=5,
        )
    )
    assert listed["entries"]


def test_mcp_prompts_list_get(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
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
                "inputs": {
                    "type": "object",
                    "properties": {"text": {"type": "string", "description": "Text to summarize."}},
                    "required": ["text"],
                },
                "content": "Summarize: {{ text }}",
            },
        )
    )
    server = MCPServer(storage)
    _initialize_server(server)

    listed = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "prompts/list"})
    assert listed is not None
    prompts = listed["result"]["prompts"]
    names = {prompt["name"] for prompt in prompts}
    assert "summarize" in names
    summarize = next(prompt for prompt in prompts if prompt["name"] == "summarize")
    assert summarize["arguments"][0]["description"] == "Text to summarize."

    fetched = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "prompts/get",
            "params": {"name": "summarize", "arguments": {"text": "hello"}},
        }
    )
    assert fetched is not None
    message = fetched["result"]["messages"][0]
    assert "Summarize: hello" in message["content"]


def test_mcp_resource_not_found(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()
    server = MCPServer(storage)
    _initialize_server(server)

    try:
        server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "resources/read",
                "params": {"uri": "agent-artifacts://missing"},
            }
        )
    except MCPError as exc:
        assert exc.code == JSONRPC_RESOURCE_NOT_FOUND
    else:
        raise AssertionError("Expected MCPError for missing resource.")


def test_mcp_logging_set_level(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()
    server = MCPServer(storage)
    _initialize_server(server)

    response = server.handle_request(
        {"jsonrpc": "2.0", "id": 1, "method": "logging/setLevel", "params": {"level": "warning"}}
    )
    assert response is not None
    assert response["result"] == {}
    assert server._log_level == "warning"

    try:
        server.handle_request(
            {"jsonrpc": "2.0", "id": 2, "method": "logging/setLevel", "params": {"level": "loud"}}
        )
    except MCPError as exc:
        assert exc.code == JSONRPC_INVALID_PARAMS
    else:
        raise AssertionError("Expected MCPError for invalid log level.")


def test_mcp_completion_complete(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "agent-artifacts.db")
    storage.initialize()
    storage.upsert_skill(
        SkillArtifact(
            name="choose",
            version="1.0.0",
            type="prompt",
            kind="Skill",
            spec={
                "kind": "Skill",
                "name": "choose",
                "version": "1.0.0",
                "type": "prompt",
                "description": "Choose an option.",
                "inputs": {
                    "type": "object",
                    "properties": {
                        "option": {
                            "type": "string",
                            "enum": ["alpha", "beta"],
                            "oneOf": [{"const": "gamma"}],
                        },
                        "start_date": {"type": "string", "format": "date"},
                    },
                    "required": ["option"],
                },
                "content": "Pick {{ option }} on {{ start_date }}",
            },
        )
    )
    server = MCPServer(storage)
    _initialize_server(server)

    response = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/prompt", "name": "choose"},
                "argument": {"name": "option", "value": "a"},
            },
        }
    )
    assert response is not None
    completion = response["result"]["completion"]
    assert completion["values"] == ["alpha"]

    prompt_names = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/prompt"},
                "argument": {"name": "name", "value": "ch"},
            },
        }
    )
    assert prompt_names is not None
    assert prompt_names["result"]["completion"]["values"] == ["choose"]

    tool_names = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/tool"},
                "argument": {"name": "name", "value": "skills."},
            },
        }
    )
    assert tool_names is not None
    assert "skills.list" in tool_names["result"]["completion"]["values"]

    date_hint = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/prompt", "name": "choose"},
                "argument": {"name": "start_date", "value": ""},
            },
        }
    )
    assert date_hint is not None
    assert "YYYY-MM-DD" in date_hint["result"]["completion"]["values"]

    resources = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/resource"},
                "argument": {"name": "uri", "value": "agent-artifacts://"},
            },
        }
    )
    assert resources is not None
    assert resources["result"]["completion"]["values"]

    storage.upsert_skill(
        SkillArtifact(
            name="deploy_fastapi",
            version="0.9.0",
            type="workflow",
            kind="Skill",
            spec={
                "kind": "Skill",
                "name": "deploy_fastapi",
                "version": "0.9.0",
                "type": "workflow",
                "tags": ["legacy"],
                "steps": [{"run": "echo ok"}],
            },
        )
    )
    storage.upsert_skill(
        SkillArtifact(
            name="deploy_fastapi",
            version="1.0.0",
            type="workflow",
            kind="Skill",
            spec={
                "kind": "Skill",
                "name": "deploy_fastapi",
                "version": "1.0.0",
                "type": "workflow",
                "tags": ["stable"],
                "steps": [{"run": "echo ok"}],
            },
        )
    )

    skill_refs = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/skill"},
                "argument": {"name": "ref", "value": "deploy_"},
            },
        }
    )
    assert skill_refs is not None
    values = skill_refs["result"]["completion"]["values"]
    assert "deploy_fastapi@1.0.0" in values
    assert "deploy_fastapi@stable" in values
    assert "deploy_fastapi@latest" in values
    assert "deploy_fastapi@0.9.0" not in values

    skill_versions = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 8,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/skill"},
                "argument": {"name": "ref", "value": "deploy_fastapi@"},
            },
        }
    )
    assert skill_versions is not None
    versions = skill_versions["result"]["completion"]["values"]
    assert "deploy_fastapi@1.0.0" in versions
    assert "deploy_fastapi@0.9.0" in versions

    limited = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "completion/complete",
            "params": {
                "ref": {"type": "ref/skill"},
                "argument": {"name": "ref", "value": "deploy_"},
                "limit": 1,
            },
        }
    )
    assert limited is not None
    assert len(limited["result"]["completion"]["values"]) == 1
