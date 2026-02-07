from agent_artifacts.adapters.sdk import AdapterContext, AdapterPipeline
from agent_artifacts.memory import MemoryEntry
from agent_artifacts.storage.sqlite import SQLiteStorage


class SampleHook:
    def __init__(self) -> None:
        self.events = []

    def on_write(self, entries, context) -> None:
        self.events.append(("on_write", len(list(entries))))

    def before_prompt(self, prompt, context) -> str:
        self.events.append(("before_prompt", prompt))
        return f"{prompt}!"

    def after_action(self, action, result, context) -> None:
        self.events.append(("after_action", action))


def test_adapter_pipeline_hooks(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    hook = SampleHook()
    pipeline = AdapterPipeline([hook])
    context = AdapterContext(storage=storage, tx_id="tx-1", actor="tester")

    entry = MemoryEntry.new(
        key="user.preference.tone",
        value="formal",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    pipeline.on_write([entry], context)
    prompt = pipeline.before_prompt("hello", context)
    pipeline.after_action("execute_skill", {"result": "ok"}, context)

    assert prompt == "hello!"
    assert ("on_write", 1) in hook.events
    assert ("before_prompt", "hello") in hook.events
    assert ("after_action", "execute_skill") in hook.events


def test_adapter_pipeline_prompt_budget_trims_injection(tmp_path):
    db_path = tmp_path / "agent-artifacts.db"
    storage = SQLiteStorage(db_path)
    storage.initialize()

    class SuffixHook:
        def before_prompt(self, prompt, context) -> str:
            return f"{prompt} " + ("x" * 20)

    pipeline = AdapterPipeline([SuffixHook()], max_injected_tokens=2, chars_per_token=4)
    context = AdapterContext(storage=storage, tx_id="tx-2", actor="tester")

    prompt = pipeline.before_prompt("hello", context)
    assert prompt == "hello " + ("x" * 7)
