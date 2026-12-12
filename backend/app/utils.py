from __future__ import annotations

import datetime as dt
import uuid
from decimal import ROUND_DOWN, Decimal


def uid(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex}"


def utcnow() -> dt.datetime:
    """وقت UTC بدون منطقة زمنية — متوافق مع SQLite وPostgres معًا."""
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def d(value) -> Decimal:
    return Decimal(str(value))


def qty_down(value: Decimal, step: Decimal = Decimal("1")) -> Decimal:
    """تقريب الكمية لأسفل حسب أدنى وحدة تداول (لا نبالغ في حجم المركز)."""
    if step <= 0:
        step = Decimal("1")
    return (value / step).to_integral_value(rounding=ROUND_DOWN) * step


def f(value) -> float:
    return float(value)
