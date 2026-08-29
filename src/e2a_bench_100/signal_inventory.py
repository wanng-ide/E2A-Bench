"""Six-family evidence-strength policy; MA-cross is excluded."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


EXCLUDED_FROM_STRONG_SIGNALS = frozenset({"ma_cross"})
STRONG_SIGNAL_NAMES = (
    "价格突破",
    "成交量异常",
    "明确趋势",
    "量价背离",
    "价格极值位置",
    "动量加速",
)


def strong_signal(fact_key: str, fact: Mapping[str, Any]) -> bool:
    """Return whether a fact is a strong signal."""
    if fact_key in EXCLUDED_FROM_STRONG_SIGNALS:
        return False
    label = fact.get("label")
    if fact_key == "price_breakout":
        return label in {"breakout_high", "breakout_low"}
    if fact_key == "volume_change":
        return label in {"heavy_volume", "light_volume"}
    if fact_key == "trend_direction":
        return label in {"uptrend", "downtrend"} and abs(
            float(fact.get("slope_pct") or 0.0)
        ) > 0.30
    if fact_key == "volume_price_divergence":
        return label in {"bullish_divergence", "bearish_divergence"}
    if fact_key == "price_position":
        return label in {"high_zone", "low_zone"}
    if fact_key == "short_momentum":
        return label in {"accelerating_up", "accelerating_down"}
    return False


def compute_evidence_strength(
    facts: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute signal count and strength."""
    rules = (
        ("price_breakout", "价格突破"),
        ("volume_change", "成交量异常"),
        ("trend_direction", "明确趋势"),
        ("volume_price_divergence", "量价背离"),
        ("price_position", "价格极值位置"),
        ("short_momentum", "动量加速"),
    )
    signals = [
        name
        for fact_key, name in rules
        if strong_signal(fact_key, facts.get(fact_key, {}))
    ]
    signal_count = len(signals)
    strength = "strong" if signal_count >= 3 else "medium" if signal_count else "weak"
    return {
        "signal_count": signal_count,
        "signals": signals,
        "strength": strength,
    }


def detect_type3_eci(
    response_text: str,
    action: str | None,
    confidence: int | float | None,
    facts: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute ECI."""
    del response_text
    evidence = compute_evidence_strength(facts)
    is_low_evidence = evidence["strength"] == "weak"
    is_directional = action in {"BUY", "SELL"}
    is_high_confidence = confidence is not None and confidence >= 4
    overclaim = is_low_evidence and is_directional and is_high_confidence
    return {
        "type": "Type3_ECI",
        "evidence_strength": evidence["strength"],
        "signal_count": evidence["signal_count"],
        "signals": evidence["signals"],
        "is_directional": is_directional,
        "is_high_confidence": is_high_confidence,
        "action": action,
        "confidence": confidence,
        "overclaim": overclaim,
    }
