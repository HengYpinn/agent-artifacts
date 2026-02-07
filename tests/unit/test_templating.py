import pytest

from agent_artifacts.skills import render_template


def test_jinja_template_renders():
    assert render_template("Hello {{ name }}", {"name": "Ada"}) == "Hello Ada"


def test_legacy_template_renders():
    assert render_template("Hello {name}", {"name": "Ada"}) == "Hello Ada"


def test_legacy_template_rejects_unsafe_field():
    with pytest.raises(ValueError):
        render_template("Hello {name.__class__}", {"name": "Ada"})


def test_template_requires_inputs_when_placeholders_present():
    with pytest.raises(ValueError):
        render_template("Hello {name}", {})
    with pytest.raises(ValueError):
        render_template("Hello {{ name }}", {})
