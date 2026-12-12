"""مقاييس الأداء — تُحسب من الصفقات المغلقة ولقطات المحفظة، لا من أرقام مُدخلة."""
from __future__ import annotations

import math


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _stdev(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def trade_metrics(pnls: list[float], fees: list[float] | None = None) -> dict:
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    n = len(pnls)
    avg_win = _mean(wins)
    avg_loss = _mean(losses)
    win_rate = len(wins) / n * 100 if n else 0.0
    profit_factor = gross_win / gross_loss if gross_loss else (gross_win if gross_win else 0.0)
    expectancy = (win_rate / 100) * avg_win + (1 - win_rate / 100) * avg_loss if n else 0.0
    return {
        "trades": n,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate_pct": round(win_rate, 2),
        "gross_profit": round(gross_win, 2),
        "gross_loss": round(gross_loss, 2),
        "profit_factor": round(profit_factor, 3),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "expectancy": round(expectancy, 2),
        "net_pnl": round(sum(pnls), 2),
        "total_fees": round(sum(fees or []), 2),
    }


def equity_metrics(equities: list[float], periods_per_year: int = 252) -> dict:
    """شارب/سورتینو/أقصى تراجع من سلسلة حقوق الملكية اليومية."""
    if len(equities) < 3:
        return {"sharpe": None, "sortino": None, "max_drawdown_pct": 0.0, "return_pct": 0.0, "volatility_pct": None}
    rets = []
    for prev, cur in zip(equities, equities[1:]):
        if prev:
            rets.append(cur / prev - 1)
    mean_r = _mean(rets)
    sd = _stdev(rets)
    downside = [r for r in rets if r < 0]
    downside_sd = _stdev(downside) if len(downside) > 1 else 0.0
    sharpe = (mean_r / sd * math.sqrt(periods_per_year)) if sd else None
    sortino = (mean_r / downside_sd * math.sqrt(periods_per_year)) if downside_sd else None
    peak = equities[0]
    max_dd = 0.0
    for e in equities:
        peak = max(peak, e)
        if peak:
            max_dd = max(max_dd, (peak - e) / peak * 100)
    return {
        "sharpe": round(sharpe, 2) if sharpe is not None else None,
        "sortino": round(sortino, 2) if sortino is not None else None,
        "max_drawdown_pct": round(max_dd, 2),
        "return_pct": round((equities[-1] / equities[0] - 1) * 100, 2) if equities[0] else 0.0,
        "volatility_pct": round(sd * math.sqrt(periods_per_year) * 100, 2) if sd else None,
    }
