"""اختبارات محرك القرار: الأوزان قابلة للتعديل، والتقييم حتمي، ومحرك المخاطر له حق النقض."""
from types import SimpleNamespace

from app.agents.base import AgentResult
from app.agents.decision import TradingDecisionAgent
from app.engines.scoring import DEFAULT_WEIGHTS, ScoringEngine, normalize_weights


def candidate(tech=80, fund=70, news=60):
    technical = AgentResult(agent_code="technical", score=tech, reasons=["اختراق صاعد"], opposing=[],
                            metrics={"sub_scores": {"trend": 100, "momentum": 90, "rsi": 75, "macd": 80, "breakout": 100, "vwap": 80}})
    fundamental = AgentResult(agent_code="fundamental", score=fund, reasons=["نمو إيرادات"])
    news = AgentResult(agent_code="news_sentiment", score=news, metrics={"high_impact": False})
    return {
        "symbol": "2222",
        "company_name": "أرامكو السعودية",
        "sector": "الطاقة",
        "technical": technical,
        "fundamental": fundamental,
        "news": news,
        "adv_value_20d": 40_000_000.0,
        "volume_ratio": 1.6,
        "sector_change_pct": 1.0,
        "risk_reward": 2.0,
    }


def test_weights_are_normalized():
    w = normalize_weights(DEFAULT_WEIGHTS)
    assert abs(sum(w.values()) - 1.0) < 1e-6
    assert w["technical"] == 0.30


def test_score_is_weighted_average():
    engine = ScoringEngine()
    comps = {"technical": 100, "liquidity": 100, "trend_momentum": 100, "fundamental": 100,
             "news_sentiment": 100, "market_conditions": 100}
    assert engine.score(comps).score == 100.0
    comps_zero = {k: 0 for k in comps}
    assert engine.score(comps_zero).score == 0.0


def test_custom_weights_change_score():
    cand = candidate()
    base = TradingDecisionAgent(ScoringEngine()).evaluate(cand, {"regime": "neutral"}, risk_verdict="APPROVE")
    tech_heavy = TradingDecisionAgent(
        ScoringEngine(weights={"technical": 90, "liquidity": 2, "trend_momentum": 2, "fundamental": 2,
                               "news_sentiment": 2, "market_conditions": 2})
    ).evaluate(cand, {"regime": "neutral"}, risk_verdict="APPROVE")
    assert tech_heavy["score"] > base["score"]


def test_risk_veto_overrides_high_score():
    cand = candidate(tech=99, fund=99, news=99)
    d = TradingDecisionAgent().evaluate(cand, {"regime": "risk_on"}, risk_verdict="REJECT")
    assert d["action"] == "REJECT"
    assert "محرك المخاطر" in d["reason_ar"]


def test_grade_and_action_thresholds():
    engine = ScoringEngine()
    assert engine.score({k: 90 for k in DEFAULT_WEIGHTS}).grade == "A+"
    assert engine.score({k: 70 for k in DEFAULT_WEIGHTS}).grade == "B"
    assert engine.score({k: 30 for k in DEFAULT_WEIGHTS}).grade == "D"
    action, _ = engine.decide(30.0, risk_verdict="APPROVE", blockers=[], rr=2.0, confidence=30)
    assert action == "REJECT"
    action, _ = engine.decide(60.0, risk_verdict="APPROVE", blockers=[], rr=2.0, confidence=60)
    assert action == "WAIT"


def test_low_rr_blocks_buy():
    engine = ScoringEngine()
    action, reason = engine.decide(95.0, risk_verdict="APPROVE", blockers=[], rr=0.5, confidence=95)
    assert action == "WAIT"
    assert "العائد/المخاطرة" in reason


def test_blockers_prevent_buy():
    cand = candidate()
    cand["news"].blockers = ["يوجد خبر عالي التأثير: يتطلب مراجعة بشرية قبل التنفيذ الآلي"]
    d = TradingDecisionAgent().evaluate(cand, {"regime": "neutral"}, risk_verdict="APPROVE")
    assert d["action"] == "WAIT"
