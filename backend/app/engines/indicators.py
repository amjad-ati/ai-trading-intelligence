"""مؤشرات التحليل الفني — حسابات حقيقية على سلاسل الأسعار (بدون مكتبات خارجية)."""
from __future__ import annotations

from ..marketdata.base import Bar


def closes(bars: list[Bar]) -> list[float]:
    return [b.close for b in bars]


def sma(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def ema_series(values: list[float], period: int) -> list[float]:
    if not values:
        return []
    k = 2 / (period + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def ema(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return ema_series(values, period)[-1]


def rsi(values: list[float], period: int = 14) -> float | None:
    if len(values) <= period:
        return None
    gains, losses = 0.0, 0.0
    for i in range(-period, 0):
        delta = values[i] - values[i - 1]
        gains += max(delta, 0)
        losses += max(-delta, 0)
    avg_gain, avg_loss = gains / period, losses / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def macd(values: list[float], fast: int = 12, slow: int = 26, signal: int = 9) -> dict | None:
    if len(values) < slow + signal:
        return None
    fast_line = ema_series(values, fast)
    slow_line = ema_series(values, slow)
    macd_line = [a - b for a, b in zip(fast_line, slow_line)]
    signal_line = ema_series(macd_line, signal)
    hist = macd_line[-1] - signal_line[-1]
    return {
        "macd": round(macd_line[-1], 3),
        "signal": round(signal_line[-1], 3),
        "histogram": round(hist, 3),
        "bullish": hist > 0,
    }


def atr(bars: list[Bar], period: int = 14) -> float | None:
    if len(bars) <= period:
        return None
    trs = []
    for i in range(-period, 0):
        cur, prev = bars[i], bars[i - 1]
        trs.append(max(cur.high - cur.low, abs(cur.high - prev.close), abs(cur.low - prev.close)))
    return round(sum(trs) / period, 4)


def bollinger(values: list[float], period: int = 20, mult: float = 2.0) -> dict | None:
    if len(values) < period:
        return None
    window = values[-period:]
    mid = sum(window) / period
    var = sum((v - mid) ** 2 for v in window) / period
    sd = var ** 0.5
    return {"middle": round(mid, 3), "upper": round(mid + mult * sd, 3), "lower": round(mid - mult * sd, 3), "bandwidth_pct": round((4 * sd / mid) * 100, 2) if mid else None}


def vwap(bars: list[Bar], period: int = 20) -> float | None:
    window = bars[-period:]
    if not window:
        return None
    pv = sum(((b.high + b.low + b.close) / 3) * b.volume for b in window)
    vol = sum(b.volume for b in window)
    return round(pv / vol, 3) if vol else None


def support_resistance(bars: list[Bar], lookback: int = 60) -> dict:
    window = bars[-lookback:]
    if not window:
        return {"support": None, "resistance": None}
    highs = [b.high for b in window]
    lows = [b.low for b in window]
    # مستويات بسيطة: أدنى قاع وأعلى قمة في النافذة، مع تجميع القمم/القيعان المحلية
    last = window[-1].close
    pivots_high = [highs[i] for i in range(1, len(highs) - 1) if highs[i] > highs[i - 1] and highs[i] > highs[i + 1]]
    pivots_low = [lows[i] for i in range(1, len(lows) - 1) if lows[i] < lows[i - 1] and lows[i] < lows[i + 1]]
    # الدعم يجب أن يكون تحت السعر الحالي والمقاومة فوقه، وإلا فالمستوى منهار
    lows_below = [x for x in pivots_low if x < last] or [min(lows)]
    highs_above = [x for x in pivots_high if x > last] or [max(highs)]
    support = round(sum(lows_below[-3:]) / len(lows_below[-3:]), 3)
    resistance = round(sum(highs_above[-3:]) / len(highs_above[-3:]), 3)
    return {"support": support, "resistance": resistance}


def fib_levels(bars: list[Bar], lookback: int = 60) -> dict:
    window = bars[-lookback:]
    if not window:
        return {}
    hi = max(b.high for b in window)
    lo = min(b.low for b in window)
    span = hi - lo
    return {
        "0.236": round(hi - span * 0.236, 3),
        "0.382": round(hi - span * 0.382, 3),
        "0.5": round(hi - span * 0.5, 3),
        "0.618": round(hi - span * 0.618, 3),
    }


def momentum(values: list[float], period: int = 10) -> float | None:
    if len(values) <= period:
        return None
    base = values[-period - 1]
    return round((values[-1] / base - 1) * 100, 2) if base else None


def volume_profile(bars: list[Bar], bins: int = 12) -> dict:
    window = bars[-60:]
    if not window:
        return {}
    lo = min(b.low for b in window)
    hi = max(b.high for b in window)
    if hi <= lo:
        return {}
    step = (hi - lo) / bins
    buckets = [0.0] * bins
    for b in window:
        idx = min(bins - 1, int((b.close - lo) / step))
        buckets[idx] += b.volume
    poc_idx = buckets.index(max(buckets))
    return {"poc": round(lo + step * (poc_idx + 0.5), 3), "low": round(lo, 3), "high": round(hi, 3)}


def detect_breakout(bars: list[Bar], lookback: int = 20) -> dict:
    if len(bars) < lookback + 1:
        return {"breakout": False, "direction": "none"}
    window = bars[-lookback - 1 : -1]
    last = bars[-1]
    hi = max(b.high for b in window)
    lo = min(b.low for b in window)
    avg_vol = sum(b.volume for b in window) / len(window)
    vol_ratio = last.volume / avg_vol if avg_vol else 1.0
    if last.close > hi:
        return {"breakout": True, "direction": "up", "level": round(hi, 3), "volume_ratio": round(vol_ratio, 2)}
    if last.close < lo:
        return {"breakout": True, "direction": "down", "level": round(lo, 3), "volume_ratio": round(vol_ratio, 2)}
    return {"breakout": False, "direction": "none", "volume_ratio": round(vol_ratio, 2)}


def trend(bars: list[Bar]) -> str:
    c = closes(bars)
    e20, e50, e200 = ema(c, 20), ema(c, 50), ema(c, 200)
    if not (e20 and e50):
        return "sideways"
    if e20 > e50 and (e200 is None or e50 > e200):
        return "up"
    if e20 < e50 and (e200 is None or e50 < e200):
        return "down"
    return "sideways"


def average_daily_value(bars: list[Bar], period: int = 20) -> float:
    window = bars[-period:]
    if not window:
        return 0.0
    return sum(b.close * b.volume for b in window) / len(window)


def compute_all(bars: list[Bar]) -> dict:
    c = closes(bars)
    return {
        "last_close": c[-1] if c else None,
        "sma20": round(sma(c, 20), 3) if sma(c, 20) else None,
        "sma50": round(sma(c, 50), 3) if sma(c, 50) else None,
        "ema9": round(ema(c, 9), 3) if ema(c, 9) else None,
        "ema20": round(ema(c, 20), 3) if ema(c, 20) else None,
        "ema50": round(ema(c, 50), 3) if ema(c, 50) else None,
        "ema200": round(ema(c, 200), 3) if ema(c, 200) else None,
        "rsi14": rsi(c, 14),
        "macd": macd(c),
        "atr14": atr(bars, 14),
        "bollinger": bollinger(c, 20),
        "vwap20": vwap(bars, 20),
        "levels": support_resistance(bars),
        "fib": fib_levels(bars),
        "momentum10": momentum(c, 10),
        "volume_profile": volume_profile(bars),
        "breakout": detect_breakout(bars),
        "trend": trend(bars),
        "adv_value_20d": round(average_daily_value(bars, 20), 0),
        "bars_count": len(bars),
    }
