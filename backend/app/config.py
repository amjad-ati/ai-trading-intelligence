"""إعدادات المنصة — كل القيم من متغيرات البيئة مع افتراضيات آمنة للتطوير فقط."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _env_bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = "AI Trading Intelligence"
    environment: str = _env("ATI_ENV", "development")  # development | staging | production
    # قاعدة البيانات: SQLite للتطوير/الاختبار، Postgres في Docker
    database_url: str = _env("ATI_DATABASE_URL", "sqlite:///./ati.db")
    redis_url: str = _env("ATI_REDIS_URL", "")
    jwt_secret: str = _env("ATI_JWT_SECRET", "dev-only-change-me")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = int(_env("ATI_ACCESS_TOKEN_MINUTES", "120"))
    refresh_token_days: int = int(_env("ATI_REFRESH_TOKEN_DAYS", "14"))
    # مفتاح تشفير أسرار الوسطاء (Fernet). في الإنتاج يجب أن يأتي من مدير أسرار.
    secrets_key: str = _env("ATI_SECRETS_KEY", "")
    # حسابات الدخول الأساسية (تُقرأ من البيئة) — تُقبل حتى لو قاعدة البيانات جديدة/مؤقتة
    admin_email: str = _env("ATI_ADMIN_EMAIL", "admin@ati.local")
    admin_password: str = _env("ATI_ADMIN_PASSWORD", "")
    demo_email: str = _env("ATI_DEMO_EMAIL", "demo@ati.local")
    demo_password: str = _env("ATI_DEMO_PASSWORD", "")
    # حماية أساسية
    max_login_attempts: int = int(_env("ATI_MAX_LOGIN_ATTEMPTS", "10"))
    login_lock_minutes: int = int(_env("ATI_LOGIN_LOCK_MINUTES", "15"))
    rate_limit_per_minute: int = int(_env("ATI_RATE_LIMIT_PER_MINUTE", "240"))
    # مفتاح تشغيل التداول الحقيقي: مقفول دائمًا في هذه المرحلة
    live_trading_enabled: bool = _env_bool("ATI_LIVE_TRADING_ENABLED", False)
    # LLM اختياري: لا يرسل أوامر، فقط نصوص تفسيرية. معطّل افتراضيًا.
    llm_enabled: bool = _env_bool("ATI_LLM_ENABLED", False)
    llm_api_key: str = _env("ATI_LLM_API_KEY", "")
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in _env(
                "ATI_CORS_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000",
            ).split(",")
            if o.strip()
        )
    )

    @property
    def is_test(self) -> bool:
        return self.environment == "test"


settings = Settings()

ROOT = Path(__file__).resolve().parent.parent
