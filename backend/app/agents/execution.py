"""الوكيل الثامن: التنفيذ — لا يمر أمر إلا بعد اجتياز كل الفحوصات، وأي فشل يعني لا تنفيذ."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from ..config import settings
from ..engines.paper import PaperTradingEngine
from ..marketdata.base import MarketDataProvider
from ..models import Order, Position, Signal, User
from ..utils import utcnow
from .base import AgentResult

MAX_QUOTE_AGE_SECONDS = 60 * 60 * 24 * 5


class ExecutionAgent:
    code = "execution"

    def __init__(self, db: Session, paper: PaperTradingEngine, provider: MarketDataProvider) -> None:
        self.db = db
        self.paper = paper
        self.provider = provider

    def pre_trade_checks(
        self,
        user: User,
        signal: Signal,
        approved_quantity: int,
        risk_verdict: str,
        context: str = "auto",
    ) -> tuple[bool, list[dict]]:
        checks: list[dict] = []

        def add(code, ok, detail):
            checks.append({"code": code, "ok": ok, "detail_ar": detail})
            return ok

        profile = user.risk_profile
        plan_code = user.subscription.plan_code if user.subscription else "free"
        if context == "user_approval":
            # في وضع الموافقة: العميل هو من فوّض هذا الأمر تحديدًا
            authorized = bool(profile and profile.trading_mode in {"approval", "autonomous"})
            detail = "موافقة صريحة من العميل على هذه الصفقة" if authorized else "الوضع الحالي لا يسمح بالتنفيذ بموافقة العميل"
        else:
            authorized = bool(profile and profile.auto_trading_enabled and profile.trading_mode == "autonomous")
            detail = "تفويض التداول الآلي مفعّل" if authorized else "التداول الآلي غير مفعّل لهذا الحساب"
        add("authorization", authorized, detail)
        add("kill_switch", not bool(profile and profile.kill_switch), "مفتاح إيقاف الطوارئ غير مفعّل")
        plan = user.subscription.plan if user.subscription else None
        plan_ok = bool(
            plan
            and (
                (context == "user_approval" and (plan.allows_paper_trading or plan.allows_autonomous))
                or (context == "auto" and plan.allows_autonomous)
            )
        )
        add("plan", plan_ok, f"الاشتراك الحالي: {plan_code}")
        add("live_disabled", not settings.live_trading_enabled, "التداول الحقيقي مقفول في هذه المرحلة: التنفيذ ورقي فقط")
        add("risk_passed", risk_verdict in {"APPROVE", "RESIZE"}, f"قرار محرك المخاطر: {risk_verdict}")
        add("quantity", approved_quantity > 0, f"الكمية المعتمدة: {approved_quantity}")

        quote = self.provider.quote(signal.symbol)
        age = (utcnow() - quote.ts.replace(tzinfo=None)).total_seconds() if quote.ts else 0
        add("data_freshness", age <= MAX_QUOTE_AGE_SECONDS, f"عمر آخر سعر {int(age)} ثانية")

        account = self.paper.ensure_account(user)
        add("broker_session", self.paper.adapter.verify_account(self.paper._adapter_ref(user.id)),
            f"جلسة الوسيط ({self.paper.adapter.code}) متاحة")
        needed = quote.price * approved_quantity * 1.01
        add("cash", account.cash_balance >= needed,
            f"نقد متاح {round(account.cash_balance,2)} مقابل {round(needed,2)} مطلوبة")
        existing = (
            self.db.query(Position)
            .filter(Position.user_id == user.id, Position.symbol == signal.symbol, Position.status == "open")
            .first()
        )
        add("duplicate_position", existing is None or existing.quantity == 0,
            "لا يوجد مركز مفتوح مسبقًا في نفس السهم" if not existing else "يوجد مركز مفتوح مسبقًا")
        return all(c["ok"] for c in checks), checks

    def execute(
        self, user: User, signal: Signal, approved_quantity: int, risk_verdict: str, context: str = "auto"
    ) -> AgentResult:
        ok, checks = self.pre_trade_checks(user, signal, approved_quantity, risk_verdict, context=context)
        res = AgentResult(agent_code=self.code, metrics={"checks": checks})
        if not ok:
            failed = [c["detail_ar"] for c in checks if not c["ok"]]
            res.status = "skipped"
            res.blockers = failed
            res.rationale_ar = "لم يُنفَّذ الأمر: فشل فحص " + "؛ ".join(failed)
            return res

        client_order_id = f"sig-{signal.id}-{uuid.uuid4().hex[:6]}"
        try:
            outcome = self.paper.place_order(
                user,
                symbol=signal.symbol,
                side="BUY",
                quantity=approved_quantity,
                price=signal.entry_price,
                signal_id=signal.id,
                origin="agent",
                client_order_id=client_order_id,
                stop_price=signal.stop_loss,
                target_price=signal.targets[0] if signal.targets else None,
            )
        except ValueError as exc:
            res.status = "error"
            res.blockers = [str(exc)]
            res.rationale_ar = f"تعذّر التنفيذ: {exc}"
            return res

        order: Order = outcome.order
        res.metrics.update(
            {
                "order_id": order.id,
                "status": order.status,
                "filled_quantity": order.filled_quantity,
                "avg_fill_price": order.avg_fill_price,
                "fees": order.fees,
                "slippage_bps": order.slippage_bps,
                "broker": self.paper.adapter.code,
                "is_paper": order.is_paper,
            }
        )
        if order.status == "filled":
            signal.status = "executed"
            res.rationale_ar = (
                f"نُفِّذ أمر شراء {order.filled_quantity} سهم {signal.symbol} بمتوسط {order.avg_fill_price} "
                f"عبر وسيط {self.paper.adapter.code} (ورقي)."
            )
        else:
            res.status = "skipped"
            res.blockers = [order.error or "الأمر لم يُنفَّذ"]
            res.rationale_ar = outcome.message
        return res
