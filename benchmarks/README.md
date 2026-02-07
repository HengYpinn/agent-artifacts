# Benchmarks

This harness provides lightweight, synthetic evidence of value for Agent Artifacts:

- Reduced hallucination retention via transactional memory + validation (simulated)

## Run

```bash
python -m benchmarks.run
```

Write JSON output:

```bash
python -m benchmarks.run --output benchmark.json
```

## Tunables

- `--entries`, `--keys`, `--hallucination-rate`, `--confidence-threshold`

## Output

The harness prints a JSON report and a short summary. The JSON includes:

- per-run hallucination retention and reduction
- aggregate summary stats

Note: The harness is synthetic and does not run a real tokenizer or model.
Treat results as illustrative only, not as production performance claims.
