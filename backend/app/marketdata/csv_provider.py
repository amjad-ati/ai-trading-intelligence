"""مزوّد ملفات CSV — لتشغيل النظام على بيانات تاريخية يوفرها العميل بترخيصه.

الصيغة المتوقعة: symbol,date,open,high,low,close,volume
لا يتحقق المزوّد من الترخيص؛ بل يعلن أن المصدر ملف قدّمه المستخدم.
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from .base import Bar, MarketDataProvider, ProviderMeta, Quote


class CsvProvider(MarketDataProvider):
    meta = ProviderMeta(
        code="csv",
        name_ar="مزوّد ملفات تاريخية (يوفرها المستخدم)",
        is_synthetic=False,
        license_status="user_supplied_file",
        delay_seconds=86_400,
        notes_ar="ملفات CSV يقدمها المستخدم. مسؤولية الترخيص على المستخدم.",
    )

    def __init__(self, data_dir: str = "data/market") -> None:
        self.data_dir = Path(data_dir)
        if not self.data_dir.exists():
            raise FileNotFoundError(f"مجلد البيانات غير موجود: {self.data_dir}")

    def _file(self, symbol: str) -> Path:
        return self.data_dir / f"{symbol}.csv"

    def universe(self) -> list[dict]:
        out = []
        for path in sorted(self.data_dir.glob("*.csv")):
            out.append({"symbol": path.stem, "name_ar": path.stem, "sector": "غير محدد", "market": "TASI"})
        return out

    def bars(self, symbol: str, timeframe: str = "1d", limit: int = 250) -> list[Bar]:
        rows: list[Bar] = []
        with self._file(symbol).open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                rows.append(
                    Bar(
                        symbol=symbol,
                        ts=datetime.fromisoformat(row["date"]),
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=float(row["volume"]),
                    )
                )
        rows.sort(key=lambda b: b.ts)
        return rows[-limit:]

    def quote(self, symbol: str) -> Quote:
        bars = self.bars(symbol, limit=2)
        last, prev = bars[-1], bars[-2]
        change = (last.close - prev.close) / prev.close * 100 if prev.close else 0.0
        return Quote(
            symbol=symbol,
            price=last.close,
            change_pct=round(change, 2),
            volume=last.volume,
            bid=last.close,
            ask=last.close,
            ts=last.ts,
            source=self.meta.code,
            meta={"is_synthetic": False, "license_status": self.meta.license_status},
        )
