from agent_artifacts.skills.auto import (
    extract_anthropic_tool_calls,
    extract_gemini_tool_calls,
    extract_openai_tool_calls,
)


def test_extract_openai_tool_calls_responses():
    response = {
        "output": [
            {"type": "function_call", "name": "skill_echo", "arguments": "{}"}
        ]
    }
    calls = extract_openai_tool_calls(response)
    assert calls and calls[0].name == "skill_echo"


def test_extract_openai_tool_calls_chat():
    response = {
        "choices": [
            {
                "message": {
                    "tool_calls": [
                        {"function": {"name": "skill_echo", "arguments": "{}"}}
                    ]
                }
            }
        ]
    }
    calls = extract_openai_tool_calls(response)
    assert calls and calls[0].name == "skill_echo"


def test_extract_anthropic_tool_calls():
    response = {
        "content": [
            {"type": "tool_use", "name": "skill_echo", "input": {"text": "hi"}}
        ]
    }
    calls = extract_anthropic_tool_calls(response)
    assert calls and calls[0].name == "skill_echo"


def test_extract_gemini_tool_calls():
    response = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"function_call": {"name": "skill_echo", "args": {"text": "hi"}}}
                    ]
                }
            }
        ]
    }
    calls = extract_gemini_tool_calls(response)
    assert calls and calls[0].name == "skill_echo"
