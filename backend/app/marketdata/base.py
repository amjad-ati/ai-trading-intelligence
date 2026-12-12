"""طبقة مزوّدي بيانات السوق — قابلة للتبديل، وكل مزوّد يعلن ترخيصه وتأخيره.

قاعدة إلزامية: أي بيانات غير مرخّصة تُعرَض في الواجهة بوسم واضح (SYNTHETIC_MOCK)،
ولا يُسمح بتقديمها كأنها بيانات سوق حقيقية.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class ProviderMeta:
    code: str
    name_ar: str
    is_synthetic: bool
    license_status: str  # synthetic | licensed | unlicensed | user_supplied_file
    delay_seconds: int
    notes_ar: str = ""


@dataclass(frozen=True)
class Bar:
    symbol: str
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class Quote:
    symbol: str
    price: float
    change_pct: float
    volume: float
    bid: float
    ask: float
    ts: datetime
    source: str
    meta: dict = field(default_factory=dict)


class MarketDataProvider(ABC):
    meta: ProviderMeta

    @abstractmethod
    def universe(self) -> list[dict]:
        """قائمة الأسهم المتاحة: symbol, name_ar, sector, market."""

    @abstractmethod
    def bars(self, symbol: str, timeframe: str = "1d", limit: int = 250) -> list[Bar]: ...

    @abstractmethod
    def quote(self, symbol: str) -> Quote: ...

    def fundamentals(self, symbol: str) -> dict:
        return {}

    def news(self, symbol: str | None = None, limit: int = 20) -> list[dict]:
        return []

    def describe(self) -> dict:
        return {
            "code": self.meta.code,
            "name_ar": self.meta.name_ar,
            "is_synthetic": self.meta.is_synthetic,
            "license_status": self.meta.license_status,
            "delay_seconds": self.meta.delay_seconds,
            "notes_ar": self.meta.notes_ar,
        }
