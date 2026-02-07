import argparse
import json
import sys
import urllib.error
import urllib.request


def post_json(url: str, payload: dict, timeout: float = 10.0):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status == 202:
                return None
            body = response.read()
            if not body:
                return None
            return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8") if exc.fp else ""
        raise RuntimeError(f"HTTP {exc.code}: {body or exc.reason}") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description="Call Agent Artifacts MCP over HTTP.")
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8001/mcp",
        help="MCP HTTP endpoint (default: http://127.0.0.1:8001/mcp)",
    )
    parser.add_argument(
        "--protocol",
        default="2025-06-18",
        help="MCP protocol version to negotiate",
    )
    args = parser.parse_args()

    request_id = 1
    init_resp = post_json(
        args.url,
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "initialize",
            "params": {
                "protocolVersion": args.protocol,
                "clientInfo": {"name": "agent-artifacts-http-demo", "version": "0.1.0"},
            },
        },
    )
    if not init_resp or "error" in init_resp:
        print("Initialize failed:", json.dumps(init_resp, indent=2))
        return 1
    print("Initialized:", init_resp["result"].get("protocolVersion"))

    post_json(args.url, {"jsonrpc": "2.0", "method": "notifications/initialized"})

    request_id += 1
    tools_resp = post_json(
        args.url, {"jsonrpc": "2.0", "id": request_id, "method": "tools/list"}
    )
    if not tools_resp or "error" in tools_resp:
        print("tools/list failed:", json.dumps(tools_resp, indent=2))
        return 1

    tools = tools_resp["result"].get("tools", [])
    tool_names = [tool.get("name") for tool in tools if tool.get("name")]
    print("Tools:", ", ".join(tool_names))

    if "skills.list" in tool_names:
        request_id += 1
        try:
            call_resp = post_json(
                args.url,
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": "tools/call",
                    "params": {"name": "skills.list", "arguments": {"limit": 3}},
                },
            )
            print("skills.list result:", json.dumps(call_resp, indent=2))
        except RuntimeError as exc:
            print("skills.list call failed:", exc)

    request_id += 1
    prompts_resp = post_json(
        args.url, {"jsonrpc": "2.0", "id": request_id, "method": "prompts/list"}
    )
    if prompts_resp and "error" not in prompts_resp:
        prompts = prompts_resp["result"].get("prompts", [])
        prompt_names = [prompt.get("name") for prompt in prompts if prompt.get("name")]
        print("Prompts:", ", ".join(prompt_names) or "(none)")
        if prompt_names:
            request_id += 1
            prompt_resp = post_json(
                args.url,
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": "prompts/get",
                    "params": {"name": prompt_names[0], "arguments": {}},
                },
            )
            print("prompts/get result:", json.dumps(prompt_resp, indent=2))
    else:
        print("prompts/list failed:", json.dumps(prompts_resp, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
