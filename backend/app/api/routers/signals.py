"""دورة التداول والإشارات: تشغيل الدورة، قراءة الإشارات والقرارات، موافقة/رفض العميل."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...agents.execution import ExecutionAgent
from ...audit import log as audit
from ...db import get_db
from ...engines.orchestrator import TradingOrchestrator
from ...engines.paper import PaperTradingEngine
from ...marketdata.registry import get_provider
from ...models import AgentRun, CycleRun, Decision, RiskAssessment, Signal, User
from ...schemas import SignalActionIn
from ...security import get_current_user, require_trader
from ...services import platform_setting

router = APIRouter(tags=["signals"])


def signal_dict(s: Signal, decision: Decision | None = None, risk: RiskAssessment | None = None) -> dict:
    return {
        "id": s.id,
        "symbol": s.symbol,
        "company_name": s.company_name,
        "side": s.side,
        "current_price": s.current_price,
        "trend": s.trend,
        "opportunity_type": s.opportunity_type,
        "entry_price": s.entry_price,
        "stop_loss": s.stop_loss,
        "targets": s.targets,
        "risk_reward": s.risk_reward,
        "confidence": s.confidence,
        "quality_score": s.quality_score,
        "holding_period_days": s.holding_period_days,
        "reasons": s.reasons,
        "reasons_opposing": s.reasons_opposing,
        "invalidation": s.invalidation,
        "status": s.status,
        "mode": s.mode,
        "data_source": s.data_source,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "decision": None
        if not decision
        else {
            "action": decision.action,
            "score": decision.score,
            "grade": decision.grade,
            "components": decision.components,
            "weights": decision.weights,
            "blockers": decision.blockers,
            "reason_ar": decision.reason_ar,
        },
        "risk": None
        if not risk
        else {
            "verdict": risk.verdict,
            "approved_quantity": risk.approved_quantity,
            "risk_amount": risk.risk_amount,
            "risk_pct_of_capital": risk.risk_pct_of_capital,
            "portfolio_risk_pct": risk.portfolio_risk_pct,
            "checks": risk.checks,
            "reasons": risk.reasons,
        },
    }


@router.post("/cycles/run")
def run_cycle(trigger: str = "manual", db: Session = Depends(get_db), user: User = Depends(require_trader)):
    if not platform_setting(db, "platform_auto_trading_enabled", True):
        raise HTTPException(status.HTTP_423_LOCKED, "التداول الآلي موقوف على مستوى المنصة")
    provider = get_provider(platform_setting(db, "data_provider", "synthetic") or "synthetic")
    cycle = TradingOrchestrator(db, provider).run_cycle(user, trigger=trigger)
    return {
        "cycle_id": cycle.id,
        "status": cycle.status,
        "mode": cycle.mode,
        "summary": cycle.summary,
        "disclaimer_ar": "التنفيذ ورقي على بيانات موسومة. لا أوامر حقيقية ولا ضمان نتائج.",
    }


@router.get("/cycles")
def list_cycles(limit: int = Query(default=20, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(CycleRun)
        .filter(CycleRun.user_id == user.id)
        .order_by(CycleRun.started_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "cycles": [
            {
                "id": c.id,
                "mode": c.mode,
                "status": c.status,
                "trigger": c.trigger,
                "started_at": c.started_at.isoformat() if c.started_at else None,
                "finished_at": c.finished_at.isoformat() if c.finished_at else None,
                "summary": c.summary,
            }
            for c in rows
        ]
    }


@router.get("/cycles/{cycle_id}")
def cycle_detail(cycle_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cycle = db.get(CycleRun, cycle_id)
    if not cycle or (cycle.user_id != user.id and user.role != "admin"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الدورة غير موجودة")
    runs = db.query(AgentRun).filter(AgentRun.cycle_id == cycle.id).order_by(AgentRun.started_at).all()
    return {
        "cycle": {
            "id": cycle.id,
            "mode": cycle.mode,
            "status": cycle.status,
            "summary": cycle.summary,
            "started_at": cycle.started_at.isoformat() if cycle.started_at else None,
            "finished_at": cycle.finished_at.isoformat() if cycle.finished_at else None,
        },
        "agent_runs": [
            {
                "agent_code": r.agent_code,
                "status": r.status,
                "duration_ms": r.duration_ms,
                "rationale_ar": r.rationale_ar,
                "output": r.output,
                "data_sources": r.data_sources,
                "started_at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in runs
        ],
    }


@router.get("/signals")
def list_signals(status_filter: str | None = None, limit: int = Query(default=50, le=200),
                 latest_cycle_only: bool = True,
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Signal).filter(Signal.user_id == user.id)
    if status_filter:
        q = q.filter(Signal.status == status_filter)
    if latest_cycle_only:
        last = (
            db.query(Signal.cycle_id)
            .filter(Signal.user_id == user.id)
            .order_by(Signal.created_at.desc())
            .limit(1)
            .scalar()
        )
        if last:
            q = q.filter(Signal.cycle_id == last)
    rows = q.order_by(Signal.quality_score.desc(), Signal.created_at.desc()).limit(limit).all()
    return {"signals": [signal_dict(s, s.decision, s.risk) for s in rows]}


@router.get("/signals/{signal_id}")
def signal_detail(signal_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(Signal, signal_id)
    if not s or (s.user_id != user.id and user.role != "admin"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الإشارة غير موجودة")
    return signal_dict(s, s.decision, s.risk)


@router.post("/signals/{signal_id}/approve")
def approve_signal(signal_id: str, payload: SignalActionIn | None = None,
                   db: Session = Depends(get_db), user: User = Depends(require_trader)):
    s = db.get(Signal, signal_id)
    if not s or s.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الإشارة غير موجودة")
    if s.status != "new":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"حالة الإشارة {s.status} لا تسمح بالموافقة")
    risk = s.risk
    if not risk or risk.verdict == "REJECT":
        raise HTTPException(status.HTTP_409_CONFLICT, "محرك المخاطر رفض هذه الصفقة؛ لا يمكن تجاوزه")
    provider = get_provider(platform_setting(db, "data_provider", "synthetic") or "synthetic")
    paper = PaperTradingEngine(db, provider)
    res = ExecutionAgent(db, paper, provider).execute(
        user, s, risk.approved_quantity, risk.verdict, context="user_approval"
    )
    if res.status != "ok":
        s.status = "approved"
    audit(db, actor=f"user:{user.id}", action="signal.approve", user_id=user.id, entity="signal", entity_id=s.id,
          after={"execution_status": res.status, "blockers": res.blockers, "note": payload.note if payload else None})
    db.commit()
    return {"ok": res.status == "ok", "execution": res.as_dict(), "signal_status": s.status}


@router.post("/signals/{signal_id}/reject")
def reject_signal(signal_id: str, payload: SignalActionIn | None = None,
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(Signal, signal_id)
    if not s or s.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الإشارة غير موجودة")
    s.status = "rejected"
    audit(db, actor=f"user:{user.id}", action="signal.reject", user_id=user.id, entity="signal", entity_id=s.id,
          after={"note": payload.note if payload else None})
    db.commit()
    return {"ok": True, "signal_status": s.status}


@router.get("/agents/activity")
def agent_activity(limit: int = Query(default=50, le=200), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(AgentRun)
        .join(CycleRun, CycleRun.id == AgentRun.cycle_id)
        .filter(CycleRun.user_id == user.id)
        .order_by(AgentRun.started_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "activity": [
            {
                "id": r.id,
                "cycle_id": r.cycle_id,
                "agent_code": r.agent_code,
                "status": r.status,
                "duration_ms": r.duration_ms,
                "rationale_ar": r.rationale_ar,
                "output": r.output,
                "data_sources": r.data_sources,
                "at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in rows
        ]
    }
