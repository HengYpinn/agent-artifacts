from agent_artifacts.memory import LLMVerifierAgent, MemoryEntry, ValidationContext


def test_llm_verifier_agent_parses_json():
    def client(prompt: str) -> str:
        return '{"status": "approved", "confidence": 0.7, "evidence": "ok"}'

    agent = LLMVerifierAgent(client)
    entry = MemoryEntry.new(
        key="user.preference.timezone",
        value="UTC",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    result = agent.verify([entry], ValidationContext(tx_id="tx-1"))

    assert result.status == "approved"
    assert result.confidence == 0.7
    assert result.evidence == "ok"


def test_llm_verifier_agent_fallback():
    def client(prompt: str) -> str:
        return "not json"

    agent = LLMVerifierAgent(client, default_status="needs_review")
    entry = MemoryEntry.new(
        key="user.preference.timezone",
        value="UTC",
        type="preference",
        source="unit test",
        confidence=0.9,
    )
    result = agent.verify([entry], ValidationContext(tx_id="tx-2"))

    assert result.status == "needs_review"
    assert result.confidence == 0.5
