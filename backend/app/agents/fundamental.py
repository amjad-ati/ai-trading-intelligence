"""الوكيل الثالث: التحليل الأساسي — يحدد أيضًا المخاطر الأساسية التي تمنع التداول."""
from __future__ import annotations

from ..marketdata.base import MarketDataProvider
from .base import AgentResult, clamp


class FundamentalAgent:
    code = "fundamental"

    def run(self, symbol: str, provider: MarketDataProvider) -> AgentResult:
        data = provider.fundamentals(symbol)
        res = AgentResult(agent_code=self.code, data_sources=[provider.describe()])
        if not data:
            res.status = "skipped"
            res.blockers.append("لا توجد بيانات أساسية متاحة لهذا السهم")
            return res

        subs: dict[str, float] = {}
        reasons, opposing, blockers = [], [], []

        rg = data.get("revenue_growth_pct")
        if rg is not None:
            subs["revenue_growth"] = clamp(50 + rg * 2.5)
            (reasons if rg > 0 else opposing).append(f"نمو الإيرادات {rg}%")

        eps = data.get("eps_growth_pct")
        if eps is not None:
            subs["eps_growth"] = clamp(50 + eps * 2.0)
            (reasons if eps > 0 else opposing).append(f"نمو ربحية السهم {eps}%")

        nm = data.get("net_margin_pct")
        if nm is not None:
            subs["net_margin"] = clamp(30 + nm * 3.0)
            if nm < 5:
                opposing.append(f"هامش ربح صافي منخفض {nm}%")

        de = data.get("debt_to_equity")
        if de is not None:
            subs["leverage"] = clamp(100 - de * 25)
            if de > 2.5:
                opposing.append(f"مديونية مرتفعة (D/E {de})")

        pe = data.get("pe")
        if pe is not None and pe > 0:
            subs["valuation"] = clamp(110 - pe * 2.2)
            if pe > 35:
                opposing.append(f"مكرر ربحية مرتفع ({pe})")

        dy = data.get("dividend_yield_pct")
        if dy is not None:
            subs["dividend"] = clamp(40 + dy * 6)

        for flag in data.get("flags", []):
            blockers.append(f"خطر أساسي: {flag}")

        score = sum(subs.values()) / len(subs) if subs else 50.0
        res.score = clamp(score)
        res.metrics = {**data, "sub_scores": {k: round(v, 1) for k, v in subs.items()}}
        res.reasons = reasons
        res.opposing = opposing
        res.blockers = blockers
        res.rationale_ar = f"درجة التحليل الأساسي {round(score,1)}/100 من {len(subs)} مؤشرًا ماليًا."
        return res
