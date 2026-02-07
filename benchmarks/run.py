from __future__ import annotations

import argparse

from .harness import BenchmarkConfig, HallucinationConfig, dump_json, run_benchmarks


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Agent Artifacts benchmark harness")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs", type=int, default=3)

    parser.add_argument("--entries", type=int, default=200)
    parser.add_argument("--keys", type=int, default=15)
    parser.add_argument("--hallucination-rate", type=float, default=0.25)
    parser.add_argument("--confidence-threshold", type=float, default=0.8)

    parser.add_argument("--output", help="Write JSON output to file")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    config = BenchmarkConfig(
        seed=args.seed,
        runs=args.runs,
        hallucination=HallucinationConfig(
            entries=args.entries,
            keys=args.keys,
            hallucination_rate=args.hallucination_rate,
            confidence_threshold=args.confidence_threshold,
        ),
    )

    payload = run_benchmarks(config)
    dump_json(payload, args.output)

    summary = payload["summary"]
    print("Hallucination retention (agent-artifacts):", summary["hallucination_retention_agent_artifacts"])
    print("Hallucination reduction:", summary["hallucination_reduction"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
