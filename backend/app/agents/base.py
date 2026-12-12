"""الأساس المشترك لكل الوكلاء: نتيجة موحّدة قابلة للتدقيق."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentResult:
    agent_code: str
    status: str = "ok"  # ok | skipped | error
    score: float = 0.0  # 0..100
    metrics: dict[str, Any] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)
    opposing: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    data_sources: list[dict] = field(default_factory=list)
    rationale_ar: str = ""

    def as_dict(self) -> dict:
        return {
            "agent_code": self.agent_code,
            "status": self.status,
            "score": round(self.score, 2),
            "metrics": self.metrics,
            "reasons": self.reasons,
            "opposing": self.opposing,
            "blockers": self.blockers,
            "data_sources": self.data_sources,
            "rationale_ar": self.rationale_ar,
        }


def clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


AGENT_REGISTRY = {
    "market_intelligence": "وكيل ذكاء السوق",
    "technical": "وكيل التحليل الفني",
    "fundamental": "وكيل التحليل الأساسي",
    "news_sentiment": "وكيل الأخبار والمعنويات",
    "opportunity_scanner": "وكيل اكتشاف الفرص",
    "risk_management": "وكيل إدارة المخاطر (محرك حتمي مستقل)",
    "trading_decision": "وكيل قرار التداول (محرك تقييم)",
    "execution": "وكيل التنفيذ",
}
