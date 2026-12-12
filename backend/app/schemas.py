"""عقود الإدخال/الإخراج (Pydantic v2) — المرجع الرسمي لكل الـAPIs."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    locale: Literal["ar", "en"] = "ar"


class LoginIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: "UserOut"


class RefreshIn(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: str
    locale: str
    is_active: bool
    mfa_enabled: bool
    kyc_status: str
    suitability_status: str
    created_at: object | None = None


class UserUpdateIn(BaseModel):
    full_name: str | None = None
    locale: Literal["ar", "en"] | None = None
    phone: str | None = None
    mfa_enabled: bool | None = None


class RiskProfileIn(BaseModel):
    capital_allocated: float | None = Field(default=None, gt=0)
    max_risk_per_trade_pct: float | None = Field(default=None, gt=0, le=10)
    max_daily_loss_pct: float | None = Field(default=None, gt=0, le=50)
    max_weekly_loss_pct: float | None = Field(default=None, gt=0, le=50)
    max_drawdown_pct: float | None = Field(default=None, gt=0, le=90)
    max_open_positions: int | None = Field(default=None, ge=1, le=50)
    max_single_stock_pct: float | None = Field(default=None, gt=0, le=100)
    max_sector_pct: float | None = Field(default=None, gt=0, le=100)
    max_portfolio_risk_pct: float | None = Field(default=None, gt=0, le=50)
    max_correlation: float | None = Field(default=None, gt=0, le=1)
    min_daily_value: float | None = Field(default=None, ge=0)
    max_slippage_bps: float | None = Field(default=None, gt=0, le=500)
    allow_gap_risk: bool | None = None
    max_gap_pct: float | None = Field(default=None, gt=0, le=50)
    block_high_news_risk: bool | None = None
    max_holding_days: int | None = Field(default=None, ge=1, le=365)
    commission_bps: float | None = Field(default=None, ge=0, le=200)
    trading_mode: Literal["analysis", "approval", "autonomous"] | None = None
    auto_trading_enabled: bool | None = None


class KillSwitchIn(BaseModel):
    enabled: bool
    reason: str | None = Field(default=None, max_length=200)


class BrokerConnectIn(BaseModel):
    broker_code: Literal["mock"] = "mock"
    label: str = Field(default="حساب تداول", max_length=120)
    api_key: str = Field(min_length=6, max_length=200)
    api_secret: str | None = Field(default=None, max_length=200)


class OrderIn(BaseModel):
    symbol: str = Field(min_length=4, max_length=10)
    side: Literal["BUY", "SELL"]
    quantity: int = Field(gt=0, le=1_000_000)
    order_type: Literal["MARKET", "LIMIT"] = "LIMIT"
    limit_price: float | None = Field(default=None, gt=0)
    stop_loss: float | None = Field(default=None, gt=0)
    client_order_id: str | None = Field(default=None, max_length=64)


class SignalActionIn(BaseModel):
    note: str | None = Field(default=None, max_length=300)


class SubscriptionChangeIn(BaseModel):
    plan_code: Literal["free", "professional", "advanced", "autonomous", "enterprise"]
    billing_cycle: Literal["monthly", "yearly"] = "monthly"


class PlanUpdateIn(BaseModel):
    price_monthly: float | None = Field(default=None, ge=0)
    price_yearly: float | None = Field(default=None, ge=0)
    max_symbols: int | None = Field(default=None, ge=1)
    allows_signals: bool | None = None
    allows_paper_trading: bool | None = None
    allows_autonomous: bool | None = None
    allows_api_access: bool | None = None
    is_active: bool | None = None
    features: list[str] | None = None


class StrategyWeightsIn(BaseModel):
    weights: dict[str, float]
    thresholds: dict[str, float] | None = None


class AdminUserUpdateIn(BaseModel):
    role: Literal["admin", "trader", "viewer"] | None = None
    is_active: bool | None = None
    kyc_status: Literal["not_started", "pending", "verified", "rejected"] | None = None
    suitability_status: Literal["not_started", "pending", "verified", "rejected"] | None = None


class SettingIn(BaseModel):
    key: str
    value: object


TokenOut.model_rebuild()
