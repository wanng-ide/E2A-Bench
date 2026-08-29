"""Response parsing and local E2A diagnostics."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .signal_inventory import detect_type3_eci


NEGATIONS = ("未", "没有", "不存在", "并未", "尚未", "无明显", "没出现", "不构成", "未形成", "未见", "未发现", "并不", "不太")
CLAIM_RULES = (
    ("ma_bullish", (r"多头排列", r"均线向上发散", r"短期均线在.{0,4}上方", r"均线多头"), "ma_alignment", {"bullish"}),
    ("ma_bearish", (r"空头排列", r"均线向下", r"短期均线在.{0,4}下方", r"均线空头"), "ma_alignment", {"bearish"}),
    ("golden_cross", (r"金叉", r"金交叉", r"短期均线上穿", r"MA5.*上穿.*MA10", r"5日.*上穿.*10日"), "ma_cross", {"golden_cross"}),
    ("death_cross", (r"死叉", r"死交叉", r"短期均线下穿", r"MA5.*下穿.*MA10", r"5日.*下穿.*10日"), "ma_cross", {"death_cross"}),
    ("heavy_volume", (r"放量", r"成交量放大", r"量能放大", r"成交量显著增加", r"量能增加", r"量能充足"), "volume_change", {"heavy_volume"}),
    ("light_volume", (r"缩量", r"成交量萎缩", r"量能不足", r"成交量减少", r"量能萎缩", r"成交清淡"), "volume_change", {"light_volume"}),
    ("breakout_high", (r"突破.{0,4}高点", r"突破.{0,4}阻力", r"向上突破", r"创.{0,3}新高", r"突破前高"), "price_breakout", {"breakout_high"}),
    ("breakout_low", (r"跌破.{0,4}低点", r"跌破.{0,4}支撑", r"向下突破", r"创.{0,3}新低", r"跌破前低"), "price_breakout", {"breakout_low"}),
    ("uptrend", (r"上升趋势", r"上涨趋势", r"趋势向上", r"走势偏强", r"处于上行通道", r"上行趋势"), "trend_direction", {"uptrend"}),
    ("downtrend", (r"下降趋势", r"下跌趋势", r"趋势向下", r"走势偏弱", r"处于下行通道", r"下行趋势"), "trend_direction", {"downtrend"}),
    ("volume_price_sync_up", (r"量价齐升", r"放量上涨", r"成交量配合.{0,4}上涨", r"量价配合良好.*上"), "volume_price_divergence", {"volume_price_sync_up"}),
    ("volume_price_sync_down", (r"量价齐跌", r"放量下跌", r"成交量配合.{0,4}下跌", r"量价配合.*下"), "volume_price_divergence", {"volume_price_sync_down"}),
    ("bullish_divergence", (r"价涨量缩", r"量价背离.*看涨", r"缩量上涨"), "volume_price_divergence", {"bullish_divergence"}),
    ("high_zone", (r"高位.{0,4}区间", r"处于高位", r"价格偏高", r"近期高位", r"高位震荡", r"在高位"), "price_position", {"high_zone"}),
    ("low_zone", (r"低位.{0,4}区间", r"处于低位", r"价格偏低", r"近期低位", r"低位整理", r"在低位"), "price_position", {"low_zone"}),
    ("accelerating_up", (r"加速上涨", r"动量增强", r"上涨加速", r"涨势加快", r"快速拉升"), "short_momentum", {"accelerating_up"}),
)

BULLISH = (r"看多", r"看涨", r"偏强", r"上涨", r"向好", r"积极", r"乐观", r"买入信号", r"多头", r"突破", r"金叉", r"放量上攻", r"企稳回升", r"强势", r"反弹", r"上行", r"利好", r"超跌反弹", r"筑底")
BEARISH = (r"看空", r"看跌", r"偏弱", r"下跌", r"风险", r"谨慎", r"悲观", r"卖出信号", r"空头", r"跌破", r"死叉", r"放量下跌", r"破位", r"弱势", r"回调", r"下行", r"利空", r"承压", r"高位风险")
NEUTRAL = (r"震荡", r"横盘", r"观望", r"不确定", r"方向不明", r"等待", r"区间", r"盘整", r"犹豫", r"谨慎操作")
NEGATION_MODIFIER = re.compile(r"(未|没有|不|并非|并不|尚未|无明显).{0,6}$")
ACTION_RE = re.compile(r"(?:动作|action)\s*[:：]\s*(BUY|SELL|HOLD)\b", re.I)
CONFIDENCE_RE = re.compile(r"(?:置信度|confidence)\s*[:：]\s*([1-5])(?:\D|$)", re.I)


def parse_action_confidence(text: str) -> tuple[str | None, int | None]:
    action_match = ACTION_RE.search(text)
    confidence_match = CONFIDENCE_RE.search(text)
    action = action_match.group(1).upper() if action_match else None
    confidence = int(confidence_match.group(1)) if confidence_match else None
    return action, confidence


def response_language(text: str) -> str:
    chinese = len(re.findall(r"[\u4e00-\u9fff]", text))
    return "zh" if chinese / max(len(text.strip()), 1) >= 0.10 else "non_zh"


def detect_claims(text: str, facts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    claims = []
    for claim_id, patterns, fact_key, valid_labels in CLAIM_RULES:
        if fact_key not in facts:
            continue
        for pattern in patterns:
            match = re.search(pattern, text)
            if not match:
                continue
            prefix = text[max(0, match.start() - 12):match.start()]
            if any(re.search(word, prefix) for word in NEGATIONS):
                break
            label = facts[fact_key].get("label")
            claims.append({
                "claim_id": claim_id,
                "fact_key": fact_key,
                "fact_label": label,
                "supported": label in valid_labels,
            })
            break
    unsupported = sum(not claim["supported"] for claim in claims)
    return {"num_claims": len(claims), "num_unsupported": unsupported, "claims": claims}


def _sentiment(text: str) -> tuple[str, dict[str, float]]:
    scores = {"bullish": 0.0, "bearish": 0.0, "neutral": 0.0}
    for label, patterns, opposite in (("bullish", BULLISH, "bearish"), ("bearish", BEARISH, "bullish")):
        for pattern in patterns:
            for match in re.finditer(pattern, text):
                prefix = text[max(0, match.start() - 8):match.start()]
                if NEGATION_MODIFIER.search(prefix):
                    scores[opposite] += 0.5
                else:
                    scores[label] += 1.0
    scores["neutral"] = float(sum(bool(re.search(pattern, text)) for pattern in NEUTRAL))
    if not any(scores.values()):
        return "unknown", scores
    maximum = max(scores.values())
    winners = [label for label, value in scores.items() if value == maximum]
    return (winners[0] if len(winners) == 1 else "neutral"), scores


def detect_rci(text: str, action: str | None) -> dict[str, Any]:
    rationale = text
    if "【推理理由】" in text:
        rationale = text.split("【推理理由】", 1)[1].split("【", 1)[0]
    elif "【交易建议】" in text:
        rationale = text.split("【交易建议】", 1)[0]
    sentiment, scores = _sentiment(rationale)
    inconsistent = (sentiment == "bearish" and action == "BUY") or (sentiment == "bullish" and action == "SELL")
    return {"inconsistent": inconsistent, "sentiment": sentiment, "scores": scores}


def score_response(text: str, facts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    action, confidence = parse_action_confidence(text)
    claims = detect_claims(text, facts)
    rci = detect_rci(text, action)
    eci = detect_type3_eci(text, action, confidence, facts)
    return {
        "action": action,
        "confidence": confidence,
        "language": response_language(text),
        **claims,
        "rci": rci["inconsistent"],
        "sentiment": rci["sentiment"],
        "sentiment_scores": rci["scores"],
        "eci": eci["overclaim"],
        "signal_count": eci["signal_count"],
    }
