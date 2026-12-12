from __future__ import annotations

from .base import BrokerAdapter
from .mock import MockBrokerAdapter

_ADAPTERS: dict[str, BrokerAdapter] = {"mock": MockBrokerAdapter()}


def get_adapter(code: str = "mock") -> BrokerAdapter:
    adapter = _ADAPTERS.get(code)
    if not adapter:
        raise ValueError(
            f"الوسيط «{code}» غير متاح. الوسطاء الحقيقيون يحتاجون وثائق API وموافقة رسمية، "
            "ولا تُخترع واجهات وسطاء."
        )
    return adapter


def available_brokers() -> list[dict]:
    return [a.describe() for a in _ADAPTERS.values()]
