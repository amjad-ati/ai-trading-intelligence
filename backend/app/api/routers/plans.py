"""الاشتراكات والخطط — الأسعار والميزات قابلة للتعديل من لوحة الإدارة."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...audit import log as audit
from ...db import get_db
from ...models import Plan, Subscription, User
from ...schemas import SubscriptionChangeIn
from ...security import get_current_user
from ...services import ensure_subscription, plan_limits
from ...utils import utcnow

router = APIRouter(tags=["subscriptions"])


def plan_dict(p: Plan) -> dict:
    return {
        "code": p.code,
        "name_ar": p.name_ar,
        "name_en": p.name_en,
        "price_monthly": p.price_monthly,
        "price_yearly": p.price_yearly,
        "max_symbols": p.max_symbols,
        "max_strategies": p.max_strategies,
        "max_portfolios": p.max_portfolios,
        "allows_signals": p.allows_signals,
        "allows_paper_trading": p.allows_paper_trading,
        "allows_autonomous": p.allows_autonomous,
        "allows_api_access": p.allows_api_access,
        "features": p.features,
        "is_active": p.is_active,
    }


@router.get("/plans")
def list_plans(db: Session = Depends(get_db)):
    rows = db.query(Plan).order_by(Plan.sort_order).all()
    return {"plans": [plan_dict(p) for p in rows]}


@router.get("/subscription")
def my_subscription(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    sub = ensure_subscription(db, user)
    plan = db.get(Plan, sub.plan_code)
    return {
        "plan_code": sub.plan_code,
        "status": sub.status,
        "billing_cycle": sub.billing_cycle,
        "started_at": sub.started_at.isoformat() if sub.started_at else None,
        "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
        "plan": plan_dict(plan) if plan else None,
        "limits": plan_limits(db, user),
        "billing_note_ar": "تغيير الخطة هنا يسجّل الاشتراك فقط. لا توجد بوابة دفع مربوطة بعد، ولا يُفعّل أي نشاط مالي منظم بمجرد الاشتراك.",
    }


@router.post("/subscription/change")
def change_subscription(payload: SubscriptionChangeIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    plan = db.get(Plan, payload.plan_code)
    if not plan or not plan.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الخطة غير متاحة")
    sub: Subscription = ensure_subscription(db, user)
    before = {"plan_code": sub.plan_code, "billing_cycle": sub.billing_cycle}
    sub.plan_code = payload.plan_code
    sub.billing_cycle = payload.billing_cycle
    sub.current_period_end = utcnow()
    if sub.plan_code not in {"autonomous", "enterprise"} and user.risk_profile:
        user.risk_profile.auto_trading_enabled = False
        if user.risk_profile.trading_mode == "autonomous":
            user.risk_profile.trading_mode = "approval"
    audit(db, actor=f"user:{user.id}", action="subscription.change", user_id=user.id, entity="subscription",
          entity_id=sub.id, before=before, after={"plan_code": sub.plan_code, "billing_cycle": sub.billing_cycle})
    db.commit()
    return {"ok": True, "plan_code": sub.plan_code, "limits": plan_limits(db, user)}
