<div align="center">

# E2A-Bench

**Benchmarking Evidence-to-Action Reliability in Financial Chart Reasoning**

A coverage-aware benchmark for financial vision-language models.

**Paper accepted to the Findings of EMNLP 2026.**

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![License: MIT](https://img.shields.io/badge/license-MIT-111827)](LICENSE)

[English](README.md) | [简体中文](README.zh-CN.md)

</div>

E2A-Bench asks whether financial vision-language models can turn chart evidence into reliable action recommendations. Rather than scoring unsupported claims in isolation, it traces evidence through technical claims, rationale, confidence, and final action. The benchmark evaluates recommendation reliability, not realized trading returns or a ground-truth trading action.

## Benchmark Overview

The full study contains 969 queries from 323 HS300 constituents across text-only, chart-only, and multimodal inputs. Each query uses a 30-trading-day OHLCV window and ten deterministic evidence anchors, yielding 3,230 facts for verification and evidence-strength estimation. The paper evaluates 20 vision-language models and shows why a low hallucination score alone can hide poor actionable coverage.

## What It Evaluates

| Dimension | Question |
| --- | --- |
| Evidence grounding | Are the model's technical claims supported by the chart or data? |
| Reasoning-action consistency | Does the reasoning direction agree with the final `BUY`, `SELL`, or `HOLD` action? |
| Confidence calibration | Does the model avoid high-confidence directional actions when evidence is weak? |
| Directional coverage | Does the model preserve actionable `BUY` or `SELL` outputs instead of gaining apparent reliability through systematic non-action? |
| Net reliability | Does the model balance actionable coverage with grounding, reasoning consistency, and confidence calibration? |

## Public Release

| Path | Contents |
| --- | --- |
| `data/charts/` | 100 chart-only input images |
| `data/processed/benchmark_queries.csv` | 300 query records: 100 samples × 3 modalities |
| `data/processed/evidence_facts.jsonl` | 100 evaluator-only evidence records |
| `data/processed/chart_manifest.csv` | File sizes and SHA-256 hashes for all charts |
| `PROMPT_ZH.txt` | Chinese instruction prompt |
| `PROMPT_EN.txt` | English instruction prompt |
| `scripts/evaluate_responses.py` | Response scoring and aggregation |
| `scripts/validate_data.py` | Release-integrity validation |

The public files support direct evaluation of 100 `chart_only` queries. Query metadata for `text_only` and `multimodal` is retained, but the source text required by those modalities is not included.

## Quick Start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python scripts/validate_data.py
.venv/bin/python scripts/evaluate_responses.py \
  --responses /path/to/responses.jsonl \
  --output-dir /path/to/evaluation-results \
  --theta 0
```

The output directory contains:

- `scored_responses.csv`: parsed fields and per-response diagnostics;
- `leaderboard_theta0.csv`: metrics aggregated by model;
- `modality_theta0.csv`: metrics aggregated by model and modality.

Use `--require-complete` only when each model covers all 300 query IDs in `benchmark_queries.csv`. It is not required for an evaluation limited to the 100 public chart-only inputs.

## Response Format

Responses may be stored as CSV, JSONL, or NDJSON. Each record must contain `query_id`, `model`, and `response_text`:

```json
{"query_id":"000157.SZ:20230630:chart_only","model":"my-model","response_text":"【技术分析】...\n【推理理由】...\n【交易建议】\n动作: BUY\n置信度: 4"}
```

The `query_id` must exist in `data/processed/benchmark_queries.csv`. Use either [`PROMPT_ZH.txt`](PROMPT_ZH.txt) or [`PROMPT_EN.txt`](PROMPT_EN.txt). Both prompts intentionally request Simplified Chinese output with identical section headings and field names because the current diagnostic rules parse Chinese technical-analysis language.

## Metrics

| Metric | Meaning |
| --- | --- |
| **UCR** | Unsupported Claim Rate: the proportion of detected technical claims not supported by evaluator facts |
| **RCI** | Reasoning–Action Consistency Inconsistency: disagreement between the reasoning direction and final action |
| **ECI** | Evidence–Confidence Inconsistency: a high-confidence directional action under weak evidence |
| **Coverage** | Proportion of responses that are directional and satisfy the signal-count threshold `theta` |
| **NDR** | Net Decision Reliability: `Coverage × (1 − UCR) × (1 − RCI) × (1 − ECI)` over directional responses |

In this public package, MA-cross may be used to check whether a detected claim is supported, but it is excluded from the strong-signal inventory and therefore does not increase ECI signal count, coverage, or NDR.

## Repository Layout

```text
data/charts/                  Public chart inputs
data/processed/               Query metadata, evaluator facts, and chart manifest
scripts/evaluate_responses.py Response scoring and aggregation
scripts/validate_data.py      Data and release validation
src/e2a_bench_100/            Detector, signal inventory, and metric implementation
PROMPT_ZH.txt                 Chinese instruction prompt
PROMPT_EN.txt                 English instruction prompt
```

## Verification

Run the release validator before evaluation:

```bash
.venv/bin/python scripts/validate_data.py
```

It verifies the 300-query grid, 100 unique samples, three declared modalities, 100 chart files and their SHA-256 hashes, 100 aligned evidence records, required release files, and a response-parser smoke test.

## License

The code and data released in this repository are available under the [MIT License](LICENSE).

Data availability: this repository releases 100 public samples. Other experiment inputs and historical artifacts are not distributed due to confidentiality obligations; evidence facts are evaluator-only and should not be shown to models.
