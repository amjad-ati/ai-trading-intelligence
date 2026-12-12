"""خدمات مشتركة: الخطط، الاشتراكات، ملف المخاطر، إعدادات المنصة."""
from __future__ import annotations

from sqlalchemy.orm import Session

from .models import Plan, RiskProfile, Subscription, SystemSetting, User
from .utils import utcnow

PLAN_SEED = [
    {
        "code": "free",
        "name_ar": "مجاني",
        "name_en": "Free",
        "price_monthly": 0.0,
        "price_yearly": 0.0,
        "max_symbols": 5,
        "max_strategies": 1,
        "max_portfolios": 1,
        "allows_signals": False,
        "allows_paper_trading": False,
        "allows_autonomous": False,
        "allows_api_access": False,
        "sort_order": 1,
        "features": ["لوحة معلومات أساسية", "تحليل محدود", "مراقبة عدد محدود من الأسهم", "بيانات موسومة كمحاكاة"],
    },
    {
        "code": "professional",
        "name_ar": "احترافي",
        "name_en": "Professional",
        "price_monthly": 149.0,
        "price_yearly": 1490.0,
        "max_symbols": 20,
        "max_strategies": 2,
        "max_portfolios": 1,
        "allows_signals": True,
        "allows_paper_trading": True,
        "allows_autonomous": False,
        "allows_api_access": False,
        "sort_order": 2,
        "features": ["تحليل موسع", "إشارات تداول", "تداول ورقي", "تقارير أداء"],
    },
    {
        "code": "advanced",
        "name_ar": "متقدم",
        "name_en": "Advanced",
        "price_monthly": 399.0,
        "price_yearly": 3990.0,
        "max_symbols": 40,
        "max_strategies": 5,
        "max_portfolios": 3,
        "allows_signals": True,
        "allows_paper_trading": True,
        "allows_autonomous": False,
        "allows_api_access": False,
        "sort_order": 3,
        "features": ["استراتيجيات متعددة", "تحليل مخاطر متقدم", "تنبيهات ذكية", "إدارة محافظ متعددة"],
    },
    {
        "code": "autonomous",
        "name_ar": "تداول آلي",
        "name_en": "Autonomous",
        "price_monthly": 899.0,
        "price_yearly": 8990.0,
        "max_symbols": 80,
        "max_strategies": 10,
        "max_portfolios": 5,
        "allows_signals": True,
        "allows_paper_trading": True,
        "allows_autonomous": True,
        "allows_api_access": False,
        "sort_order": 4,
        "features": ["تداول آلي (ورقي في هذه المرحلة)", "إدارة مستمرة للمراكز", "حدود تشغيل قابلة للتخصيص", "تقارير متقدمة"],
    },
    {
        "code": "enterprise",
        "name_ar": "مؤسسي",
        "name_en": "Enterprise",
        "price_monthly": 2499.0,
        "price_yearly": 24990.0,
        "max_symbols": 200,
        "max_strategies": 50,
        "max_portfolios": 20,
        "allows_signals": True,
        "allows_paper_trading": True,
        "allows_autonomous": True,
        "allows_api_access": True,
        "sort_order": 5,
        "features": ["حسابات مؤسسية", "واجهات API", "لوحات تحكم مخصصة", "تكاملات خاصة"],
    },
]

DEFAULT_PLATFORM_SETTINGS = {
    "platform_auto_trading_enabled": {"value": True, "description": "مفتاح إيقاف التداول الآلي على مستوى المنصة"},
    "live_trading_enabled": {"value": False, "description": "التداول الحقيقي مقفول حتى استيفاء الترخيص والموافقات"},
    "data_provider": {"value": "synthetic", "description": "مزوّد بيانات السوق الحالي"},
}


def seed_plans(db: Session) -> list[Plan]:
    out = []
    for row in PLAN_SEED:
        plan = db.get(Plan, row["code"])
        if plan is None:
            plan = Plan(**row)
            db.add(plan)
        else:
            for k, v in row.items():
                setattr(plan, k, v)
        out.append(plan)
    db.flush()
    return out


def seed_settings(db: Session) -> None:
    for key, meta in DEFAULT_PLATFORM_SETTINGS.items():
        row = db.get(SystemSetting, key)
        if row is None:
            db.add(SystemSetting(key=key, value={"value": meta["value"]}, description=meta["description"]))
    db.flush()


def platform_setting(db: Session, key: str, default=None):
    row = db.get(SystemSetting, key)
    if row is None:
        return default
    return (row.value or {}).get("value", default)


def set_platform_setting(db: Session, key: str, value) -> SystemSetting:
    row = db.get(SystemSetting, key)
    if row is None:
        row = SystemSetting(key=key, value={"value": value})
        db.add(row)
    else:
        row.value = {"value": value}
    db.flush()
    return row


def ensure_risk_profile(db: Session, user: User, capital: float = 100_000.0) -> RiskProfile:
    if user.risk_profile:
        return user.risk_profile
    profile = RiskProfile(user_id=user.id, capital_allocated=capital)
    db.add(profile)
    db.flush()
    return profile


def ensure_subscription(db: Session, user: User, plan_code: str = "free") -> Subscription:
    if user.subscription:
        return user.subscription
    sub = Subscription(user_id=user.id, plan_code=plan_code, status="active")
    db.add(sub)
    db.flush()
    return sub


def plan_limits(db: Session, user: User) -> dict:
    plan = db.get(Plan, user.subscription.plan_code) if user.subscription else db.get(Plan, "free")
    if not plan:
        return {"max_symbols": 5, "allows_signals": False, "allows_paper_trading": False, "allows_autonomous": False, "allows_api_access": False}
    return {
        "code": plan.code,
        "name_ar": plan.name_ar,
        "max_symbols": plan.max_symbols,
        "max_strategies": plan.max_strategies,
        "max_portfolios": plan.max_portfolios,
        "allows_signals": plan.allows_signals,
        "allows_paper_trading": plan.allows_paper_trading,
        "allows_autonomous": plan.allows_autonomous,
        "allows_api_access": plan.allows_api_access,
        "price_monthly": plan.price_monthly,
        "price_yearly": plan.price_yearly,
    }


def touch_period(sub: Subscription) -> Subscription:
    if sub.current_period_end is None:
        sub.current_period_end = utcnow()
    return sub
