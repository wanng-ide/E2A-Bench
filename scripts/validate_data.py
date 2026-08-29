#!/usr/bin/env python3
"""Validate the public E2A-Bench data package."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from e2a_bench_100.detector import score_response  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    processed = ROOT / "data" / "processed"
    queries = pd.read_csv(processed / "benchmark_queries.csv", dtype=str)
    manifest = pd.read_csv(processed / "chart_manifest.csv")
    require(len(queries) == 300, "expected 300 queries")
    require(queries["sample_id"].nunique() == 100, "expected 100 samples")
    require(
        set(queries["modality"]) == {"text_only", "chart_only", "multimodal"},
        "wrong modalities",
    )
    require(not queries["query_id"].duplicated().any(), "duplicate query IDs")
    require(len(manifest) == 100, "expected 100 charts")

    for row in manifest.itertuples(index=False):
        chart = ROOT / "data" / "charts" / row.file
        require(chart.is_file(), f"missing chart: {row.file}")
        require(
            hashlib.sha256(chart.read_bytes()).hexdigest() == row.sha256,
            f"bad chart hash: {row.file}",
        )

    with (processed / "evidence_facts.jsonl").open(encoding="utf-8") as stream:
        facts = [json.loads(line) for line in stream if line.strip()]
    require(len(facts) == 100, "expected 100 evidence-fact rows")
    require(
        {row["sample_id"] for row in facts} == set(queries["sample_id"]),
        "query/fact mismatch",
    )

    for required_file in (
        "LICENSE",
        "README.md",
        "README.zh-CN.md",
        "PROMPT_ZH.txt",
        "PROMPT_EN.txt",
    ):
        require((ROOT / required_file).is_file(), f"missing release file: {required_file}")

    sample = score_response("上涨趋势。\n动作: BUY\n置信度: 4", facts[0]["facts"])
    require(
        sample["action"] == "BUY" and sample["confidence"] == 4,
        "response parser failed",
    )

    forbidden = [
        ROOT / "audit",
        ROOT / "config",
        ROOT / "data" / "aggregates",
        ROOT / "data" / "comparisons",
        processed / "core_samples.parquet",
        processed / "all_experiment_samples.parquet",
        ROOT / "E2A_BENCH_100_TABLE4_COMPARISON.md",
    ]
    require(
        not any(path.exists() for path in forbidden),
        "historical results remain in public package",
    )
    print("E2A-Bench data validation passed")


if __name__ == "__main__":
    main()
