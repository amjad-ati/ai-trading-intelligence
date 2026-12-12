"""مخطط قاعدة البيانات — كل الجداول والعلاقات.

قواعد ثابتة في التصميم:
* لا يوجد أي عمود لكلمة مرور وسيط؛ بيانات الاعتماد تُخزَّن مشفّرة في broker_accounts.credentials_enc.
* audit_logs سجل إلحاقي فقط (append-only) — لا يوجد أي مسار لتعديله أو حذفه عبر الـAPI.
* كل صف مالي (أمر/تنفيذ/مركز) يحمل is_paper لتوضيح البيئة، ولا يوجد مسار تنفيذ حقيقي في هذه المرحلة.
"""
from __future__ import annotations

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

from .utils import uid, utcnow

Base = declarative_base()


class TimestampMixin:
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


# --------------------------------------------------------------------------- مستخدمون وصلاحيات
class User(Base, TimestampMixin):
    __tablename__ = "users"
    id = Column(String(40), primary_key=True, default=lambda: uid("usr_"))
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(160), nullable=False, default="")
    phone = Column(String(40), nullable=True)
    role = Column(String(20), nullable=False, default="trader")  # admin | trader | viewer
    locale = Column(String(5), nullable=False, default="ar")
    is_active = Column(Boolean, nullable=False, default=True)
    mfa_enabled = Column(Boolean, nullable=False, default=False)
    failed_login_count = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime, nullable=True)
    last_login_at = Column(DateTime, nullable=True)
    # امتثال
    kyc_status = Column(String(20), nullable=False, default="not_started")  # not_started|pending|verified|rejected
    suitability_status = Column(String(20), nullable=False, default="not_started")
    risk_profile_answers = Column(JSON, nullable=True)

    subscription = relationship("Subscription", back_populates="user", uselist=False)
    risk_profile = relationship("RiskProfile", back_populates="user", uselist=False)
    broker_accounts = relationship("BrokerAccount", back_populates="user")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id = Column(String(40), primary_key=True, default=lambda: uid("rt_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)


# --------------------------------------------------------------------------- اشتراكات
class Plan(Base, TimestampMixin):
    __tablename__ = "plans"
    code = Column(String(30), primary_key=True)  # free|professional|advanced|autonomous|enterprise
    name_ar = Column(String(80), nullable=False)
    name_en = Column(String(80), nullable=False)
    price_monthly = Column(Float, nullable=False, default=0.0)  # ريال سعودي
    price_yearly = Column(Float, nullable=False, default=0.0)
    max_symbols = Column(Integer, nullable=False, default=10)
    max_strategies = Column(Integer, nullable=False, default=1)
    max_portfolios = Column(Integer, nullable=False, default=1)
    allows_signals = Column(Boolean, nullable=False, default=False)
    allows_paper_trading = Column(Boolean, nullable=False, default=False)
    allows_autonomous = Column(Boolean, nullable=False, default=False)
    allows_api_access = Column(Boolean, nullable=False, default=False)
    features = Column(JSON, nullable=False, default=list)
    is_active = Column(Boolean, nullable=False, default=True)
    sort_order = Column(Integer, nullable=False, default=0)


class Subscription(Base, TimestampMixin):
    __tablename__ = "subscriptions"
    id = Column(String(40), primary_key=True, default=lambda: uid("sub_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    plan_code = Column(String(30), ForeignKey("plans.code"), nullable=False, default="free")
    status = Column(String(20), nullable=False, default="active")  # active|past_due|canceled|trialing
    billing_cycle = Column(String(10), nullable=False, default="monthly")
    started_at = Column(DateTime, default=utcnow, nullable=False)
    current_period_end = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="subscription")
    plan = relationship("Plan")


# --------------------------------------------------------------------------- ملف المخاطر
class RiskProfile(Base, TimestampMixin):
    """ملف مخاطر مستقل لكل عميل — هو المرجع الوحيد لحدود محرك المخاطر."""

    __tablename__ = "risk_profiles"
    id = Column(String(40), primary_key=True, default=lambda: uid("rsk_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)

    capital_allocated = Column(Float, nullable=False, default=100_000.0)
    max_risk_per_trade_pct = Column(Float, nullable=False, default=1.0)
    max_daily_loss_pct = Column(Float, nullable=False, default=3.0)
    max_weekly_loss_pct = Column(Float, nullable=False, default=6.0)
    max_drawdown_pct = Column(Float, nullable=False, default=15.0)
    max_open_positions = Column(Integer, nullable=False, default=5)
    max_single_stock_pct = Column(Float, nullable=False, default=20.0)
    max_sector_pct = Column(Float, nullable=False, default=35.0)
    max_portfolio_risk_pct = Column(Float, nullable=False, default=6.0)
    max_correlation = Column(Float, nullable=False, default=0.8)
    min_daily_value = Column(Float, nullable=False, default=1_000_000.0)  # سيولة أدنى بالريال
    max_slippage_bps = Column(Float, nullable=False, default=50.0)
    allow_gap_risk = Column(Boolean, nullable=False, default=False)
    max_gap_pct = Column(Float, nullable=False, default=4.0)
    block_high_news_risk = Column(Boolean, nullable=False, default=True)
    max_holding_days = Column(Integer, nullable=False, default=20)
    commission_bps = Column(Float, nullable=False, default=15.5)  # عمولة افتراضية للتقدير
    trading_mode = Column(String(12), nullable=False, default="analysis")  # analysis|approval|autonomous
    auto_trading_enabled = Column(Boolean, nullable=False, default=False)
    kill_switch = Column(Boolean, nullable=False, default=False)
    kill_switch_reason = Column(String(255), nullable=True)
    kill_switch_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="risk_profile")


class StrategyConfig(Base, TimestampMixin):
    """أوزان محرك القرار وحدوده — قابلة للتعديل من الواجهة ومن لوحة الإدارة."""

    __tablename__ = "strategy_configs"
    id = Column(String(40), primary_key=True, default=lambda: uid("str_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)  # NULL = افتراضي المنصة
    name = Column(String(120), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    weights = Column(JSON, nullable=False)
    thresholds = Column(JSON, nullable=False)
    universe = Column(JSON, nullable=False, default=list)  # رموز الأسهم
    timeframes = Column(JSON, nullable=False, default=list)
    version = Column(Integer, nullable=False, default=1)
    notes = Column(Text, nullable=True)


# --------------------------------------------------------------------------- حسابات الوسطاء
class BrokerAccount(Base, TimestampMixin):
    __tablename__ = "broker_accounts"
    id = Column(String(40), primary_key=True, default=lambda: uid("brk_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    broker_code = Column(String(30), nullable=False)  # mock فقط متاح حاليًا
    label = Column(String(120), nullable=False, default="")
    environment = Column(String(10), nullable=False, default="paper")  # paper|live
    status = Column(String(20), nullable=False, default="pending")  # pending|connected|revoked|error
    # سر مشفّر (Fernet). لا يوجد عمود لكلمة مرور الوسيط إطلاقًا.
    credentials_enc = Column(Text, nullable=True)
    credentials_fingerprint = Column(String(64), nullable=True)
    permissions = Column(JSON, nullable=False, default=list)
    account_number_masked = Column(String(40), nullable=True)
    cash_balance = Column(Float, nullable=False, default=0.0)
    last_sync_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="broker_accounts")


# --------------------------------------------------------------------------- السوق
class Instrument(Base, TimestampMixin):
    __tablename__ = "instruments"
    symbol = Column(String(20), primary_key=True)  # 2222, 1120 ...
    name_ar = Column(String(160), nullable=False)
    name_en = Column(String(160), nullable=False, default="")
    market = Column(String(10), nullable=False, default="TASI")  # TASI|NOMU
    sector = Column(String(80), nullable=False, default="غير محدد")
    currency = Column(String(3), nullable=False, default="SAR")
    lot_size = Column(Integer, nullable=False, default=1)
    tick_size = Column(Float, nullable=False, default=0.01)
    is_active = Column(Boolean, nullable=False, default=True)


class PriceBar(Base):
    __tablename__ = "price_bars"
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), ForeignKey("instruments.symbol"), nullable=False)
    timeframe = Column(String(10), nullable=False, default="1d")
    ts = Column(DateTime, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    source = Column(String(40), nullable=False, default="SYNTHETIC_MOCK")
    __table_args__ = (
        UniqueConstraint("symbol", "timeframe", "ts", "source", name="uq_bar"),
        Index("ix_bars_symbol_tf_ts", "symbol", "timeframe", "ts"),
    )


class FundamentalSnapshot(Base):
    __tablename__ = "fundamental_snapshots"
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), ForeignKey("instruments.symbol"), nullable=False, index=True)
    as_of = Column(DateTime, nullable=False, default=utcnow)
    revenue_growth_pct = Column(Float, nullable=True)
    net_margin_pct = Column(Float, nullable=True)
    eps_growth_pct = Column(Float, nullable=True)
    debt_to_equity = Column(Float, nullable=True)
    free_cash_flow = Column(Float, nullable=True)
    pe = Column(Float, nullable=True)
    pb = Column(Float, nullable=True)
    dividend_yield_pct = Column(Float, nullable=True)
    sector_perf_pct = Column(Float, nullable=True)
    flags = Column(JSON, nullable=False, default=list)  # مخاطر أساسية مثل خسائر متكررة
    source = Column(String(40), nullable=False, default="SYNTHETIC_MOCK")


class NewsItem(Base):
    __tablename__ = "news_items"
    id = Column(String(40), primary_key=True, default=lambda: uid("nws_"))
    symbol = Column(String(20), nullable=True, index=True)
    title = Column(String(300), nullable=False)
    source = Column(String(120), nullable=False)
    source_type = Column(String(20), nullable=False, default="official")  # official|verified_media|rumor|unverified
    sentiment = Column(Float, nullable=False, default=0.0)  # -1..1
    impact = Column(String(10), nullable=False, default="low")  # low|medium|high
    url = Column(String(500), nullable=True)
    published_at = Column(DateTime, nullable=False, default=utcnow)
    is_synthetic = Column(Boolean, nullable=False, default=True)


# --------------------------------------------------------------------------- وكلاء ودورات
class CycleRun(Base):
    __tablename__ = "cycle_runs"
    id = Column(String(40), primary_key=True, default=lambda: uid("cyc_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    mode = Column(String(12), nullable=False, default="analysis")
    status = Column(String(20), nullable=False, default="running")  # running|completed|failed|blocked
    trigger = Column(String(20), nullable=False, default="manual")  # manual|scheduled
    started_at = Column(DateTime, default=utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    universe = Column(JSON, nullable=False, default=list)
    summary = Column(JSON, nullable=False, default=dict)
    error = Column(Text, nullable=True)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id = Column(String(40), primary_key=True, default=lambda: uid("agn_"))
    cycle_id = Column(String(40), ForeignKey("cycle_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_code = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="ok")  # ok|skipped|error
    started_at = Column(DateTime, default=utcnow, nullable=False)
    duration_ms = Column(Integer, nullable=False, default=0)
    input_summary = Column(JSON, nullable=False, default=dict)
    output = Column(JSON, nullable=False, default=dict)
    rationale_ar = Column(Text, nullable=True)
    data_sources = Column(JSON, nullable=False, default=list)


# --------------------------------------------------------------------------- إشارات وقرارات ومخاطر
class Signal(Base):
    __tablename__ = "signals"
    id = Column(String(40), primary_key=True, default=lambda: uid("sig_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    cycle_id = Column(String(40), ForeignKey("cycle_runs.id", ondelete="SET NULL"), nullable=True)
    symbol = Column(String(20), nullable=False)
    company_name = Column(String(160), nullable=False, default="")
    side = Column(String(4), nullable=False, default="BUY")  # BUY|SELL
    current_price = Column(Float, nullable=False)
    trend = Column(String(20), nullable=False, default="sideways")
    opportunity_type = Column(String(40), nullable=False, default="breakout")
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    targets = Column(JSON, nullable=False, default=list)
    risk_reward = Column(Float, nullable=False, default=0.0)
    confidence = Column(Float, nullable=False, default=0.0)  # 0..100
    quality_score = Column(Float, nullable=False, default=0.0)  # 0..100
    holding_period_days = Column(Integer, nullable=False, default=5)
    reasons = Column(JSON, nullable=False, default=list)
    reasons_opposing = Column(JSON, nullable=False, default=list)
    invalidation = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="new")  # new|approved|rejected|expired|executed
    mode = Column(String(12), nullable=False, default="analysis")
    data_source = Column(String(40), nullable=False, default="SYNTHETIC_MOCK")
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    decision = relationship("Decision", back_populates="signal", uselist=False)
    risk = relationship("RiskAssessment", back_populates="signal", uselist=False)


class Decision(Base):
    __tablename__ = "decisions"
    id = Column(String(40), primary_key=True, default=lambda: uid("dec_"))
    signal_id = Column(String(40), ForeignKey("signals.id", ondelete="CASCADE"), nullable=False, unique=True)
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(8), nullable=False)  # BUY|SELL|HOLD|WAIT|REJECT
    score = Column(Float, nullable=False, default=0.0)
    grade = Column(String(4), nullable=False, default="D")
    components = Column(JSON, nullable=False, default=dict)
    weights = Column(JSON, nullable=False, default=dict)
    blockers = Column(JSON, nullable=False, default=list)
    reason_ar = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    signal = relationship("Signal", back_populates="decision")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id = Column(String(40), primary_key=True, default=lambda: uid("ras_"))
    signal_id = Column(String(40), ForeignKey("signals.id", ondelete="CASCADE"), nullable=False, unique=True)
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    verdict = Column(String(10), nullable=False)  # APPROVE|RESIZE|REJECT
    approved_quantity = Column(Integer, nullable=False, default=0)
    risk_amount = Column(Float, nullable=False, default=0.0)
    risk_pct_of_capital = Column(Float, nullable=False, default=0.0)
    portfolio_risk_pct = Column(Float, nullable=False, default=0.0)
    checks = Column(JSON, nullable=False, default=list)
    reasons = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    signal = relationship("Signal", back_populates="risk")


# --------------------------------------------------------------------------- أوامر وتنفيذ
class Order(Base, TimestampMixin):
    __tablename__ = "orders"
    id = Column(String(40), primary_key=True, default=lambda: uid("ord_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    broker_account_id = Column(String(40), ForeignKey("broker_accounts.id", ondelete="SET NULL"), nullable=True)
    signal_id = Column(String(40), ForeignKey("signals.id", ondelete="SET NULL"), nullable=True)
    client_order_id = Column(String(64), nullable=False, unique=True)  # منع تكرار الأوامر
    symbol = Column(String(20), nullable=False)
    side = Column(String(4), nullable=False)  # BUY|SELL
    order_type = Column(String(10), nullable=False, default="LIMIT")  # MARKET|LIMIT
    quantity = Column(Integer, nullable=False)
    limit_price = Column(Float, nullable=True)
    filled_quantity = Column(Integer, nullable=False, default=0)
    avg_fill_price = Column(Float, nullable=False, default=0.0)
    fees = Column(Float, nullable=False, default=0.0)
    slippage_bps = Column(Float, nullable=False, default=0.0)
    status = Column(String(20), nullable=False, default="new")  # new|submitted|partially_filled|filled|canceled|rejected
    is_paper = Column(Boolean, nullable=False, default=True)
    submitted_at = Column(DateTime, nullable=True)
    filled_at = Column(DateTime, nullable=True)
    canceled_at = Column(DateTime, nullable=True)
    broker_order_id = Column(String(64), nullable=True)
    error = Column(Text, nullable=True)
    origin = Column(String(20), nullable=False, default="agent")  # agent|manual


class Execution(Base):
    __tablename__ = "executions"
    id = Column(String(40), primary_key=True, default=lambda: uid("exe_"))
    order_id = Column(String(40), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    fees = Column(Float, nullable=False, default=0.0)
    executed_at = Column(DateTime, default=utcnow, nullable=False)
    is_paper = Column(Boolean, nullable=False, default=True)


class Position(Base, TimestampMixin):
    __tablename__ = "positions"
    id = Column(String(40), primary_key=True, default=lambda: uid("pos_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    broker_account_id = Column(String(40), ForeignKey("broker_accounts.id", ondelete="SET NULL"), nullable=True)
    symbol = Column(String(20), nullable=False)
    sector = Column(String(80), nullable=False, default="غير محدد")
    quantity = Column(Integer, nullable=False, default=0)
    avg_price = Column(Float, nullable=False, default=0.0)
    market_price = Column(Float, nullable=False, default=0.0)
    stop_price = Column(Float, nullable=True)
    target_price = Column(Float, nullable=True)
    unrealized_pnl = Column(Float, nullable=False, default=0.0)
    realized_pnl = Column(Float, nullable=False, default=0.0)
    status = Column(String(10), nullable=False, default="open")  # open|closed
    is_paper = Column(Boolean, nullable=False, default=True)
    opened_at = Column(DateTime, default=utcnow, nullable=False)
    closed_at = Column(DateTime, nullable=True)
    close_reason = Column(String(120), nullable=True)
    __table_args__ = (Index("ix_pos_user_status", "user_id", "status"),)


class Trade(Base):
    """صفقة مغلقة — أساس كل التقارير والأداء."""

    __tablename__ = "trades"
    id = Column(String(40), primary_key=True, default=lambda: uid("trd_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    position_id = Column(String(40), ForeignKey("positions.id", ondelete="SET NULL"), nullable=True)
    symbol = Column(String(20), nullable=False)
    quantity = Column(Integer, nullable=False)
    entry_price = Column(Float, nullable=False)
    exit_price = Column(Float, nullable=False)
    fees = Column(Float, nullable=False, default=0.0)
    pnl = Column(Float, nullable=False, default=0.0)
    pnl_pct = Column(Float, nullable=False, default=0.0)
    entry_reason = Column(String(300), nullable=True)
    exit_reason = Column(String(300), nullable=True)
    opened_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, default=utcnow, nullable=False)
    is_paper = Column(Boolean, nullable=False, default=True)


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ts = Column(DateTime, default=utcnow, nullable=False)
    equity = Column(Float, nullable=False)
    cash = Column(Float, nullable=False)
    market_value = Column(Float, nullable=False, default=0.0)
    exposure_pct = Column(Float, nullable=False, default=0.0)
    drawdown_pct = Column(Float, nullable=False, default=0.0)
    open_positions = Column(Integer, nullable=False, default=0)


class AccountLedger(Base):
    """حركة النقد في حساب الورق — كل تغيير نقدي له قيد."""

    __tablename__ = "account_ledger"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ts = Column(DateTime, default=utcnow, nullable=False)
    entry_type = Column(String(20), nullable=False)  # deposit|withdraw|trade|fee|dividend
    amount = Column(Float, nullable=False)
    balance_after = Column(Float, nullable=False)
    reference = Column(String(60), nullable=True)
    note = Column(String(200), nullable=True)


# --------------------------------------------------------------------------- حوكمة وتدقيق
class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts = Column(DateTime, default=utcnow, nullable=False, index=True)
    user_id = Column(String(40), nullable=True, index=True)
    actor = Column(String(80), nullable=False, default="system")  # system|agent:<code>|user:<id>|admin:<id>
    action = Column(String(80), nullable=False, index=True)
    entity = Column(String(60), nullable=False, default="")
    entity_id = Column(String(60), nullable=True)
    before = Column(JSON, nullable=True)
    after = Column(JSON, nullable=True)
    ip = Column(String(45), nullable=True)
    request_id = Column(String(40), nullable=True)


class SystemSetting(Base, TimestampMixin):
    __tablename__ = "system_settings"
    key = Column(String(80), primary_key=True)
    value = Column(JSON, nullable=False, default=dict)
    description = Column(String(300), nullable=True)


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(String(40), primary_key=True, default=lambda: uid("alt_"))
    user_id = Column(String(40), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    level = Column(String(10), nullable=False, default="info")  # info|warning|critical
    code = Column(String(60), nullable=False)
    message_ar = Column(Text, nullable=False)
    payload = Column(JSON, nullable=False, default=dict)
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
