"""الوكيل الأول: ذكاء السوق — حالة السوق، القطاعات، النشاط، التغيرات غير الطبيعية."""
from __future__ import annotations

from ..engines import indicators as ind
from ..marketdata.base import MarketDataProvider
from .base import AgentResult, clamp


class MarketIntelligenceAgent:
    code = "market_intelligence"

    def run(self, provider: MarketDataProvider, universe: list[str] | None = None) -> AgentResult:
        res = AgentResult(agent_code=self.code, data_sources=[provider.describe()])
        rows = provider.universe()
        symbols = universe or [r["symbol"] for r in rows]
        quotes, details = [], []
        for r in rows:
            if r["symbol"] not in symbols:
                continue
            q = provider.quote(r["symbol"])
            bars = provider.bars(r["symbol"], "1d", 60)
            adv = ind.average_daily_value(bars, 20)
            vol_ratio = q.volume / (sum(b.volume for b in bars[-20:]) / 20) if bars else 1.0
            details.append(
                {
                    "symbol": r["symbol"],
                    "name_ar": r["name_ar"],
                    "sector": r["sector"],
                    "market": r["market"],
                    "price": q.price,
                    "change_pct": q.change_pct,
                    "volume": q.volume,
                    "adv_value_20d": adv,
                    "volume_ratio": round(vol_ratio, 2),
                    "trend": ind.trend(bars),
                }
            )
            quotes.append(q)

        if not details:
            res.status = "skipped"
            res.blockers.append("لا توجد أسهم في قائمة المراقبة")
            return res

        changes = [d["change_pct"] for d in details]
        index_change = sum(changes) / len(changes)
        advancing = sum(1 for c in changes if c > 0)
        breadth = advancing / len(changes)

        sectors: dict[str, list[float]] = {}
        for d in details:
            sectors.setdefault(d["sector"], []).append(d["change_pct"])
        sector_perf = {s: round(sum(v) / len(v), 2) for s, v in sectors.items()}
        best_sectors = sorted(sector_perf.items(), key=lambda x: -x[1])[:3]
        worst_sectors = sorted(sector_perf.items(), key=lambda x: x[1])[:2]

        most_active = sorted(details, key=lambda d: -d["volume"])[:5]
        unusual = [d for d in details if abs(d["change_pct"]) >= 3 or d["volume_ratio"] >= 2.0]

        if index_change > 0.5 and breadth >= 0.6:
            regime, regime_ar = "risk_on", "شهية مخاطرة مرتفعة"
        elif index_change < -0.5 and breadth <= 0.4:
            regime, regime_ar = "risk_off", "شهية مخاطرة منخفضة"
        else:
            regime, regime_ar = "neutral", "سوق متوازن"

        score = clamp(50 + index_change * 8 + (breadth - 0.5) * 40)
        res.score = score
        res.metrics = {
            "index_proxy_change_pct": round(index_change, 2),
            "breadth": round(breadth, 2),
            "regime": regime,
            "regime_ar": regime_ar,
            "sector_performance": sector_perf,
            "best_sectors": best_sectors,
            "worst_sectors": worst_sectors,
            "most_active": most_active,
            "unusual_moves": unusual,
            "symbols": details,
            "index_note": "مؤشر بديل محسوب كمتوسط متساوي الأوزان لأسهم قائمة المراقبة، وليس مؤشر تاسي الرسمي.",
        }
        if regime == "risk_on":
            res.reasons.append(f"{regime_ar}: تغير {round(index_change,2)}% ونسبة صاعدة {round(breadth*100)}%")
        elif regime == "risk_off":
            res.opposing.append(f"{regime_ar}: تغير {round(index_change,2)}% ونسبة صاعدة {round(breadth*100)}%")
        if unusual:
            res.reasons.append(f"رصد {len(unusual)} تحركًا غير طبيعي في السعر أو الحجم")
        res.rationale_ar = f"حالة السوق: {regime_ar}؛ أفضل القطاعات: {', '.join(s for s, _ in best_sectors)}."
        return res
