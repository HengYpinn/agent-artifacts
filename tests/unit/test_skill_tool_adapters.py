from agent_artifacts.skills.tool_adapters import (
    to_anthropic_tools,
    to_gemini_function_declarations,
    to_gemini_tools,
    to_openai_tools,
    to_provider_tools,
)


def _definitions():
    return [
        {
            "name": "skill_echo",
            "description": "Echo text",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
            },
        }
    ]


def test_to_openai_tools():
    tools = to_openai_tools(_definitions())
    assert tools[0]["type"] == "function"
    assert tools[0]["name"] == "skill_echo"
    assert "parameters" in tools[0]


def test_to_openai_tools_chat_completions():
    tools = to_openai_tools(_definitions(), style="chat_completions")
    assert tools[0]["type"] == "function"
    assert tools[0]["function"]["name"] == "skill_echo"
    assert "parameters" in tools[0]["function"]


def test_to_anthropic_tools():
    tools = to_anthropic_tools(_definitions())
    assert tools[0]["name"] == "skill_echo"
    assert "input_schema" in tools[0]


def test_to_gemini_tools():
    tools = to_gemini_tools(_definitions())
    assert "function_declarations" in tools[0]
    assert tools[0]["function_declarations"][0]["name"] == "skill_echo"


def test_to_gemini_function_declarations():
    declarations = to_gemini_function_declarations(_definitions())
    assert declarations[0]["name"] == "skill_echo"


def test_to_provider_tools():
    assert to_provider_tools("openai", _definitions())
    assert to_provider_tools("anthropic", _definitions())
    assert to_provider_tools("gemini", _definitions())
