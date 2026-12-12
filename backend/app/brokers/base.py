"""طبقة تكامل الوسطاء — واجهة موحّدة مستقلة عن أي وسيط بعينه.

لا تحتوي هذه الطبقة على أي واجهة مخترعة لوسيط حقيقي. الوسيط الوحيد المتاح
حاليًا هو MOCK، وأي وسيط فعلي يُضاف بعد الحصول على وثائق API وموافقة رسمية.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class BrokerError(Exception):
    """خطأ في طبقة الوسيط (اتصال، صلاحية، رفض أمر)."""


@dataclass
class OrderRequest:
    account_ref: str
    client_order_id: str
    symbol: str
    side: str  # BUY | SELL
    quantity: int
    order_type: str = "LIMIT"  # MARKET | LIMIT
    limit_price: float | None = None
    reference_price: float | None = None
    slippage_bps: float = 10.0
    commission_bps: float = 15.5


@dataclass
class OrderResult:
    broker_order_id: str
    status: str  # filled | partially_filled | submitted | rejected | canceled
    filled_quantity: int = 0
    avg_fill_price: float = 0.0
    fees: float = 0.0
    slippage_bps: float = 0.0
    message: str = ""
    raw: dict = field(default_factory=dict)


class BrokerAdapter(ABC):
    code: str
    display_name_ar: str
    is_mock: bool = False
    supports_live: bool = False

    @abstractmethod
    def connect_account(self, credentials: dict, label: str = "") -> dict:
        """ربط الحساب والتحقق منه. يعيد بيانات الحساب المقنّعة والصلاحيات."""

    @abstractmethod
    def verify_account(self, account_ref: str) -> bool: ...

    @abstractmethod
    def fetch_balance(self, account_ref: str) -> dict: ...

    @abstractmethod
    def fetch_portfolio(self, account_ref: str) -> dict: ...

    @abstractmethod
    def fetch_open_positions(self, account_ref: str) -> list[dict]: ...

    @abstractmethod
    def fetch_order_history(self, account_ref: str, limit: int = 50) -> list[dict]: ...

    @abstractmethod
    def place_order(self, request: OrderRequest) -> OrderResult: ...

    @abstractmethod
    def modify_order(self, account_ref: str, broker_order_id: str, quantity: int | None = None, limit_price: float | None = None) -> OrderResult: ...

    @abstractmethod
    def cancel_order(self, account_ref: str, broker_order_id: str) -> OrderResult: ...

    @abstractmethod
    def fetch_executions(self, account_ref: str, limit: int = 50) -> list[dict]: ...

    @abstractmethod
    def sync_account(self, account_ref: str) -> dict: ...

    def describe(self) -> dict:
        return {
            "code": self.code,
            "display_name_ar": self.display_name_ar,
            "is_mock": self.is_mock,
            "supports_live": self.supports_live,
            "status_ar": "محاكاة فقط — لا يرسل أوامر حقيقية" if self.is_mock else "يتطلب وثائق API وموافقة رسمية",
        }
