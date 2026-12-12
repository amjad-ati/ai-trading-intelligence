"""محرك التداول الورقي (Paper Trading) — دورة أوامر كاملة بأموال افتراضية وبيانات موسومة.

كل أمر يمر عبر طبقة الوسيط (MOCK حاليًا) وتُسجَّل كل خطوة: الأمر، التنفيذ،
المركز، قيد النقد، ولقطة المحفظة.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..brokers import BrokerError, OrderRequest, get_adapter
from ..marketdata.base import MarketDataProvider
from ..marketdata.registry import resolve_provider
from ..models import AccountLedger, BrokerAccount, Execution, Order, PortfolioSnapshot, Position, Trade, User
from ..utils import utcnow
from .metrics import equity_metrics, trade_metrics


@dataclass
class FillOutcome:
    order: Order
    position: Position | None
    message: str


class PaperTradingEngine:
    def __init__(self, db: Session, provider: MarketDataProvider | None = None, broker_code: str = "mock") -> None:
        self.db = db
        self.provider = provider or resolve_provider("synthetic")
        self.adapter = get_adapter(broker_code)

    # ------------------------------------------------------------------ الحساب
    def _adapter_ref(self, user_id: str) -> str:
        return "MOCK-" + hashlib.sha256(f"paper-{user_id}".encode()).hexdigest()[:8].upper()

    def ensure_account(self, user: User) -> BrokerAccount:
        account = (
            self.db.query(BrokerAccount)
            .filter(BrokerAccount.user_id == user.id, BrokerAccount.broker_code == "mock", BrokerAccount.environment == "paper")
            .first()
        )
        if account:
            ref = self._adapter_ref(user.id)
            open_positions = (
                self.db.query(Position)
                .filter(Position.user_id == user.id, Position.status == "open")
                .all()
            )
            payload = [
                {"symbol": pos.symbol, "quantity": pos.quantity, "avg_price": pos.avg_price,
                 "market_price": pos.market_price}
                for pos in open_positions
            ]
            hydrate = getattr(self.adapter, "hydrate", None)
            if callable(hydrate):
                # كل نسخة (instance) بتبدأ بذاكرة فاضية؛ نزامنها مع قاعدة البيانات قبل أي أمر
                hydrate(ref, account.cash_balance, payload)
            elif not self.adapter.verify_account(ref):
                self.adapter.connect_account(
                    {"api_key": f"paper-{user.id}", "initial_cash": account.cash_balance}, label=account.label
                )
            return account
        capital = float(getattr(user.risk_profile, "capital_allocated", 100_000.0) or 100_000.0)
        info = self.adapter.connect_account({"api_key": f"paper-{user.id}", "initial_cash": capital}, label="حساب تداول ورقي")
        account = BrokerAccount(
            user_id=user.id,
            broker_code="mock",
            label="حساب تداول ورقي (MOCK)",
            environment="paper",
            status="connected",
            credentials_enc=None,
            permissions=info["permissions"],
            account_number_masked=info["account_number_masked"],
            cash_balance=capital,
            last_sync_at=utcnow(),
        )
        self.db.add(account)
        self.db.flush()
        self.db.add(
            AccountLedger(user_id=user.id, entry_type="deposit", amount=capital, balance_after=capital,
                          reference=account.id, note="إيداع رأس المال المخصص للتداول الورقي")
        )
        self.db.flush()
        return account

    # ------------------------------------------------------------------ الحالة
    def _sector_of(self, symbol: str) -> str:
        for row in self.provider.universe():
            if row["symbol"] == symbol:
                return row.get("sector", "غير محدد")
        return "غير محدد"

    def _price_of(self, symbol: str) -> float:
        try:
            return float(self.provider.quote(symbol).price)
        except Exception:  # pragma: no cover - رمز غير موجود عند المزوّد
            return 0.0

    def _realized_since(self, user_id: str, since: dt.datetime) -> float:
        rows = self.db.query(Trade).filter(Trade.user_id == user_id, Trade.closed_at >= since).all()
        return round(sum(t.pnl for t in rows), 2)

    def state(self, user: User) -> dict:
        account = self.ensure_account(user)
        positions = (
            self.db.query(Position)
            .filter(Position.user_id == user.id, Position.status == "open")
            .all()
        )
        market_value = 0.0
        unrealized = 0.0
        pos_rows = []
        for p in positions:
            price = self._price_of(p.symbol) or p.market_price
            p.market_price = round(price, 4)
            p.unrealized_pnl = round((price - p.avg_price) * p.quantity, 2)
            market_value += price * p.quantity
            unrealized += p.unrealized_pnl
            pos_rows.append(
                {
                    "id": p.id,
                    "symbol": p.symbol,
                    "sector": p.sector,
                    "quantity": p.quantity,
                    "avg_price": round(p.avg_price, 2),
                    "market_price": round(price, 2),
                    "unrealized_pnl": p.unrealized_pnl,
                    "stop_price": p.stop_price,
                    "target_price": p.target_price,
                    "opened_at": p.opened_at.isoformat() if p.opened_at else None,
                    "is_paper": p.is_paper,
                }
            )
        cash = round(account.cash_balance, 2)
        equity = round(cash + market_value, 2)
        today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = today - dt.timedelta(days=today.weekday())
        peak_row = (
            self.db.query(PortfolioSnapshot)
            .filter(PortfolioSnapshot.user_id == user.id)
            .order_by(PortfolioSnapshot.equity.desc())
            .first()
        )
        capital = float(getattr(user.risk_profile, "capital_allocated", 100_000.0) or 100_000.0)
        peak = max([capital, equity, peak_row.equity if peak_row else 0.0])
        open_risk = sum(max(0.0, (p.market_price - (p.stop_price or p.avg_price)) * p.quantity) for p in positions)
        return {
            "account_id": account.id,
            "broker": "MOCK",
            "is_paper": True,
            "currency": "SAR",
            "capital_allocated": capital,
            "cash": cash,
            "market_value": round(market_value, 2),
            "equity": equity,
            "unrealized_pnl": round(unrealized, 2),
            "realized_pnl_today": self._realized_since(user.id, today),
            "realized_pnl_week": self._realized_since(user.id, week_start),
            "peak_equity": round(peak, 2),
            "drawdown_pct": round((peak - equity) / peak * 100, 2) if peak else 0.0,
            "exposure_pct": round(market_value / equity * 100, 2) if equity else 0.0,
            "open_positions": pos_rows,
            "open_positions_count": len(pos_rows),
            "open_risk_amount": round(open_risk, 2),
            "data_source": self.provider.describe(),
        }

    # ------------------------------------------------------------------ الأوامر
    def place_order(
        self,
        user: User,
        *,
        symbol: str,
        side: str,
        quantity: int,
        price: float | None = None,
        order_type: str = "LIMIT",
        signal_id: str | None = None,
        origin: str = "agent",
        slippage_bps: float | None = None,
        client_order_id: str | None = None,
        stop_price: float | None = None,
        target_price: float | None = None,
    ) -> FillOutcome:
        if quantity <= 0:
            raise ValueError("الكمية يجب أن تكون أكبر من صفر")
        if side not in {"BUY", "SELL"}:
            raise ValueError("اتجاه الأمر غير صالح")
        profile = user.risk_profile
        account = self.ensure_account(user)
        client_order_id = client_order_id or f"cli-{uuid.uuid4().hex}"
        if self.db.query(Order).filter(Order.client_order_id == client_order_id).first():
            raise ValueError("أمر مكرر: نفس معرف الأمر العميل موجود بالفعل")

        ref_price = price or self._price_of(symbol)
        if not ref_price:
            raise ValueError("لا يوجد سعر مرجعي لتنفيذ الأمر")
        slip = slippage_bps if slippage_bps is not None else min(20.0, float(getattr(profile, "max_slippage_bps", 50.0)) / 2)
        commission_bps = float(getattr(profile, "commission_bps", 15.5))

        order = Order(
            user_id=user.id,
            broker_account_id=account.id,
            signal_id=signal_id,
            client_order_id=client_order_id,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            limit_price=round(ref_price * (1.01 if side == "BUY" else 0.99), 2),
            status="new",
            is_paper=True,
            origin=origin,
        )
        self.db.add(order)
        self.db.flush()

        request = OrderRequest(
            account_ref=self._adapter_ref(user.id),
            client_order_id=client_order_id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            order_type=order_type,
            limit_price=order.limit_price,
            reference_price=ref_price,
            slippage_bps=slip,
            commission_bps=commission_bps,
        )
        try:
            result = self.adapter.place_order(request)
        except BrokerError as exc:
            order.status = "rejected"
            order.error = str(exc)
            self.db.flush()
            return FillOutcome(order, None, f"رُفض الأمر من الوسيط: {exc}")

        order.submitted_at = utcnow()
        order.broker_order_id = result.broker_order_id or None
        order.status = result.status
        if result.status == "submitted" and result.filled_quantity == 0:
            self.db.flush()
            return FillOutcome(order, None, "الأمر مُعلَّق لدى الوسيط (لم يُنفَّذ بعد)")

        order.filled_quantity = result.filled_quantity
        order.avg_fill_price = result.avg_fill_price
        order.fees = result.fees
        order.slippage_bps = result.slippage_bps
        order.filled_at = utcnow()
        self.db.add(
            Execution(
                order_id=order.id,
                user_id=user.id,
                quantity=result.filled_quantity,
                price=result.avg_fill_price,
                fees=result.fees,
                is_paper=True,
            )
        )
        value = result.avg_fill_price * result.filled_quantity
        position = self._apply_fill(user, account, order, value, result.fees, stop_price, target_price)
        self.db.flush()
        return FillOutcome(order, position, result.message or "تم التنفيذ")

    def _apply_fill(self, user, account, order: Order, value: float, fees: float, stop_price, target_price) -> Position:
        if order.side == "BUY":
            account.cash_balance = round(account.cash_balance - value - fees, 2)
            self.db.add(
                AccountLedger(user_id=user.id, entry_type="trade", amount=-(value + fees),
                              balance_after=account.cash_balance, reference=order.id,
                              note=f"شراء {order.quantity} {order.symbol}")
            )
            position = (
                self.db.query(Position)
                .filter(Position.user_id == user.id, Position.symbol == order.symbol, Position.status == "open")
                .first()
            )
            if position:
                total_qty = position.quantity + order.filled_quantity
                position.avg_price = round((position.avg_price * position.quantity + value) / total_qty, 4)
                position.quantity = total_qty
                position.market_price = order.avg_fill_price
                if stop_price:
                    position.stop_price = stop_price
                if target_price:
                    position.target_price = target_price
            else:
                position = Position(
                    user_id=user.id,
                    broker_account_id=account.id,
                    symbol=order.symbol,
                    sector=self._sector_of(order.symbol),
                    quantity=order.filled_quantity,
                    avg_price=round(order.avg_fill_price, 4),
                    market_price=order.avg_fill_price,
                    stop_price=stop_price,
                    target_price=target_price,
                    is_paper=True,
                    opened_at=utcnow(),
                )
                self.db.add(position)
            self.db.flush()
            return position

        position = (
            self.db.query(Position)
            .filter(Position.user_id == user.id, Position.symbol == order.symbol, Position.status == "open")
            .first()
        )
        if not position:
            raise ValueError("لا يوجد مركز مفتوح لهذا السهم")
        account.cash_balance = round(account.cash_balance + value - fees, 2)
        self.db.add(
            AccountLedger(user_id=user.id, entry_type="trade", amount=value - fees,
                          balance_after=account.cash_balance, reference=order.id,
                          note=f"بيع {order.quantity} {order.symbol}")
        )
        pnl = round((order.avg_fill_price - position.avg_price) * order.filled_quantity - fees, 2)
        position.realized_pnl = round(position.realized_pnl + pnl, 2)
        position.quantity -= order.filled_quantity
        position.market_price = order.avg_fill_price
        self.db.add(
            Trade(
                user_id=user.id,
                position_id=position.id,
                symbol=position.symbol,
                quantity=order.filled_quantity,
                entry_price=round(position.avg_price, 4),
                exit_price=round(order.avg_fill_price, 4),
                fees=fees,
                pnl=pnl,
                pnl_pct=round((order.avg_fill_price / position.avg_price - 1) * 100, 3) if position.avg_price else 0.0,
                entry_reason="إشارة تداول آلية",
                exit_reason=order.error or "إغلاق",
                opened_at=position.opened_at,
                is_paper=True,
            )
        )
        if position.quantity <= 0:
            position.quantity = 0
            position.status = "closed"
            position.closed_at = utcnow()
        self.db.flush()
        return position

    def close_position(self, user: User, symbol: str, reason: str = "إغلاق يدوي", price: float | None = None) -> FillOutcome:
        position = (
            self.db.query(Position)
            .filter(Position.user_id == user.id, Position.symbol == symbol, Position.status == "open")
            .first()
        )
        if not position:
            raise ValueError("لا يوجد مركز مفتوح بهذا الرمز")
        qty = position.quantity
        out = self.place_order(user, symbol=symbol, side="SELL", quantity=qty, price=price,
                               signal_id=None, origin="manual", client_order_id=f"close-{uuid.uuid4().hex}")
        if out.order.status == "filled":
            position.close_reason = reason
            self.db.flush()
        return out

    # ------------------------------------------------------------------ اللقطات والمقاييس
    def snapshot(self, user: User) -> PortfolioSnapshot:
        s = self.state(user)
        row = PortfolioSnapshot(
            user_id=user.id,
            equity=s["equity"],
            cash=s["cash"],
            market_value=s["market_value"],
            exposure_pct=s["exposure_pct"],
            drawdown_pct=s["drawdown_pct"],
            open_positions=s["open_positions_count"],
        )
        self.db.add(row)
        self.db.flush()
        return row

    def metrics(self, user: User, days: int = 90) -> dict:
        since = utcnow() - dt.timedelta(days=days)
        trades = self.db.query(Trade).filter(Trade.user_id == user.id, Trade.closed_at >= since).all()
        tm = trade_metrics([t.pnl for t in trades], [t.fees for t in trades])
        snaps = (
            self.db.query(PortfolioSnapshot)
            .filter(PortfolioSnapshot.user_id == user.id, PortfolioSnapshot.ts >= since)
            .order_by(PortfolioSnapshot.ts)
            .all()
        )
        em = equity_metrics([s.equity for s in snaps])
        orders = self.db.query(Order).filter(Order.user_id == user.id, Order.status == "filled").all()
        avg_slip = round(sum(o.slippage_bps for o in orders) / len(orders), 2) if orders else 0.0
        return {
            **tm,
            **em,
            "avg_slippage_bps": avg_slip,
            "period_days": days,
            "is_paper": True,
            "note_ar": "كل الأرقام من التداول الورقي على بيانات موسومة، وليست نتائج تداول حقيقي.",
        }
