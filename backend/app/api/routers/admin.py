"""لوحة الإدارة: المستخدمون، الاشتراكات، الصلاحيات، الإعدادات، سجل التدقيق، الأوزان، إيقاف المنصة."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...agents.base import AGENT_REGISTRY
from ...audit import log as audit, serialize
from ...db import get_db
from ...engines.scoring import DEFAULT_THRESHOLDS, DEFAULT_WEIGHTS, normalize_weights
from ...models import AgentRun, AuditLog, CycleRun, Order, Plan, Signal, StrategyConfig, Subscription, Trade, User
from ...schemas import AdminUserUpdateIn, PlanUpdateIn, SettingIn, StrategyWeightsIn
from ...security import get_current_user, require_admin
from ...services import platform_setting, set_platform_setting
from ...utils import utcnow

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
def overview(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    users = db.query(User).count()
    active_subs = db.query(Subscription).filter(Subscription.status == "active").all()
    mrr = 0.0
    for s in active_subs:
        plan = db.get(Plan, s.plan_code)
        if plan:
            mrr += plan.price_monthly if s.billing_cycle == "monthly" else plan.price_yearly / 12
    return {
        "users": users,
        "active_subscriptions": len(active_subs),
        "mrr_estimate_sar": round(mrr, 2),
        "orders": db.query(Order).count(),
        "trades": db.query(Trade).count(),
        "signals": db.query(Signal).count(),
        "cycles": db.query(CycleRun).count(),
        "platform_auto_trading_enabled": platform_setting(db, "platform_auto_trading_enabled", True),
        "live_trading_enabled": platform_setting(db, "live_trading_enabled", False),
        "agents": [{"code": k, "name_ar": v} for k, v in AGENT_REGISTRY.items()],
        "revenue_note_ar": "تقدير الاشتراكات فقط من أسعار الخطط؛ لا توجد بوابة دفع مربوطة بعد.",
    }


@router.get("/users")
def list_users(limit: int = Query(default=50, le=200), db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    rows = db.query(User).order_by(User.created_at.desc()).limit(limit).all()
    return {
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "is_active": u.is_active,
                "kyc_status": u.kyc_status,
                "suitability_status": u.suitability_status,
                "plan_code": u.subscription.plan_code if u.subscription else None,
                "created_at": u.created_at.isoformat() if u.created_at else None,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
            for u in rows
        ]
    }


@router.patch("/users/{user_id}")
def update_user(user_id: str, payload: AdminUserUpdateIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "المستخدم غير موجود")
    before = {"role": user.role, "is_active": user.is_active, "kyc_status": user.kyc_status,
              "suitability_status": user.suitability_status}
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    audit(db, actor=f"admin:{admin.id}", action="admin.user_update", user_id=user.id, entity="user", entity_id=user.id,
          before=before, after=payload.model_dump(exclude_none=True))
    db.commit()
    return {"ok": True}


@router.get("/audit")
def audit_log(limit: int = Query(default=100, le=500), action: str | None = None,
              db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    rows = q.order_by(AuditLog.ts.desc()).limit(limit).all()
    return {"entries": [serialize(r) for r in rows], "note_ar": "سجل إلحاقي: لا يوجد أي مسار لتعديله أو حذفه."}


@router.get("/plans")
def admin_plans(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    rows = db.query(Plan).order_by(Plan.sort_order).all()
    return {"plans": [
        {"code": p.code, "name_ar": p.name_ar, "price_monthly": p.price_monthly, "price_yearly": p.price_yearly,
         "max_symbols": p.max_symbols, "allows_signals": p.allows_signals, "allows_paper_trading": p.allows_paper_trading,
         "allows_autonomous": p.allows_autonomous, "allows_api_access": p.allows_api_access, "features": p.features,
         "is_active": p.is_active}
        for p in rows
    ]}


@router.put("/plans/{code}")
def update_plan(code: str, payload: PlanUpdateIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    plan = db.get(Plan, code)
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الخطة غير موجودة")
    before = {"price_monthly": plan.price_monthly, "price_yearly": plan.price_yearly, "max_symbols": plan.max_symbols}
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(plan, k, v)
    audit(db, actor=f"admin:{admin.id}", action="admin.plan_update", entity="plan", entity_id=code, before=before,
          after=payload.model_dump(exclude_none=True))
    db.commit()
    return {"ok": True}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return {
        "platform_auto_trading_enabled": platform_setting(db, "platform_auto_trading_enabled", True),
        "live_trading_enabled": platform_setting(db, "live_trading_enabled", False),
        "data_provider": platform_setting(db, "data_provider", "synthetic"),
    }


@router.put("/settings")
def put_setting(payload: SettingIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if payload.key == "live_trading_enabled" and payload.value:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "التداول الحقيقي مقفول في هذه المرحلة: يحتاج ترخيصًا وموافقة وسيط واختبارات كاملة قبل التفعيل.",
        )
    before = platform_setting(db, payload.key)
    set_platform_setting(db, payload.key, payload.value)
    audit(db, actor=f"admin:{admin.id}", action="admin.setting_update", entity="system_setting", entity_id=payload.key,
          before={"value": before}, after={"value": payload.value})
    db.commit()
    return {"ok": True, "key": payload.key, "value": payload.value}


@router.get("/agents")
def agents_status(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    rows = (
        db.query(AgentRun.agent_code, func.count(AgentRun.id), func.avg(AgentRun.duration_ms))
        .group_by(AgentRun.agent_code)
        .all()
    )
    stats = {code: {"runs": int(count), "avg_ms": round(float(avg or 0), 1)} for code, count, avg in rows}
    return {
        "agents": [
            {"code": code, "name_ar": name, **stats.get(code, {"runs": 0, "avg_ms": 0})}
            for code, name in AGENT_REGISTRY.items()
        ]
    }


@router.get("/strategy")
def get_strategy(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    cfg = db.query(StrategyConfig).filter(StrategyConfig.user_id.is_(None)).first()
    if not cfg:
        return {"weights": DEFAULT_WEIGHTS, "thresholds": DEFAULT_THRESHOLDS, "version": None}
    return {"id": cfg.id, "name": cfg.name, "weights": cfg.weights, "thresholds": cfg.thresholds,
            "universe": cfg.universe, "version": cfg.version}


@router.put("/strategy")
def update_strategy(payload: StrategyWeightsIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    cfg = db.query(StrategyConfig).filter(StrategyConfig.user_id.is_(None)).first()
    if not cfg:
        cfg = StrategyConfig(user_id=None, name="الاستراتيجية الافتراضية للمنصة", weights=DEFAULT_WEIGHTS,
                             thresholds=DEFAULT_THRESHOLDS, universe=[])
        db.add(cfg)
        db.flush()
    if set(payload.weights) != set(DEFAULT_WEIGHTS):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"المكوّنات المطلوبة: {sorted(DEFAULT_WEIGHTS)}")
    before = {"weights": cfg.weights, "thresholds": cfg.thresholds, "version": cfg.version}
    cfg.weights = normalize_weights(payload.weights)
    if payload.thresholds:
        cfg.thresholds = {**DEFAULT_THRESHOLDS, **payload.thresholds}
    cfg.version += 1
    audit(db, actor=f"admin:{admin.id}", action="strategy.update", entity="strategy_config", entity_id=cfg.id,
          before=before, after={"weights": cfg.weights, "thresholds": cfg.thresholds, "version": cfg.version})
    db.commit()
    return {"ok": True, "version": cfg.version, "weights": cfg.weights, "thresholds": cfg.thresholds}


@router.get("/orders")
def admin_orders(limit: int = Query(default=100, le=500), db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    rows = db.query(Order).order_by(Order.created_at.desc()).limit(limit).all()
    return {
        "orders": [
            {"id": o.id, "user_id": o.user_id, "symbol": o.symbol, "side": o.side, "quantity": o.quantity,
             "status": o.status, "avg_fill_price": o.avg_fill_price, "is_paper": o.is_paper, "origin": o.origin,
             "created_at": o.created_at.isoformat() if o.created_at else None}
            for o in rows
        ]
    }


@router.post("/kill-switch")
def platform_kill_switch(enabled: bool = True, reason: str = "", db: Session = Depends(get_db),
                        admin: User = Depends(require_admin)):
    set_platform_setting(db, "platform_auto_trading_enabled", not enabled)
    audit(db, actor=f"admin:{admin.id}", action="admin.platform_kill_switch", entity="system_setting",
          entity_id="platform_auto_trading_enabled", after={"enabled": enabled, "reason": reason})
    db.commit()
    return {"ok": True, "platform_auto_trading_enabled": not enabled}
