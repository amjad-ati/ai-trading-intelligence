"""مزوّد بيانات تجريبي (SYNTHETIC) — يولّد سلاسل أسعار حتمية لاختبار النظام.

هذه البيانات ليست بيانات السوق السعودي الحقيقية. مُولَّدة رياضيًا، وموسومة
في كل استجابة حتى لا تُقدَّم أبدًا كبيانات حقيقية.
"""
from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta

from .base import Bar, MarketDataProvider, ProviderMeta, Quote

UNIVERSE = [
    ("2222", "أرامكو السعودية", "الطاقة", "TASI", 28.5),
    ("1120", "الراجحي", "البنوك", "TASI", 88.0),
    ("2010", "سابك", "المواد الأساسية", "TASI", 62.0),
    ("7010", "الاتصالات السعودية", "الاتصالات", "TASI", 42.0),
    ("2350", "كيان السعودية", "المواد الأساسية", "TASI", 8.4),
    ("4013", "د. سليمان الحبيب", "الرعاية الصحية", "TASI", 245.0),
    ("1180", "الأهلي", "البنوك", "TASI", 38.0),
    ("4300", "دار الأركان", "العقار", "TASI", 12.6),
    ("2280", "المراعي", "الغذاء", "TASI", 51.0),
    ("4001", "أسواق ع.العثيم", "التجزئة", "TASI", 11.2),
    ("1211", "معادن", "المواد الأساسية", "TASI", 45.0),
    ("7020", "موبايلي", "الاتصالات", "TASI", 55.0),
    ("9515", "الموارد", "الغذاء", "NOMU", 15.8),
    ("9510", "البابطين", "الصناعة", "NOMU", 22.0),
]


def _seed(symbol: str) -> int:
    return int(hashlib.sha256(symbol.encode()).hexdigest()[:8], 16)


class SyntheticProvider(MarketDataProvider):
    meta = ProviderMeta(
        code="synthetic",
        name_ar="مزوّد بيانات تجريبي (غير حقيقي)",
        is_synthetic=True,
        license_status="synthetic",
        delay_seconds=0,
        notes_ar="بيانات مولَّدة رياضيًا للاختبار فقط. بيانات تداول الحقيقية تحتاج ترخيصًا.",
    )

    def __init__(self, days: int = 400) -> None:
        self.days = days
        self._cache: dict[str, list[Bar]] = {}

    def universe(self) -> list[dict]:
        return [
            {"symbol": s, "name_ar": n, "sector": sec, "market": m, "last_ref_price": p}
            for s, n, sec, m, p in UNIVERSE
        ]

    def _series(self, symbol: str) -> list[Bar]:
        if symbol in self._cache:
            return self._cache[symbol]
        base = next((p for s, _, _, _, p in UNIVERSE if s == symbol), 30.0)
        seed = _seed(symbol)
        bars: list[Bar] = []
        price = base
        start = datetime.utcnow().replace(hour=12, minute=0, second=0, microsecond=0) - timedelta(days=self.days)
        for i in range(self.days):
            ts = start + timedelta(days=i)
            if ts.weekday() in (4, 5):  # عطلة نهاية الأسبوع في السوق السعودي (الجمعة/السبت)
                continue
            phase = (seed % 628) / 100.0  # طور مختلف لكل سهم حتى تتنوع الاتجاهات
            trend = 0.0007 * math.sin(i / 61.0 + phase)
            cycle = 0.010 * math.sin(i / 17.0 + phase * 1.7)
            noise = 0.006 * math.sin(i * 1.7 + phase * 3.1)
            ret = trend + cycle + noise
            open_ = price
            close = max(1.0, price * (1 + ret))
            high = max(open_, close) * (1 + abs(noise) * 0.8)
            low = min(open_, close) * (1 - abs(cycle) * 0.5)
            volume = 400_000 + (seed % 900_000) + abs(ret) * 40_000_000
            bars.append(
                Bar(
                    symbol=symbol,
                    ts=ts,
                    open=round(open_, 2),
                    high=round(high, 2),
                    low=round(low, 2),
                    close=round(close, 2),
                    volume=round(volume, 0),
                )
            )
            price = close
        self._cache[symbol] = bars
        return bars

    def bars(self, symbol: str, timeframe: str = "1d", limit: int = 250) -> list[Bar]:
        if timeframe != "1d":
            raise ValueError("المزوّد التجريبي يدعم الإطار اليومي فقط (1d)")
        return self._series(symbol)[-limit:]

    def quote(self, symbol: str) -> Quote:
        bars = self._series(symbol)
        last, prev = bars[-1], bars[-2]
        # مكوّن لحظي: يجعل السعر يتحرك خلال الجلسة بدل ما يكون ثابتًا بين الدورات.
        # حتمي بالنسبة للوقت (نفس اللحظة = نفس السعر) وضمن نطاق ±٠٫٨٪ من إغلاق اليوم.
        phase = (_seed(symbol) % 628) / 100.0
        seconds = datetime.utcnow().hour * 3600 + datetime.utcnow().minute * 60 + datetime.utcnow().second
        intraday = 0.008 * math.sin(seconds / 115.0 + phase)
        live_price = round(last.close * (1 + intraday), 2)
        change = (live_price - prev.close) / prev.close * 100 if prev.close else 0.0
        spread = max(0.01, live_price * 0.0004)
        return Quote(
            symbol=symbol,
            price=live_price,
            change_pct=round(change, 2),
            volume=last.volume,
            bid=round(live_price - spread / 2, 2),
            ask=round(live_price + spread / 2, 2),
            ts=last.ts,
            source=self.meta.code,
            meta={"is_synthetic": True, "license_status": "synthetic"},
        )

    def fundamentals(self, symbol: str) -> dict:
        seed = _seed(symbol)
        return {
            "revenue_growth_pct": round(((seed % 300) - 80) / 10.0, 2),
            "net_margin_pct": round(2 + (seed % 220) / 10.0, 2),
            "eps_growth_pct": round(((seed % 400) - 120) / 10.0, 2),
            "debt_to_equity": round((seed % 180) / 100.0, 2),
            "free_cash_flow": float(50_000_000 + (seed % 900) * 1_000_000),
            "pe": round(6 + (seed % 240) / 10.0, 2),
            "pb": round(0.6 + (seed % 60) / 10.0, 2),
            "dividend_yield_pct": round((seed % 70) / 10.0, 2),
            "sector_perf_pct": round(((seed % 200) - 100) / 10.0, 2),
            "flags": [],
            "source": "SYNTHETIC_MOCK",
            "is_synthetic": True,
        }

    def news(self, symbol: str | None = None, limit: int = 20) -> list[dict]:
        if not symbol:
            return []
        seed = _seed(symbol + "news")
        sentiment = round(((seed % 200) - 100) / 100.0, 2)
        impact = "high" if seed % 5 == 0 else ("medium" if seed % 3 == 0 else "low")
        return [
            {
                "title": f"إعلان تجريبي (غير حقيقي) بخصوص {symbol}",
                "source": "مصدر تجريبي",
                "source_type": "official",
                "sentiment": sentiment,
                "impact": impact,
                "is_synthetic": True,
            }
        ][:limit]
