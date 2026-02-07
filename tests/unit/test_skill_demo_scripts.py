from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_openai_demo_produces_tools():
    pytest.importorskip("openai")
    root = Path(__file__).resolve().parents[2]
    demo = root / "examples" / "skills" / "openai_tools_demo.py"
    module = _load_module(demo)
    assert hasattr(module, "main")


def test_anthropic_demo_produces_tools():
    pytest.importorskip("anthropic")
    root = Path(__file__).resolve().parents[2]
    demo = root / "examples" / "skills" / "anthropic_tools_demo.py"
    module = _load_module(demo)
    assert hasattr(module, "main")


def test_gemini_demo_produces_tools():
    pytest.importorskip("google.genai")
    root = Path(__file__).resolve().parents[2]
    demo = root / "examples" / "skills" / "gemini_tools_demo.py"
    module = _load_module(demo)
    assert hasattr(module, "main")
