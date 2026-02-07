# Contributing

Thanks for considering a contribution! Agent Artifacts is modular, so you can help in the area that
matches your interests: memory, skills, traces, adapters, docs, or benchmarks.

## Quick Start

```bash
pip install -e .
python -m pytest -q
```

Optional extras (if you plan to touch adapters or services):

```bash
pip install -e ".[langgraph,langchain,postgres,service]"
```

## Where We Need Help (Open Tasks)

### Adapters
- ReMe adapter
- memU adapter
- MemGPT/LeTTA adapter
- Versioned adapter compatibility notes + deprecation policy
- Adapter conformance tests in CI

### Benchmarks & Eval
- Memory pollution benchmark (hallucination retention tests)
- Trace replay regression tests
- Skill reuse benchmark (overhead + latency)

### Storage & Infra
- Additional backends (Redis/Qdrant/S3)
- Adapter test fixtures and CI coverage

### Docs & Examples
- More MCP client guides
- Real-world workflows and prompt-skill examples
- Integration playbooks

## PR Guidelines

- Keep changes focused and include tests when possible.
- Update docs when behavior or usage changes.
- If you add a new adapter, include a minimal example and a basic test.

## Questions

Open an issue or start a discussion if you are unsure where to begin.
