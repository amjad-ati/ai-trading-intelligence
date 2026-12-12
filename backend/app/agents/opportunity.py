"""الوكيل الخامس: اكتشاف الفرص — لا يختلق فرصة إن لم تتحقق الشروط."""
from __future__ import annotations

from ..marketdata.base import MarketDataProvider
from .base import AgentResult
from .fundamental import FundamentalAgent
from .news_sentiment import NewsSentimentAgent
from .technical import TechnicalAgent


class OpportunityScannerAgent:
    code = "opportunity_scanner"

    def __init__(self, min_technical_score: float = 55.0, min_daily_value: float = 1_000_000.0) -> None:
        self.min_technical_score = min_technical_score
        self.min_daily_value = min_daily_value
        self.technical = TechnicalAgent()
        self.fundamental = FundamentalAgent()
        self.news = NewsSentimentAgent()

    def run(self, provider: MarketDataProvider, symbols: list[str], market_ctx: dict | None = None) -> AgentResult:
        res = AgentResult(agent_code=self.code, data_sources=[provider.describe()])
        candidates, rejected, reviews = [], [], []
        names = {r["symbol"]: r for r in provider.universe()}

        for symbol in symbols:
            tech = self.technical.run(symbol, provider)
            if tech.status != "ok":
                rejected.append({"symbol": symbol, "reason": "لا توجد بيانات كافية"})
                continue
            fund = self.fundamental.run(symbol, provider)
            news = self.news.run(symbol, provider)
            setup = tech.metrics["setup"]
            adv = tech.metrics.get("adv_value_20d") or 0.0

            reviews.append(
                {
                    "symbol": symbol,
                    "technical_score": round(tech.score, 1),
                    "fundamental_score": round(fund.score, 1),
                    "news_score": round(news.score, 1),
                    "trend": tech.metrics.get("trend"),
                    "adv_value_20d": adv,
                }
            )
            if tech.score < self.min_technical_score:
                rejected.append({"symbol": symbol, "reason": f"درجة فنية منخفضة {round(tech.score,1)}"})
                continue
            if tech.metrics.get("trend") == "down":
                rejected.append({"symbol": symbol, "reason": "الاتجاه العام هابط"})
                continue
            if adv < self.min_daily_value:
                rejected.append({"symbol": symbol, "reason": f"سيولة غير كافية ({adv:,.0f} ريال)"})
                continue
            if fund.blockers:
                rejected.append({"symbol": symbol, "reason": "؛ ".join(fund.blockers)})
                continue

            info = names.get(symbol, {})
            candidates.append(
                {
                    "symbol": symbol,
                    "company_name": info.get("name_ar", symbol),
                    "sector": info.get("sector", "غير محدد"),
                    "market": info.get("market", "TASI"),
                    "current_price": setup["entry"],
                    "trend": tech.metrics["trend"],
                    "opportunity_type": self._type(tech.metrics),
                    "entry_price": setup["entry"],
                    "stop_loss": setup["stop_loss"],
                    "targets": setup["targets"],
                    "risk_reward": setup["risk_reward"],
                    "holding_period_days": self._holding(tech.metrics),
                    "technical": tech,
                    "fundamental": fund,
                    "news": news,
                    "adv_value_20d": adv,
                    "volume_ratio": tech.metrics["breakout"].get("volume_ratio", 1.0),
                    "sector_change_pct": (market_ctx or {}).get("sector_performance", {}).get(info.get("sector", ""), 0.0),
                }
            )

        res.status = "ok" if candidates else "skipped"
        res.score = max([c["technical"].score for c in candidates], default=0.0)
        res.metrics = {
            "scanned": len(symbols),
            "candidates": len(candidates),
            "rejected": rejected,
            "reviews": reviews,
            "found": [
                {k: v for k, v in c.items() if k not in {"technical", "fundamental", "news"}} for c in candidates
            ],
        }
        res.rationale_ar = (
            f"فُحص {len(symbols)} سهمًا، وظهرت {len(candidates)} فرصة تستوفي الشروط الفنية والسيولة. "
            + ("لا توجد فرص حقيقية الآن." if not candidates else "")
        )
        res._candidates = candidates  # type: ignore[attr-defined]
        return res

    @staticmethod
    def _type(metrics: dict) -> str:
        if metrics["breakout"].get("breakout") and metrics["breakout"].get("direction") == "up":
            return "اختراق سعري"
        if (metrics.get("rsi14") or 50) < 35:
            return "ارتداد من تشبع بيعي"
        if metrics["trend"] == "up":
            return "استمرار اتجاه صاعد"
        return "تجميع عرضي"

    @staticmethod
    def _holding(metrics: dict) -> int:
        atr_pct = metrics["setup"].get("atr_pct") or 2.0
        if atr_pct > 4:
            return 3
        if atr_pct > 2.5:
            return 5
        return 10
