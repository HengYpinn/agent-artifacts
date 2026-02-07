import importlib


def test_benchmark_harness_outputs():
    harness = importlib.import_module("benchmarks.harness")
    payload = harness.run_benchmarks()

    assert "hallucination" in payload
    retention = payload["hallucination"]["hallucination_retention_rate"]
    assert 0.0 <= retention["agent-artifacts"] <= 1.0
    assert 0.0 <= retention["baseline"] <= 1.0
    summary = payload["summary"]
    assert "hallucination_retention_agent_artifacts" in summary
    assert "hallucination_reduction" in summary
