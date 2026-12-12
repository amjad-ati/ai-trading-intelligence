"""ملف المخاطر لكل عميل + مفتاح إيقاف الطوارئ."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...audit import log as audit
from ...db import get_db
from ...models import Alert, RiskProfile, User
from ...schemas import KillSwitchIn, RiskProfileIn
from ...security import get_current_user
from ...services import ensure_risk_profile
from ...utils import utcnow

router = APIRouter(tags=["risk"])


def profile_dict(p: RiskProfile) -> dict:
    return {
        "capital_allocated": p.capital_allocated,
        "max_risk_per_trade_pct": p.max_risk_per_trade_pct,
        "max_daily_loss_pct": p.max_daily_loss_pct,
        "max_weekly_loss_pct": p.max_weekly_loss_pct,
        "max_drawdown_pct": p.max_drawdown_pct,
        "max_open_positions": p.max_open_positions,
        "max_single_stock_pct": p.max_single_stock_pct,
        "max_sector_pct": p.max_sector_pct,
        "max_portfolio_risk_pct": p.max_portfolio_risk_pct,
        "max_correlation": p.max_correlation,
        "min_daily_value": p.min_daily_value,
        "max_slippage_bps": p.max_slippage_bps,
        "allow_gap_risk": p.allow_gap_risk,
        "max_gap_pct": p.max_gap_pct,
        "block_high_news_risk": p.block_high_news_risk,
        "max_holding_days": p.max_holding_days,
        "commission_bps": p.commission_bps,
        "trading_mode": p.trading_mode,
        "auto_trading_enabled": p.auto_trading_enabled,
        "kill_switch": p.kill_switch,
        "kill_switch_reason": p.kill_switch_reason,
        "kill_switch_at": p.kill_switch_at.isoformat() if p.kill_switch_at else None,
    }


@router.get("/risk-profile")
def get_profile(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return profile_dict(ensure_risk_profile(db, user))


@router.put("/risk-profile")
def update_profile(payload: RiskProfileIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    profile = ensure_risk_profile(db, user)
    before = profile_dict(profile)
    data = payload.model_dump(exclude_none=True)
    if data.get("trading_mode") == "autonomous" and not (user.subscription and user.subscription.plan and user.subscription.plan.allows_autonomous):
        data["trading_mode"] = "approval"
        data["auto_trading_enabled"] = False
    for k, v in data.items():
        setattr(profile, k, v)
    if data.get("trading_mode") in {"analysis", "approval"}:
        profile.auto_trading_enabled = False
    audit(db, actor=f"user:{user.id}", action="risk_profile.update", user_id=user.id, entity="risk_profile",
          entity_id=profile.id, before=before, after=data)
    db.commit()
    return profile_dict(profile)


@router.post("/risk-profile/kill-switch")
def kill_switch(payload: KillSwitchIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    profile = ensure_risk_profile(db, user)
    profile.kill_switch = payload.enabled
    profile.kill_switch_reason = payload.reason
    profile.kill_switch_at = utcnow() if payload.enabled else None
    if payload.enabled:
        profile.auto_trading_enabled = False
        db.add(Alert(user_id=user.id, level="critical", code="kill_switch",
                     message_ar="تم تفعيل إيقاف الطوارئ وإيقاف التداول الآلي.", payload={"reason": payload.reason}))
    audit(db, actor=f"user:{user.id}", action="risk_profile.kill_switch", user_id=user.id, entity="risk_profile",
          entity_id=profile.id, after={"enabled": payload.enabled, "reason": payload.reason})
    db.commit()
    return profile_dict(profile)
