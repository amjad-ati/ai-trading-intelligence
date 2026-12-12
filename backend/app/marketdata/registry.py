from __future__ import annotations

from .base import MarketDataProvider
from .csv_provider import CsvProvider
from .synthetic import SyntheticProvider

_PROVIDERS: dict[str, type[MarketDataProvider]] = {
    "synthetic": SyntheticProvider,
    "csv": CsvProvider,
}
_instances: dict[str, MarketDataProvider] = {}


def get_provider(code: str = "synthetic") -> MarketDataProvider:
    if code not in _PROVIDERS:
        raise ValueError(f"مزوّد بيانات غير معروف: {code}")
    if code not in _instances:
        _instances[code] = _PROVIDERS[code]()
    return _instances[code]


def resolve_provider(code: str | None) -> MarketDataProvider:
    return get_provider(code or "synthetic")


def available_providers() -> list[dict]:
    out: list[dict] = []
    for code, cls in _PROVIDERS.items():
        if code == "csv":
            out.append(
                {
                    "code": "csv",
                    "name_ar": "مزوّد ملفات CSV (يوفرها المستخدم)",
                    "is_synthetic": False,
                    "license_status": "user_supplied_file",
                    "delay_seconds": 86400,
                    "notes_ar": "ملفات تاريخية يقدمها المستخدم؛ مسؤولية الترخيص عليه.",
                }
            )
        else:
            out.append(cls().describe())
    return out
