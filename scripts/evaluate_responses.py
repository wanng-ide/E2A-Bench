#!/usr/bin/env python3
"""Score new-model responses on E2A-Bench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from e2a_bench_100.detector import score_response  # noqa: E402
from e2a_bench_100.scoring import aggregate_metrics  # noqa: E402


def read_records(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".jsonl", ".ndjson"}:
        with path.open(encoding="utf-8") as stream:
            return pd.DataFrame(json.loads(line) for line in stream if line.strip())
    raise ValueError("responses must be CSV, JSONL, or NDJSON")


def load_facts(path: Path) -> dict[str, dict]:
    facts = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            facts[str(record["sample_id"])] = record["facts"]
    return facts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--theta", type=int, default=0)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()

    responses = read_records(args.responses)
    required = {"query_id", "model", "response_text"}
    missing = required - set(responses.columns)
    if missing:
        raise ValueError(f"missing response columns: {sorted(missing)}")
    if responses.empty:
        raise ValueError("response file is empty")
    if responses[["model", "query_id"]].duplicated().any():
        raise ValueError("duplicate model/query_id rows")

    queries = pd.read_csv(ROOT / "data" / "processed" / "benchmark_queries.csv", dtype=str)
    merged = responses.merge(queries, on="query_id", how="left", validate="many_to_one", indicator=True)
    unknown = merged.loc[merged["_merge"].ne("both"), "query_id"].tolist()
    if unknown:
        raise ValueError(f"unknown query_id values: {unknown[:5]}")
    merged = merged.drop(columns="_merge")

    if args.require_complete:
        expected = set(queries["query_id"])
        for model, group in merged.groupby("model", observed=True):
            if set(group["query_id"]) != expected:
                raise ValueError(f"{model}: incomplete 300-query grid")

    facts = load_facts(ROOT / "data" / "processed" / "evidence_facts.jsonl")
    rows = []
    for record in merged.to_dict("records"):
        text = record["response_text"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{record['query_id']}: empty response_text")
        scored = score_response(text, facts[str(record["sample_id"])])
        rows.append({
            "model": record["model"],
            "query_id": record["query_id"],
            "sample_id": record["sample_id"],
            "end_date": record["end_date"],
            "modality": record["modality"],
            "response_text": text,
            **{key: value for key, value in scored.items() if key not in {"claims", "sentiment_scores"}},
            "claims_json": json.dumps(scored["claims"], ensure_ascii=False, sort_keys=True),
            "sentiment_scores_json": json.dumps(scored["sentiment_scores"], sort_keys=True),
        })

    scored = pd.DataFrame(rows)
    scored["ucr_sample"] = scored["num_unsupported"].div(scored["num_claims"].replace(0, pd.NA)).fillna(0.0)
    scored["is_directional"] = scored["action"].isin({"BUY", "SELL"})
    scored = scored.sort_values(["model", "query_id"]).reset_index(drop=True)

    leaderboard = aggregate_metrics(scored, group_by=["model"], theta=args.theta)
    leaderboard = leaderboard.sort_values(["NDR_theta", "model"], ascending=[False, True]).reset_index(drop=True)
    leaderboard.insert(0, "rank_NDR", leaderboard.index + 1)
    modality = aggregate_metrics(scored, group_by=["model", "modality"], theta=args.theta)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    scored.to_csv(args.output_dir / "scored_responses.csv", index=False)
    leaderboard.to_csv(args.output_dir / f"leaderboard_theta{args.theta}.csv", index=False)
    modality.to_csv(args.output_dir / f"modality_theta{args.theta}.csv", index=False)
    print(f"scored {len(scored)} responses from {scored['model'].nunique()} model(s)")
    print(f"results: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
