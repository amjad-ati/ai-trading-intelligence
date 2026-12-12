"""تهيئة البيانات الأساسية: الخطط، الإعدادات، الأسهم، الاستراتيجية الافتراضية، وحسابات تجريبية موسومة."""
from __future__ import annotations

import os

from sqlalchemy.orm import Session

from .engines.scoring import DEFAULT_THRESHOLDS, DEFAULT_WEIGHTS
from .marketdata.registry import get_provider
from .models import Instrument, StrategyConfig, User
from .security import hash_password
from .services import ensure_risk_profile, ensure_subscription, seed_plans, seed_settings
from .utils import utcnow

ADMIN_EMAIL = os.environ.get("ATI_ADMIN_EMAIL", "admin@ati.local")
ADMIN_PASSWORD = os.environ.get("ATI_ADMIN_PASSWORD", "Admin#2026")
DEMO_EMAIL = os.environ.get("ATI_DEMO_EMAIL", "demo@ati.local")
DEMO_PASSWORD = os.environ.get("ATI_DEMO_PASSWORD", "Demo#2026")


def seed_instruments(db: Session) -> int:
    provider = get_provider("synthetic")
    count = 0
    for row in provider.universe():
        inst = db.get(Instrument, row["symbol"])
        if inst is None:
            db.add(
                Instrument(
                    symbol=row["symbol"],
                    name_ar=row["name_ar"],
                    name_en=row["symbol"],
                    market=row["market"],
                    sector=row["sector"],
                )
            )
            count += 1
    db.flush()
    return count


def seed_strategy(db: Session) -> StrategyConfig:
    cfg = db.query(StrategyConfig).filter(StrategyConfig.user_id.is_(None)).first()
    if cfg:
        return cfg
    cfg = StrategyConfig(
        user_id=None,
        name="الاستراتيجية الافتراضية للمنصة",
        weights=DEFAULT_WEIGHTS,
        thresholds=DEFAULT_THRESHOLDS,
        universe=[r["symbol"] for r in get_provider("synthetic").universe()],
        timeframes=["1d"],
        notes="أوزان المواصفة الافتراضية. تحتاج اختبارًا تاريخيًا قبل الاعتماد على أي تشغيل حقيقي.",
    )
    db.add(cfg)
    db.flush()
    return cfg


def seed_users(db: Session) -> dict:
    out = {}
    admin = db.query(User).filter(User.email == ADMIN_EMAIL).first()
    if admin is None:
        admin = User(
            email=ADMIN_EMAIL,
            password_hash=hash_password(ADMIN_PASSWORD),
            full_name="مدير المنصة",
            role="admin",
            kyc_status="verified",
            suitability_status="verified",
        )
        db.add(admin)
        db.flush()
        ensure_subscription(db, admin, "enterprise")
        ensure_risk_profile(db, admin, 100_000)
    out["admin"] = admin

    demo = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if demo is None:
        demo = User(
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            full_name="حساب تجريبي",
            role="trader",
            kyc_status="verified",
            suitability_status="verified",
        )
        db.add(demo)
        db.flush()
        sub = ensure_subscription(db, demo, "autonomous")
        sub.current_period_end = utcnow().replace(year=utcnow().year + 1)
        profile = ensure_risk_profile(db, demo, 250_000)
        profile.trading_mode = "autonomous"
        profile.auto_trading_enabled = True
    out["demo"] = demo
    db.flush()
    return out


def run_seed(db: Session) -> dict:
    seed_plans(db)
    seed_settings(db)
    instruments = seed_instruments(db)
    cfg = seed_strategy(db)
    users = seed_users(db)
    db.commit()
    return {
        "plans": 5,
        "instruments_created": instruments,
        "strategy": cfg.name,
        "admin": users["admin"].email,
        "demo": users["demo"].email,
    }
