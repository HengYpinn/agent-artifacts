import warnings

from agent_artifacts.memory import configure_memory_type_registry, get_memory_type_registry


def test_memory_type_registry_warn_mode():
    registry = configure_memory_type_registry(mode="warn", types=["semantic"])
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        registry.validate("semantic")
        registry.validate("custom.example")
        registry.validate("unknown_type")
        assert any("unknown_type" in str(item.message) for item in captured)


def test_memory_type_registry_strict_mode():
    registry = configure_memory_type_registry(mode="strict", types=["semantic"])
    registry.validate("semantic")
    registry.validate("custom.sample")
    try:
        registry.validate("unknown_type")
    except ValueError as exc:
        assert "unknown_type" in str(exc)
    else:
        raise AssertionError("Expected strict mode to raise on unknown type.")


def test_memory_type_registry_reset():
    configure_memory_type_registry(mode="off")
    registry = get_memory_type_registry()
    registry.validate("any_type")
