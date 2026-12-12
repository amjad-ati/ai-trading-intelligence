"""الوكيل الرابع: الأخبار والمعنويات — يفصل الخبر المؤكد عن الشائعة، ولا يُسند قرارًا لمصدر مجهول."""
from __future__ import annotations

from ..marketdata.base import MarketDataProvider
from .base import AgentResult, clamp

TRUSTED_TYPES = {"official", "verified_media"}
IMPACT_WEIGHT = {"low": 0.3, "medium": 0.6, "high": 1.0}


class NewsSentimentAgent:
    code = "news_sentiment"

    def run(self, symbol: str, provider: MarketDataProvider) -> AgentResult:
        items = provider.news(symbol, limit=20)
        res = AgentResult(agent_code=self.code, data_sources=[provider.describe()])
        if not items:
            res.status = "skipped"
            res.score = 50.0
            res.rationale_ar = "لا توجد أخبار متاحة؛ الحياد هو الافتراض الآمن."
            return res

        trusted = [i for i in items if i.get("source_type") in TRUSTED_TYPES]
        untrusted = [i for i in items if i.get("source_type") not in TRUSTED_TYPES]
        high_impact = [i for i in trusted if i.get("impact") == "high"]

        if trusted:
            weighted = sum(i["sentiment"] * IMPACT_WEIGHT.get(i.get("impact", "low"), 0.3) for i in trusted)
            total_w = sum(IMPACT_WEIGHT.get(i.get("impact", "low"), 0.3) for i in trusted)
            sentiment = weighted / total_w if total_w else 0.0
        else:
            sentiment = 0.0

        score = clamp(50 + sentiment * 45)
        res.score = score
        res.metrics = {
            "news_count": len(items),
            "trusted_count": len(trusted),
            "untrusted_excluded": len(untrusted),
            "high_impact_count": len(high_impact),
            "weighted_sentiment": round(sentiment, 3),
            "high_impact": bool(high_impact),
            "items": [
                {
                    "title": i.get("title"),
                    "source": i.get("source"),
                    "source_type": i.get("source_type"),
                    "sentiment": i.get("sentiment"),
                    "impact": i.get("impact"),
                    "is_synthetic": i.get("is_synthetic", False),
                }
                for i in trusted[:10]
            ],
        }
        if sentiment > 0.15:
            res.reasons.append(f"معنويات إيجابية موزونة {round(sentiment,2)} من {len(trusted)} مصدرًا موثوقًا")
        elif sentiment < -0.15:
            res.opposing.append(f"معنويات سلبية موزونة {round(sentiment,2)}")
        if untrusted:
            res.opposing.append(f"تم استبعاد {len(untrusted)} خبرًا غير موثوق من التقييم")
        if high_impact:
            res.blockers.append("يوجد خبر عالي التأثير: يتطلب مراجعة بشرية قبل التنفيذ الآلي")
        res.rationale_ar = "التقييم يعتمد على المصادر الرسمية والموثوقة فقط؛ الشائعات لا تُسند قرارًا."
        return res
