from __future__ import annotations

from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional
import json
import random
import tempfile
from datetime import datetime, timezone

from agent_artifacts.api import validate_with_pipeline
from agent_artifacts.memory import MemoryEntry, ValidationPipeline
from agent_artifacts.storage.sqlite import SQLiteStorage


@dataclass
class HallucinationConfig:
    entries: int = 200
    keys: int = 15
    hallucination_rate: float = 0.25
    correct_confidence_range: tuple[float, float] = (0.85, 0.99)
    hallucination_confidence_range: tuple[float, float] = (0.1, 0.9)
    confidence_threshold: float = 0.8


@dataclass
class BenchmarkConfig:
    seed: int = 42
    runs: int = 3
    hallucination: HallucinationConfig = field(default_factory=HallucinationConfig)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_truth_map(total_keys: int) -> Dict[str, str]:
    return {f"user.fact.{idx}": f"value_{idx}" for idx in range(total_keys)}


def _pick_confidence(rng: random.Random, low: float, high: float) -> float:
    return round(rng.uniform(low, high), 3)


def _generate_entries(rng: random.Random, cfg: HallucinationConfig) -> List[Dict[str, Any]]:
    truth_map = _build_truth_map(cfg.keys)
    keys = list(truth_map.keys())
    entries = []
    for _ in range(cfg.entries):
        key = rng.choice(keys)
        is_hallucination = rng.random() < cfg.hallucination_rate
        if is_hallucination:
            value = f"hallucinated_{rng.randint(1, cfg.keys * 3)}"
            confidence = _pick_confidence(
                rng,
                cfg.hallucination_confidence_range[0],
                cfg.hallucination_confidence_range[1],
            )
        else:
            value = truth_map[key]
            confidence = _pick_confidence(
                rng,
                cfg.correct_confidence_range[0],
                cfg.correct_confidence_range[1],
            )
        entries.append(
            {
                "key": key,
                "value": value,
                "is_hallucination": is_hallucination,
                "confidence": confidence,
            }
        )
    return entries


def _run_baseline(entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    committed = entries
    hallucinated_committed = sum(1 for entry in committed if entry["is_hallucination"])
    return {
        "total": len(entries),
        "committed": len(committed),
        "hallucinations": sum(1 for entry in entries if entry["is_hallucination"]),
        "hallucinations_committed": hallucinated_committed,
    }


def _run_agent_artifacts(entries: List[Dict[str, Any]], cfg: HallucinationConfig) -> Dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "agent-artifacts.db"
        storage = SQLiteStorage(db_path)
        storage.initialize()
        pipeline = ValidationPipeline.default(
            confidence_threshold=cfg.confidence_threshold,
            enable_contradiction_check=True,
            enable_staged_conflict_check=True,
        )

        committed: List[Dict[str, Any]] = []
        for entry in entries:
            tx_id = storage.begin_transaction(actor="bench", reason="hallucination")
            staged = MemoryEntry.new(
                key=entry["key"],
                value=entry["value"],
                type="semantic",
                source="benchmark",
                confidence=entry["confidence"],
                tx_id=tx_id,
            )
            storage.stage_memory(tx_id, staged)
            record = validate_with_pipeline(storage, tx_id=tx_id, pipeline=pipeline)
            if record.status == "approved":
                storage.commit_transaction(tx_id)
                committed.append(entry)
            else:
                storage.rollback_transaction(tx_id, reason="validation not approved")

        hallucinated_committed = sum(1 for item in committed if item["is_hallucination"])
        return {
            "total": len(entries),
            "committed": len(committed),
            "hallucinations": sum(1 for entry in entries if entry["is_hallucination"]),
            "hallucinations_committed": hallucinated_committed,
        }


def run_hallucination_benchmark(cfg: HallucinationConfig, seed: int) -> Dict[str, Any]:
    rng = random.Random(seed)
    entries = _generate_entries(rng, cfg)
    baseline = _run_baseline(entries)
    agent_artifacts = _run_agent_artifacts(entries, cfg)

    def _rate(numerator: int, denominator: int) -> float:
        if denominator == 0:
            return 0.0
        return round(numerator / denominator, 4)

    baseline_rate = _rate(baseline["hallucinations_committed"], baseline["hallucinations"])
    agent_artifacts_rate = _rate(agent_artifacts["hallucinations_committed"], agent_artifacts["hallucinations"])
    reduction = round(1.0 - agent_artifacts_rate / baseline_rate, 4) if baseline_rate else 0.0

    return {
        "baseline": baseline,
        "agent-artifacts": agent_artifacts,
        "hallucination_retention_rate": {
            "baseline": baseline_rate,
            "agent-artifacts": agent_artifacts_rate,
            "reduction": reduction,
        },
    }


def _aggregate_runs(values: List[float]) -> Dict[str, float]:
    if not values:
        return {"min": 0.0, "max": 0.0, "avg": 0.0}
    return {
        "min": round(min(values), 4),
        "max": round(max(values), 4),
        "avg": round(sum(values) / len(values), 4),
    }


def run_benchmarks(config: Optional[BenchmarkConfig] = None) -> Dict[str, Any]:
    cfg = config or BenchmarkConfig()
    retention_rates = []
    reductions = []

    for idx in range(cfg.runs):
        seed = cfg.seed + idx
        hallucination = run_hallucination_benchmark(cfg.hallucination, seed)
        retention_rates.append(hallucination["hallucination_retention_rate"]["agent-artifacts"])
        reductions.append(hallucination["hallucination_retention_rate"]["reduction"])

    return {
        "generated_at": _utc_now_iso(),
        "config": {
            "seed": cfg.seed,
            "runs": cfg.runs,
            "hallucination": asdict(cfg.hallucination),
        },
        "hallucination": run_hallucination_benchmark(cfg.hallucination, cfg.seed),
        "summary": {
            "hallucination_retention_agent_artifacts": _aggregate_runs(retention_rates),
            "hallucination_reduction": _aggregate_runs(reductions),
        },
    }


def dump_json(payload: Dict[str, Any], path: Optional[str] = None) -> None:
    rendered = json.dumps(payload, indent=2)
    if path:
        Path(path).write_text(rendered, encoding="utf-8")
    else:
        print(rendered)
