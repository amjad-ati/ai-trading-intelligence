"""منسّق دورة التداول: بيانات السوق ← تحليل ← فرص ← مخاطر ← قرار ← تنفيذ ← متابعة ← تقييم.

هذا هو المسار الوحيد المسموح للتنفيذ الآلي، ويمر إجباريًا عبر محرك المخاطر.
"""
from __future__ import annotations

import time
from statistics import pstdev

from sqlalchemy.orm import Session

from ..agents.base import AgentResult
from ..agents.decision import TradingDecisionAgent
from ..agents.execution import ExecutionAgent
from ..agents.fundamental import FundamentalAgent
from ..agents.market_intelligence import MarketIntelligenceAgent
from ..agents.news_sentiment import NewsSentimentAgent
from ..agents.opportunity import OpportunityScannerAgent
from ..agents.technical import TechnicalAgent
from ..audit import log as audit
from ..marketdata.base import MarketDataProvider
from ..marketdata.registry import resolve_provider
from ..models import (
    AgentRun,
    Alert,
    CycleRun,
    Decision,
    Position,
    RiskAssessment,
    RiskProfile,
    Signal,
    StrategyConfig,
    User,
)
from ..utils import utcnow
from .paper import PaperTradingEngine
from .risk import RiskEngine
from .scoring import DEFAULT_THRESHOLDS, DEFAULT_WEIGHTS, ScoringEngine


def _returns(bars) -> list[float]:
    out = []
    for prev, cur in zip(bars, bars[1:]):
        if prev.close:
            out.append(cur.close / prev.close - 1)
    return out


class TradingOrchestrator:
    def __init__(self, db: Session, provider: MarketDataProvider | None = None) -> None:
        self.db = db
        self.provider = provider or resolve_provider("synthetic")
        self.paper = PaperTradingEngine(db, self.provider)
        self.risk_engine = RiskEngine()

    # ------------------------------------------------------------------ الإعدادات
    def _strategy(self, user: User) -> StrategyConfig:
        cfg = (
            self.db.query(StrategyConfig)
            .filter(StrategyConfig.user_id == user.id, StrategyConfig.is_active.is_(True))
            .order_by(StrategyConfig.created_at.desc())
            .first()
        )
        if cfg:
            return cfg
        cfg = self.db.query(StrategyConfig).filter(StrategyConfig.user_id.is_(None), StrategyConfig.is_active.is_(True)).first()
        if cfg:
            return cfg
        cfg = StrategyConfig(
            user_id=None,
            name="الاستراتيجية الافتراضية للمنصة",
            weights=DEFAULT_WEIGHTS,
            thresholds=DEFAULT_THRESHOLDS,
            universe=[r["symbol"] for r in self.provider.universe()],
            timeframes=["1d"],
        )
        self.db.add(cfg)
        self.db.flush()
        return cfg

    def _universe(self, user: User, cfg: StrategyConfig) -> list[str]:
        plan_symbols = user.subscription.plan.max_symbols if user.subscription and user.subscription.plan else 5
        universe = list(cfg.universe or [r["symbol"] for r in self.provider.universe()])
        return universe[:plan_symbols]

    def _record_agent(self, cycle: CycleRun, result: AgentResult, started: float, input_summary: dict | None = None) -> None:
        self.db.add(
            AgentRun(
                cycle_id=cycle.id,
                agent_code=result.agent_code,
                status=result.status,
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary=input_summary or {},
                output=result.as_dict(),
                rationale_ar=result.rationale_ar,
                data_sources=result.data_sources,
            )
        )

    # ------------------------------------------------------------------ الدورة
    def run_cycle(self, user: User, trigger: str = "manual") -> CycleRun:
        profile: RiskProfile = user.risk_profile
        cfg = self._strategy(user)
        universe = self._universe(user, cfg)
        cycle = CycleRun(
            user_id=user.id,
            mode=profile.trading_mode if profile else "analysis",
            trigger=trigger,
            universe=universe,
            status="running",
        )
        self.db.add(cycle)
        self.db.flush()
        summary: dict = {"signals": 0, "executed": 0, "rejected": 0, "wait": 0, "agents": []}
        t0 = time.perf_counter()

        try:
            # 1) ذكاء السوق
            s = time.perf_counter()
            market = MarketIntelligenceAgent().run(self.provider, universe)
            self._record_agent(cycle, market, s, {"universe": len(universe)})
            summary["agents"].append(market.agent_code)
            summary["market"] = {
                "regime": market.metrics.get("regime"),
                "index_proxy_change_pct": market.metrics.get("index_proxy_change_pct"),
                "breadth": market.metrics.get("breadth"),
                "best_sectors": market.metrics.get("best_sectors", [])[:3],
            }

            # 2) فحص الفرص (يشمل الفني والأساسي والأخبار لكل سهم)
            s = time.perf_counter()
            scanner = OpportunityScannerAgent(min_daily_value=float(getattr(profile, "min_daily_value", 1_000_000.0)))
            opps = scanner.run(self.provider, universe, market.metrics)
            self._record_agent(cycle, opps, s, {"symbols": len(universe)})
            summary["agents"].extend(["technical", "fundamental", "news_sentiment", "opportunity_scanner"])
            summary["scanned"] = opps.metrics.get("scanned", 0)
            summary["no_real_opportunity"] = opps.metrics.get("candidates", 0) == 0
            candidates = getattr(opps, "_candidates", [])

            # 3) تقييم ومخاطر وقرار لكل مرشح
            decision_agent = TradingDecisionAgent(ScoringEngine(cfg.weights, cfg.thresholds))
            created: list[Signal] = []
            portfolio_state = self.paper.state(user)
            for cand in candidates:
                s = time.perf_counter()
                bars = self.provider.bars(cand["symbol"], "1d", 120)
                cand_returns = _returns(bars)
                returns_by_symbol = {
                    p["symbol"]: _returns(self.provider.bars(p["symbol"], "1d", 120)) for p in portfolio_state["open_positions"]
                }
                risk = self.risk_engine.assess(
                    profile=profile,
                    symbol=cand["symbol"],
                    sector=cand["sector"],
                    entry=cand["entry_price"],
                    stop_loss=cand["stop_loss"],
                    quantity=0,
                    portfolio={**portfolio_state, "adv_value": cand["adv_value_20d"]},
                    atr_pct=cand["technical"].metrics["setup"].get("atr_pct"),
                    spread_bps=abs(self.provider.quote(cand["symbol"]).ask - self.provider.quote(cand["symbol"]).bid)
                    / max(0.01, cand["entry_price"]) * 10_000,
                    news_high_impact=bool(cand["news"].metrics.get("high_impact")) and profile.block_high_news_risk,
                    returns_by_symbol=returns_by_symbol,
                    candidate_returns=cand_returns,
                )
                decision = decision_agent.evaluate(cand, market.metrics, risk_verdict=risk.verdict)

                for code, agent_res in (
                    ("technical", cand["technical"]),
                    ("fundamental", cand["fundamental"]),
                    ("news_sentiment", cand["news"]),
                ):
                    self._record_agent(cycle, agent_res, s, {"symbol": cand["symbol"]})
                self._record_agent(cycle, decision_agent.report(decision), s, {"symbol": cand["symbol"]})
                risk_res = AgentResult(
                    agent_code="risk_management",
                    status="ok",
                    score=0.0,
                    metrics={"verdict": risk.verdict, "approved_quantity": risk.approved_quantity,
                             "risk_amount": risk.risk_amount, "risk_pct_of_capital": risk.risk_pct_of_capital,
                             "portfolio_risk_pct": risk.portfolio_risk_pct,
                             "failed_checks": [c.code for c in risk.checks if c.status == "fail"],
                             "resized_checks": [c.code for c in risk.checks if c.status == "resize"]},
                    reasons=risk.reasons,
                    blockers=[c.detail_ar for c in risk.checks if c.status == "fail"],
                    data_sources=[self.provider.describe()],
                    rationale_ar=("قرار المخاطر: " + risk.verdict + " — " + "؛ ".join(risk.reasons)),
                )
                self._record_agent(cycle, risk_res, s, {"symbol": cand["symbol"]})

                # إشارة واحدة لكل رمز: لو فيه إشارة سارية لنفس الرمز، نحدّثها بدل ما نضيف صفًا جديدًا
                existing = (
                    self.db.query(Signal)
                    .filter(Signal.user_id == user.id, Signal.symbol == cand["symbol"], Signal.status == "new")
                    .order_by(Signal.created_at.desc())
                    .first()
                )
                signal = existing or Signal(user_id=user.id, cycle_id=cycle.id,
                    symbol=cand["symbol"],
                    company_name=cand["company_name"],
                    side="BUY",
                    current_price=cand["current_price"],
                    trend=cand["trend"],
                    opportunity_type=cand["opportunity_type"],
                    entry_price=cand["entry_price"],
                    stop_loss=cand["stop_loss"],
                    targets=cand["targets"],
                    risk_reward=cand["risk_reward"],
                    confidence=round(decision["score"], 2),
                    quality_score=round(decision["score"], 2),
                    holding_period_days=cand["holding_period_days"],
                    reasons=decision["supporting"],
                    reasons_opposing=decision["opposing"],
                    invalidation="إغلاق السعر تحت وقف الخسارة أو تغيّر الاتجاه اليومي",
                    status="new",
                    mode=cycle.mode,
                    data_source=self.provider.meta.code.upper() + ("_MOCK" if self.provider.meta.is_synthetic else ""),
                )
                if existing is not None:
                    signal.cycle_id = cycle.id
                    signal.current_price = cand["current_price"]
                    signal.entry_price = cand["entry_price"]
                    signal.stop_loss = cand["stop_loss"]
                    signal.targets = cand["targets"]
                    signal.risk_reward = cand["risk_reward"]
                    signal.confidence = round(decision["score"], 2)
                    signal.quality_score = round(decision["score"], 2)
                    signal.reasons = decision["supporting"]
                    signal.reasons_opposing = decision["opposing"]
                    signal.mode = cycle.mode
                    signal.status = "new"
                self.db.add(signal)
                self.db.flush()
                self.db.add(
                    Decision(
                        signal_id=signal.id,
                        user_id=user.id,
                        action=decision["action"],
                        score=decision["score"],
                        grade=decision["grade"],
                        components=decision["components"],
                        weights=decision["weights"],
                        blockers=decision["blockers"],
                        reason_ar=decision["reason_ar"],
                    )
                )
                self.db.add(
                    RiskAssessment(
                        signal_id=signal.id,
                        user_id=user.id,
                        verdict=risk.verdict,
                        approved_quantity=risk.approved_quantity,
                        risk_amount=risk.risk_amount,
                        risk_pct_of_capital=risk.risk_pct_of_capital,
                        portfolio_risk_pct=risk.portfolio_risk_pct,
                        checks=[c.as_dict() for c in risk.checks],
                        reasons=risk.reasons,
                    )
                )
                self.db.flush()
                created.append(signal)
                summary["signals"] += 1
                summary["agents"].extend(["trading_decision", "risk_management"])
                if decision["action"] == "REJECT":
                    summary["rejected"] += 1
                    signal.status = "rejected"
                elif decision["action"] == "WAIT":
                    summary["wait"] += 1

            # 4) التنفيذ الآلي (فقط في وضع التفويض الكامل وبعد موافقة المخاطر)
            exec_agent = ExecutionAgent(self.db, self.paper, self.provider)
            if profile and profile.trading_mode == "autonomous" and profile.auto_trading_enabled and not profile.kill_switch:
                for signal in created:
                    risk_row = signal.risk
                    if signal.status != "new" or not risk_row:
                        continue
                    s = time.perf_counter()
                    res = exec_agent.execute(user, signal, risk_row.approved_quantity, risk_row.verdict)
                    self._record_agent(cycle, res, s, {"signal_id": signal.id, "symbol": signal.symbol})
                    if res.status == "ok" and signal.status == "executed":
                        summary["executed"] += 1
                    elif res.blockers:
                        signal.status = "rejected"
                        summary.setdefault("execution_blocked", []).append({"symbol": signal.symbol, "reasons": res.blockers})

            # 5) متابعة المراكز: وقف خسارة / هدف
            closed = self.monitor_positions(user)
            summary["positions_closed"] = closed

            # 6) لقطة محفظة
            self.paper.snapshot(user)
            state = self.paper.state(user)
            summary["portfolio"] = {k: state[k] for k in ("equity", "cash", "market_value", "unrealized_pnl", "drawdown_pct", "open_positions_count")}

            cycle.status = "completed"
            cycle.summary = summary
            cycle.finished_at = utcnow()
            self.db.add(cycle)
            audit(self.db, actor="agent:orchestrator", action="cycle.completed", user_id=user.id,
                  entity="cycle_run", entity_id=cycle.id, after={"summary": {k: summary[k] for k in ("signals", "executed", "rejected", "wait")}})
            self.db.commit()
            return cycle
        except Exception as exc:  # pragma: no cover - مسار خطأ
            self.db.rollback()
            cycle = self.db.get(CycleRun, cycle.id)
            cycle.status = "failed"
            cycle.error = str(exc)
            cycle.finished_at = utcnow()
            self.db.add(cycle)
            self.db.commit()
            raise

    # ------------------------------------------------------------------ متابعة المراكز
    def monitor_positions(self, user: User) -> int:
        closed = 0
        positions = self.db.query(Position).filter(Position.user_id == user.id, Position.status == "open").all()
        for pos in positions:
            quote = self.provider.quote(pos.symbol)
            price = quote.price
            if pos.stop_price and price <= pos.stop_price:
                self.paper.close_position(user, pos.symbol, reason=f"تنفيذ وقف الخسارة عند {pos.stop_price}", price=price)
                self.db.add(Alert(user_id=user.id, level="warning", code="stop_loss_hit",
                                  message_ar=f"تم إغلاق {pos.symbol} لوصول السعر إلى وقف الخسارة.",
                                  payload={"symbol": pos.symbol, "price": price}))
                closed += 1
            elif pos.target_price and price >= pos.target_price:
                self.paper.close_position(user, pos.symbol, reason=f"تحقيق الهدف عند {pos.target_price}", price=price)
                self.db.add(Alert(user_id=user.id, level="info", code="target_hit",
                                  message_ar=f"تم إغلاق {pos.symbol} لتحقيق الهدف السعري.",
                                  payload={"symbol": pos.symbol, "price": price}))
                closed += 1
        if closed:
            self.db.flush()
        return closed
