"""Mock Broker Adapter — وسيط محاكاة كامل لدورة الأوامر، بدون أي أموال أو اتصال خارجي.

كل استجابة تحمل broker="MOCK". يستخدم لتطوير المنصة واختبارها فقط.
"""
from __future__ import annotations

import hashlib
import threading
from datetime import datetime

from .base import BrokerAdapter, BrokerError, OrderRequest, OrderResult


class MockBrokerAdapter(BrokerAdapter):
    code = "mock"
    display_name_ar = "وسيط محاكاة (MOCK)"
    is_mock = True
    supports_live = False

    def __init__(self, starting_cash: float = 100_000.0) -> None:
        self.starting_cash = starting_cash
        self._accounts: dict[str, dict] = {}
        self._orders: dict[str, dict] = {}
        self._idempotency: dict[str, str] = {}
        self._lock = threading.Lock()
        self.fail_next_connection = False

    def connect_account(self, credentials: dict, label: str = "") -> dict:
        if self.fail_next_connection:
            self.fail_next_connection = False
            raise BrokerError("تعذّر الاتصال بالوسيط (محاكاة فشل اتصال)")
        api_key = str(credentials.get("api_key", ""))
        if not api_key:
            raise BrokerError("بيانات الاعتماد غير مكتملة")
        account_ref = "MOCK-" + hashlib.sha256(api_key.encode()).hexdigest()[:8].upper()
        with self._lock:
            self._accounts.setdefault(
                account_ref,
                {
                    "account_ref": account_ref,
                    "label": label,
                    "cash": float(credentials.get("initial_cash", self.starting_cash)),
                    "positions": {},
                    "created_at": datetime.utcnow().isoformat(),
                    "connected": True,
                },
            )
        return {
            "broker": "MOCK",
            "account_ref": account_ref,
            "account_number_masked": "****" + account_ref[-4:],
            "permissions": ["read_balance", "read_positions", "place_order", "cancel_order", "fetch_executions"],
            "balance": self.fetch_balance(account_ref),
            "verified": True,
        }

    def hydrate(self, account_ref: str, cash: float, positions: list[dict]) -> None:
        """يزامن ذاكرة الوسيط مع قاعدة البيانات (مهم في التشغيل بلا حالة/serverless)."""
        with self._lock:
            acct = self._accounts.get(account_ref)
            if acct is None:
                acct = {
                    "account_ref": account_ref,
                    "label": "حساب تداول ورقي",
                    "cash": float(cash),
                    "positions": {},
                    "created_at": datetime.utcnow().isoformat(),
                    "connected": True,
                }
                self._accounts[account_ref] = acct
            acct["cash"] = float(cash)
            acct["connected"] = True
            acct["positions"] = {}
            for p in positions:
                qty = int(p.get("quantity", 0) or 0)
                if qty <= 0:
                    continue
                acct["positions"][p["symbol"]] = {
                    "symbol": p["symbol"],
                    "quantity": qty,
                    "avg_price": float(p.get("avg_price", 0.0) or 0.0),
                    "market_price": float(p.get("market_price", p.get("avg_price", 0.0)) or 0.0),
                }

    def _acct(self, account_ref: str) -> dict:
        acct = self._accounts.get(account_ref)
        if not acct or not acct.get("connected"):
            raise BrokerError("الحساب غير متصل أو الجلسة منتهية")
        return acct

    def verify_account(self, account_ref: str) -> bool:
        return account_ref in self._accounts and bool(self._accounts[account_ref].get("connected"))

    def fetch_balance(self, account_ref: str) -> dict:
        acct = self._acct(account_ref)
        return {"broker": "MOCK", "cash": round(acct["cash"], 2), "currency": "SAR", "as_of": datetime.utcnow().isoformat()}

    def fetch_portfolio(self, account_ref: str) -> dict:
        acct = self._acct(account_ref)
        return {
            "broker": "MOCK",
            "cash": round(acct["cash"], 2),
            "positions": list(acct["positions"].values()),
            "currency": "SAR",
        }

    def fetch_open_positions(self, account_ref: str) -> list[dict]:
        return list(self._acct(account_ref)["positions"].values())

    def fetch_order_history(self, account_ref: str, limit: int = 50) -> list[dict]:
        rows = [o for o in self._orders.values() if o["account_ref"] == account_ref]
        return sorted(rows, key=lambda o: o["created_at"], reverse=True)[:limit]

    def fetch_executions(self, account_ref: str, limit: int = 50) -> list[dict]:
        rows = [o for o in self._orders.values() if o["account_ref"] == account_ref and o["filled_quantity"] > 0]
        return sorted(rows, key=lambda o: o["created_at"], reverse=True)[:limit]

    def sync_account(self, account_ref: str) -> dict:
        return {
            "broker": "MOCK",
            "account_ref": account_ref,
            "balance": self.fetch_balance(account_ref),
            "open_positions": len(self.fetch_open_positions(account_ref)),
            "orders": len(self.fetch_order_history(account_ref, limit=500)),
            "synced_at": datetime.utcnow().isoformat(),
        }

    def place_order(self, request: OrderRequest) -> OrderResult:
        with self._lock:
            acct = self._acct(request.account_ref)
            if request.client_order_id in self._idempotency:
                existing = self._orders[self._idempotency[request.client_order_id]]
                return OrderResult(
                    broker_order_id=existing["broker_order_id"],
                    status=existing["status"],
                    filled_quantity=existing["filled_quantity"],
                    avg_fill_price=existing["avg_fill_price"],
                    fees=existing["fees"],
                    slippage_bps=existing["slippage_bps"],
                    message="أمر مكرر: أُعيد نفس الأمر السابق دون تنفيذ جديد",
                    raw={"broker": "MOCK", "duplicate": True},
                )
            if request.quantity <= 0:
                raise BrokerError("كمية غير صالحة")
            ref = request.reference_price or request.limit_price
            if not ref or ref <= 0:
                raise BrokerError("لا يوجد سعر مرجعي للتنفيذ")

            slip = request.slippage_bps / 10_000.0
            price = ref * (1 + slip) if request.side == "BUY" else ref * (1 - slip)
            if request.order_type == "LIMIT" and request.limit_price:
                if request.side == "BUY" and price > request.limit_price:
                    return OrderResult("", "submitted", 0, 0.0, 0.0, request.slippage_bps,
                                       "السعر خارج حد الأمر المحدد؛ الأمر مُعلَّق", {"broker": "MOCK"})
                if request.side == "SELL" and price < request.limit_price:
                    return OrderResult("", "submitted", 0, 0.0, 0.0, request.slippage_bps,
                                       "السعر خارج حد الأمر المحدد؛ الأمر مُعلَّق", {"broker": "MOCK"})
            value = price * request.quantity
            fees = round(value * request.commission_bps / 10_000.0, 2)

            if request.side == "BUY":
                if value + fees > acct["cash"]:
                    raise BrokerError("الرصيد غير كافٍ في حساب الوسيط")
                acct["cash"] -= value + fees
                pos = acct["positions"].get(request.symbol, {"symbol": request.symbol, "quantity": 0, "avg_price": 0.0})
                total_qty = pos["quantity"] + request.quantity
                pos["avg_price"] = round((pos["avg_price"] * pos["quantity"] + price * request.quantity) / total_qty, 4)
                pos["quantity"] = total_qty
                pos["market_price"] = round(price, 2)
                acct["positions"][request.symbol] = pos
            else:
                pos = acct["positions"].get(request.symbol)
                if not pos or pos["quantity"] < request.quantity:
                    raise BrokerError("لا توجد كمية كافية للبيع في حساب الوسيط")
                acct["cash"] += value - fees
                pos["quantity"] -= request.quantity
                pos["market_price"] = round(price, 2)
                if pos["quantity"] == 0:
                    acct["positions"].pop(request.symbol)

            broker_order_id = "MOCKORD-" + hashlib.sha256(
                f"{request.account_ref}:{request.client_order_id}".encode()
            ).hexdigest()[:12].upper()
            row = {
                "broker": "MOCK",
                "broker_order_id": broker_order_id,
                "account_ref": request.account_ref,
                "client_order_id": request.client_order_id,
                "symbol": request.symbol,
                "side": request.side,
                "quantity": request.quantity,
                "filled_quantity": request.quantity,
                "avg_fill_price": round(price, 4),
                "fees": fees,
                "slippage_bps": request.slippage_bps,
                "status": "filled",
                "created_at": datetime.utcnow().isoformat(),
            }
            self._orders[broker_order_id] = row
            self._idempotency[request.client_order_id] = broker_order_id
            return OrderResult(
                broker_order_id=broker_order_id,
                status="filled",
                filled_quantity=request.quantity,
                avg_fill_price=round(price, 4),
                fees=fees,
                slippage_bps=request.slippage_bps,
                message="تنفيذ كامل في بيئة المحاكاة",
                raw=row,
            )

    def modify_order(self, account_ref: str, broker_order_id: str, quantity: int | None = None, limit_price: float | None = None) -> OrderResult:
        row = self._orders.get(broker_order_id)
        if not row or row["account_ref"] != account_ref:
            raise BrokerError("الأمر غير موجود")
        if row["status"] == "filled":
            raise BrokerError("لا يمكن تعديل أمر منفَّذ")
        if quantity:
            row["quantity"] = quantity
        return OrderResult(broker_order_id, row["status"], row["filled_quantity"], row["avg_fill_price"], row["fees"], row["slippage_bps"], "تم التعديل", row)

    def cancel_order(self, account_ref: str, broker_order_id: str) -> OrderResult:
        row = self._orders.get(broker_order_id)
        if not row or row["account_ref"] != account_ref:
            raise BrokerError("الأمر غير موجود")
        if row["status"] == "filled":
            raise BrokerError("لا يمكن إلغاء أمر منفّذ")
        row["status"] = "canceled"
        return OrderResult(broker_order_id, "canceled", row["filled_quantity"], row["avg_fill_price"], row["fees"], row["slippage_bps"], "تم الإلغاء", row)
