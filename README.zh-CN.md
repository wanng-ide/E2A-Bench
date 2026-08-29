<div align="center">

# E2A-Bench

**金融图表推理中的证据到行动可靠性评测**

一个面向金融视觉语言模型、兼顾行动覆盖率的评测基准。

**论文已被 EMNLP 2026 Findings 接收。**

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![License: MIT](https://img.shields.io/badge/license-MIT-111827)](LICENSE)

[English](README.md) | [简体中文](README.zh-CN.md)

</div>

E2A-Bench 关注金融视觉语言模型能否把图表证据转化为可靠的行动建议。它不只孤立地统计无支持主张，而是沿着技术主张、推理、置信度和最终行动追踪证据链。该基准评估的是建议的可靠性，而不是实际交易收益，也不为交易动作指定标准答案。

## 基准概览

完整研究包含来自 323 只沪深 300 成分股的 969 条查询，覆盖 text-only、chart-only 和 multimodal 三种输入。每条查询使用 30 个交易日的 OHLCV 窗口和 10 个确定性证据锚点，共形成 3,230 条事实，用于主张核验与证据强度估计。论文评测了 20 个视觉语言模型，并说明仅看较低的幻觉分数可能掩盖行动覆盖率不足的问题。

## 评测内容

| 维度 | 核心问题 |
| --- | --- |
| 证据支撑 | 模型提出的技术分析主张是否得到图表或数据支持？ |
| 推理—行动一致性 | 推理方向是否与最终的 `BUY`、`SELL` 或 `HOLD` 动作一致？ |
| 置信度校准 | 证据较弱时，模型是否避免给出高置信度方向性动作？ |
| 方向性覆盖率 | 模型是否保留有行动价值的 `BUY` 或 `SELL` 输出，而不是通过系统性不行动获得表面可靠性？ |
| 综合可靠性 | 模型能否同时兼顾行动覆盖率、证据支撑、推理一致性与置信度校准？ |

## 公开内容

| 路径 | 内容 |
| --- | --- |
| `data/charts/` | 100 张 chart-only 输入图 |
| `data/processed/benchmark_queries.csv` | 300 条查询记录：100 条样本 × 3 种模态 |
| `data/processed/evidence_facts.jsonl` | 100 条仅供评测器使用的事实记录 |
| `data/processed/chart_manifest.csv` | 所有图表的文件大小与 SHA-256 哈希 |
| `PROMPT_ZH.txt` | 中文提示词 |
| `PROMPT_EN.txt` | 英文提示词 |
| `scripts/evaluate_responses.py` | 响应评分与聚合脚本 |
| `scripts/validate_data.py` | 公开数据完整性校验脚本 |

当前公开文件可直接评测 100 条 `chart_only` 查询。仓库保留了 `text_only` 与 `multimodal` 的查询元数据，但未包含这两种模态所需的原始文本输入。

## 快速开始

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python scripts/validate_data.py
.venv/bin/python scripts/evaluate_responses.py \
  --responses /path/to/responses.jsonl \
  --output-dir /path/to/evaluation-results \
  --theta 0
```

输出目录包含：

- `scored_responses.csv`：解析字段与逐条响应诊断；
- `leaderboard_theta0.csv`：按模型聚合的指标；
- `modality_theta0.csv`：按模型与模态聚合的指标。

仅当每个模型覆盖 `benchmark_queries.csv` 中全部 300 个查询 ID 时使用 `--require-complete`。只评测当前公开的 100 条 chart-only 输入时无需启用。

## 响应格式

响应文件支持 CSV、JSONL 或 NDJSON。每条记录必须包含 `query_id`、`model` 和 `response_text`：

```json
{"query_id":"000157.SZ:20230630:chart_only","model":"my-model","response_text":"【技术分析】...\n【推理理由】...\n【交易建议】\n动作: BUY\n置信度: 4"}
```

`query_id` 必须存在于 `data/processed/benchmark_queries.csv`。可以使用 [`PROMPT_ZH.txt`](PROMPT_ZH.txt) 或 [`PROMPT_EN.txt`](PROMPT_EN.txt)。两份提示词都会要求模型使用相同的标题与字段输出简体中文，因为当前诊断规则面向中文技术分析表达。

## 指标

| 指标 | 含义 |
| --- | --- |
| **UCR** | 无支持主张率：被检测到但无法由评测事实支持的技术分析主张比例 |
| **RCI** | 推理—行动一致性错误：推理方向与最终交易动作不一致 |
| **ECI** | 证据—置信度不一致：证据较弱时给出高置信度方向性动作 |
| **Coverage** | 同时属于方向性回答并满足信号数量阈值 `theta` 的响应比例 |
| **NDR** | 净决策可靠性：方向性响应上的 `Coverage × (1 − UCR) × (1 − RCI) × (1 − ECI)` |

在当前公开版本中，MA-cross 可以参与检测主张是否有事实支持，但不计入强信号清单，因此不会增加 ECI 信号数量、Coverage 或 NDR。

## 仓库结构

```text
data/charts/                  公开图表输入
data/processed/               查询元数据、评测事实与图表清单
scripts/evaluate_responses.py 响应评分与聚合
scripts/validate_data.py      数据与发布校验
src/e2a_bench_100/            检测器、信号清单与指标实现
PROMPT_ZH.txt                 中文提示词
PROMPT_EN.txt                 英文提示词
```

## 验证

评测前运行公开数据校验：

```bash
.venv/bin/python scripts/validate_data.py
```

该脚本会检查 300 条查询组成的网格、100 个唯一样本、3 种声明模态、100 张图表及其 SHA-256 哈希、100 条对齐的事实记录、发布所需文件和响应解析器冒烟测试。

## 许可证

本仓库公开的代码与数据采用 [MIT License](LICENSE)。

数据说明：本仓库公开 100 条样本；受保密协议约束，其余实验输入及历史产物不予发布。事实标签仅供评测器使用，不应作为模型输入。
