"""Comparable per-path performance measurements for release candidates.

This runs against synthetic data and records p50/p95 for YAML, typed and native
execution with the full SDK lifecycle. It is not a load-test or hosted MCP SLO.
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from examples.registered_queries import POLARS_COUNT, YAML_COUNT, count_values
from xp_libs_analytics import AnalyticsEngine, AnalyticsQuery


def percentile(values: list[float], proportion: float) -> float:
    ordered = sorted(values)
    index = (len(ordered) - 1) * proportion
    lower, upper = int(index), min(int(index) + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=1000)
    parser.add_argument("--repeats", type=int, default=7)
    parser.add_argument("--isolated", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.rows <= 100000 or not 3 <= args.repeats <= 100:
        parser.error("rows must be 1..100000 and repeats must be 3..100")

    engine = AnalyticsEngine(
        isolated=args.isolated, native_transforms={"count_values": count_values}
    )
    dataset = [{"value": i % 10} for i in range(args.rows)]
    ingestion_start = perf_counter()
    engine.register_records("observations", dataset)
    ingestion_ms = (perf_counter() - ingestion_start) * 1000
    typed = AnalyticsQuery.model_validate(
        {
            "version": "analytics.query/v1",
            "dataset": {"name": "observations"},
            "filters": [{"field": "/value", "op": "gte", "value": 3}],
            "aggregations": [{"op": "count", "as": "count"}],
        }
    )
    yaml = YAML_COUNT.yaml.replace("{$param: minimum}", "3")
    requests = {
        "fixed_yaml": lambda: engine.query_yaml(yaml),
        "typed": lambda: engine.query_typed(typed),
        "parameterized_yaml": lambda: engine.query_parameterized(YAML_COUNT, {"minimum": 3}),
        "native_polars": lambda: engine.query_polars(POLARS_COUNT, {"minimum": 3}),
    }
    results = []
    for name, run in requests.items():
        samples: list[float] = []
        for index in range(args.repeats + 1):
            started = perf_counter()
            outcome = run()
            elapsed = (perf_counter() - started) * 1000
            if outcome.get("status") != "OK" or outcome.get("rows") != [
                {"count": args.rows // 10 * 7 + sum(i % 10 >= 3 for i in range(args.rows % 10))}
            ]:
                raise RuntimeError(f"Benchmark query failed: {name}, {outcome}")
            if index:
                samples.append(elapsed)
        results.append(
            {
                "path": name,
                "rows": args.rows,
                "repeats": args.repeats,
                "p50_ms": round(statistics.median(samples), 3),
                "p95_ms": round(percentile(samples, 0.95), 3),
                "max_ms": round(max(samples), 3),
            }
        )
    summary = {
        "utc": datetime.now(UTC).isoformat(),
        "isolated": args.isolated,
        "ingestion_ms": round(ingestion_ms, 3),
        "results": results,
        "note": "Synthetic snapshot, local host; not a production MCP performance claim",
    }
    text = json.dumps(summary, indent=2)
    print(text)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
