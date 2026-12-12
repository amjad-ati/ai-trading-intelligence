"""الوكيل الثاني: التحليل الفني — مؤشرات متعددة تُدمج في درجة واحدة، وليس مؤشرًا واحدًا."""
from __future__ import annotations

from ..engines import indicators as ind
from ..marketdata.base import MarketDataProvider
from .base import AgentResult, clamp

MIN_BARS = 60


class TechnicalAgent:
    code = "technical"

    def run(self, symbol: str, provider: MarketDataProvider) -> AgentResult:
        bars = provider.bars(symbol, "1d", 250)
        res = AgentResult(agent_code=self.code, data_sources=[provider.describe()])
        if len(bars) < MIN_BARS:
            res.status = "skipped"
            res.blockers.append(f"عدد الشموع غير كافٍ للتحليل الفني ({len(bars)} < {MIN_BARS})")
            return res

        m = ind.compute_all(bars)
        close = m["last_close"]
        atr = m["atr14"] or max(0.01, close * 0.02)
        subs: dict[str, float] = {}
        reasons, opposing = [], []

        if m["trend"] == "up":
            subs["trend"] = 100
            reasons.append("اتجاه صاعد: EMA20 فوق EMA50 وEMA200")
        elif m["trend"] == "down":
            subs["trend"] = 10
            opposing.append("اتجاه هابط: EMA20 تحت EMA50")
        else:
            subs["trend"] = 50
            opposing.append("اتجاه عرضي بلا حسم")

        mom = m["momentum10"]
        if mom is None:
            subs["momentum"] = 50
        elif mom > 3:
            subs["momentum"] = 90
            reasons.append(f"زخم إيجابي ١٠ أيام {mom}%")
        elif mom > 0:
            subs["momentum"] = 65
        elif mom > -3:
            subs["momentum"] = 40
            opposing.append(f"زخم سلبي طفيف {mom}%")
        else:
            subs["momentum"] = 15
            opposing.append(f"زخم سلبي {mom}%")

        rsi = m["rsi14"]
        if rsi is None:
            subs["rsi"] = 50
        elif rsi < 30:
            subs["rsi"] = 75
            reasons.append(f"RSI عند {rsi} (تشبع بيعي محتمل)")
        elif rsi > 70:
            subs["rsi"] = 35
            opposing.append(f"RSI عند {rsi} (تشبع شرائي)")
        else:
            subs["rsi"] = 60 if 45 <= rsi <= 65 else 50

        macd = m["macd"]
        if macd:
            subs["macd"] = 80 if macd["bullish"] else 30
            (reasons if macd["bullish"] else opposing).append(
                f"MACD {'إيجابي' if macd['bullish'] else 'سلبي'} (Histogram {macd['histogram']})"
            )
        else:
            subs["macd"] = 50

        br = m["breakout"]
        vol_ratio = br.get("volume_ratio", 1.0)
        if br.get("breakout") and br.get("direction") == "up":
            subs["breakout"] = 100 if vol_ratio >= 1.5 else 80
            reasons.append(f"اختراق صاعد فوق {br['level']} بحجم {vol_ratio}x")
        elif br.get("breakout") and br.get("direction") == "down":
            subs["breakout"] = 10
            opposing.append(f"كسر هابط تحت {br['level']}")
        else:
            subs["breakout"] = 45

        vwap = m["vwap20"]
        if vwap and close:
            subs["vwap"] = 80 if close > vwap else 25
            (reasons if close > vwap else opposing).append(
                f"السعر {'فوق' if close > vwap else 'تحت'} VWAP20 ({vwap})"
            )
        else:
            subs["vwap"] = 50

        score = sum(subs.values()) / len(subs)

        support, resistance = m["levels"]["support"], m["levels"]["resistance"]
        stop_candidate = max(support - 0.5 * atr, close - 2.5 * atr)
        if stop_candidate >= close:
            stop_candidate = close - 2 * atr
        risk_per_share = max(0.01, close - stop_candidate)
        targets = [round(close + risk_per_share * rr, 2) for rr in (1.5, 2.5, 3.5)]
        rr_first = round((targets[0] - close) / risk_per_share, 2) if risk_per_share else 0

        res.score = clamp(score)
        res.metrics = {
            **{k: m[k] for k in ("last_close", "sma20", "sma50", "ema20", "ema50", "ema200", "rsi14", "atr14", "vwap20", "momentum10", "trend", "adv_value_20d", "bars_count")},
            "macd": macd,
            "bollinger": m["bollinger"],
            "levels": m["levels"],
            "fib": m["fib"],
            "volume_profile": m["volume_profile"],
            "breakout": br,
            "sub_scores": {k: round(v, 1) for k, v in subs.items()},
            "setup": {
                "entry": round(close, 2),
                "stop_loss": round(stop_candidate, 2),
                "targets": targets,
                "risk_per_share": round(risk_per_share, 2),
                "risk_reward": rr_first,
                "atr_pct": round(atr / close * 100, 2) if close else None,
                "resistance": resistance,
            },
        }
        res.reasons = reasons
        res.opposing = opposing
        res.rationale_ar = (
            f"درجة التحليل الفني {round(score,1)}/100 مبنية على {len(subs)} إشارات مستقلة "
            f"(اتجاه، زخم، RSI، MACD، اختراق، VWAP)."
        )
        return res
