"""محرك اتخاذ القرار — تقييم كمي قابل للتعديل والاختبار، لا انطباع نموذج لغوي.

الأوزان الافتراضية كما في المواصفة: فني 30، سيولة 20، اتجاه وزخم 15،
أساسي 10، أخبار 10، ظروف سوق وقطاع 15.
"""
from __future__ import annotations

from dataclasses import dataclass, field

DEFAULT_WEIGHTS: dict[str, float] = {
    "technical": 30.0,
    "liquidity": 20.0,
    "trend_momentum": 15.0,
    "fundamental": 10.0,
    "news_sentiment": 10.0,
    "market_conditions": 15.0,
}

DEFAULT_THRESHOLDS: dict[str, float] = {
    "buy": 70.0,      # أقل درجة للشراء
    "wait": 55.0,     # بينها وبين buy => انتظار
    "min_rr": 1.5,    # أدنى عائد/مخاطرة
    "min_confidence": 50.0,
}

GRADES = [(85.0, "A+"), (75.0, "A"), (65.0, "B"), (55.0, "C"), (0.0, "D")]

COMPONENT_NAMES_AR = {
    "technical": "التحليل الفني",
    "liquidity": "السيولة وحجم التداول",
    "trend_momentum": "الاتجاه والزخم",
    "fundamental": "التحليل الأساسي",
    "news_sentiment": "الأخبار ومعنويات السوق",
    "market_conditions": "ظروف السوق والقطاع",
}


@dataclass
class ScoreResult:
    score: float
    grade: str
    components: dict[str, float]
    weights: dict[str, float]
    contribution: dict[str, float] = field(default_factory=dict)


def normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    total = sum(max(0.0, float(v)) for v in weights.values())
    if total <= 0:
        return {k: round(100 / len(DEFAULT_WEIGHTS), 4) for k in DEFAULT_WEIGHTS}
    return {k: round(max(0.0, float(weights.get(k, 0.0))) / total, 6) for k in DEFAULT_WEIGHTS}


class ScoringEngine:
    def __init__(self, weights: dict[str, float] | None = None, thresholds: dict[str, float] | None = None) -> None:
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}
        self.thresholds = {**DEFAULT_THRESHOLDS, **(thresholds or {})}

    # ------------------------------------------------------------------ المكوّنات
    @staticmethod
    def components_from(candidate: dict, market_ctx: dict | None = None) -> dict[str, float]:
        tech = candidate["technical"]
        subs = tech.metrics.get("sub_scores", {})
        technical = _avg([subs.get(k) for k in ("rsi", "macd", "breakout", "vwap")])
        trend_momentum = _avg([subs.get("trend"), subs.get("momentum")])

        adv = candidate.get("adv_value_20d") or 0.0
        vol_ratio = candidate.get("volume_ratio") or 1.0
        liquidity = min(100.0, max(0.0, 40 * min(1.0, adv / 20_000_000) + 20 * min(2.0, vol_ratio)))

        fundamental = candidate["fundamental"].score
        news = candidate["news"].score

        sector_change = candidate.get("sector_change_pct", 0.0)
        regime = (market_ctx or {}).get("regime", "neutral")
        regime_score = {"risk_on": 70.0, "neutral": 50.0, "risk_off": 30.0}.get(regime, 50.0)
        market_conditions = max(0.0, min(100.0, regime_score + sector_change * 5))

        return {
            "technical": round(technical, 2),
            "liquidity": round(liquidity, 2),
            "trend_momentum": round(trend_momentum, 2),
            "fundamental": round(fundamental, 2),
            "news_sentiment": round(news, 2),
            "market_conditions": round(market_conditions, 2),
        }

    # ------------------------------------------------------------------ التقييم
    def score(self, components: dict[str, float]) -> ScoreResult:
        w = normalize_weights(self.weights)
        total = sum(components.get(k, 0.0) * w[k] for k in DEFAULT_WEIGHTS)
        contribution = {k: round(components.get(k, 0.0) * w[k], 2) for k in DEFAULT_WEIGHTS}
        grade = next(g for threshold, g in GRADES if total >= threshold)
        return ScoreResult(score=round(total, 2), grade=grade, components=components, weights=w, contribution=contribution)

    # ------------------------------------------------------------------ القرار
    def decide(self, score: float, *, risk_verdict: str, blockers: list[str], rr: float, confidence: float) -> tuple[str, str]:
        """يعيد (action, reason_ar). محرك المخاطر له حق النقض دائمًا."""
        if risk_verdict == "REJECT":
            return "REJECT", "رُفض القرار لأن محرك المخاطر رفض الصفقة، ودرجة التقييم لا تتجاوز قرار المخاطر."
        if blockers:
            return "WAIT", "يوجد مانع تحليلي: " + "؛ ".join(blockers)
        if rr < self.thresholds["min_rr"]:
            return "WAIT", f"نسبة العائد/المخاطرة {rr} أقل من الحد الأدنى {self.thresholds['min_rr']}"
        if score >= self.thresholds["buy"] and confidence >= self.thresholds["min_confidence"]:
            return "BUY", f"الدرجة {score} فوق حد الشراء {self.thresholds['buy']} ومحرك المخاطر وافق."
        if score >= self.thresholds["wait"]:
            return "WAIT", f"الدرجة {score} بين حد الانتظار وحد الشراء؛ لا تنفيذ الآن."
        return "REJECT", f"الدرجة {score} أقل من حد الانتظار {self.thresholds['wait']}."


def _avg(values: list) -> float:
    nums = [float(v) for v in values if v is not None]
    return sum(nums) / len(nums) if nums else 50.0
