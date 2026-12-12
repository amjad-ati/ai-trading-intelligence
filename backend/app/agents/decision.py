"""الوكيل السابع: قرار التداول — يحوّل مخرجات الوكلاء إلى إشارة منظمة، ثم يمرّرها لمحرك تقييم حتمي.

ممنوع أن يرسل أي نموذج لغوي أمرًا مباشرة: المخرج هنا بيانات منظمة (Signal) فقط،
والقرار النهائي من محرك تقييم + محرك مخاطر مستقل.
"""
from __future__ import annotations

from ..engines.scoring import COMPONENT_NAMES_AR, ScoringEngine
from .base import AgentResult


class TradingDecisionAgent:
    code = "trading_decision"

    def __init__(self, engine: ScoringEngine | None = None) -> None:
        self.engine = engine or ScoringEngine()

    def evaluate(self, candidate: dict, market_ctx: dict | None, *, risk_verdict: str) -> dict:
        components = self.engine.components_from(candidate, market_ctx)
        scored = self.engine.score(components)
        blockers = list(candidate["technical"].blockers) + list(candidate["fundamental"].blockers) + list(candidate["news"].blockers)
        action, reason = self.engine.decide(
            scored.score,
            risk_verdict=risk_verdict,
            blockers=blockers,
            rr=candidate.get("risk_reward", 0.0),
            confidence=scored.score,
        )
        supporting = candidate["technical"].reasons[:4] + candidate["fundamental"].reasons[:3] + candidate["news"].reasons[:2]
        opposing = candidate["technical"].opposing[:4] + candidate["fundamental"].opposing[:3] + candidate["news"].opposing[:2]
        return {
            "action": action,
            "score": scored.score,
            "grade": scored.grade,
            "components": components,
            "weights": scored.weights,
            "contribution": scored.contribution,
            "blockers": blockers,
            "reason_ar": reason,
            "supporting": supporting,
            "opposing": opposing,
            "component_names_ar": COMPONENT_NAMES_AR,
        }

    def report(self, decision: dict) -> AgentResult:
        return AgentResult(
            agent_code=self.code,
            score=decision["score"],
            metrics={k: decision[k] for k in ("action", "grade", "components", "weights", "contribution")},
            reasons=decision["supporting"],
            opposing=decision["opposing"],
            blockers=decision["blockers"],
            rationale_ar=decision["reason_ar"],
        )
