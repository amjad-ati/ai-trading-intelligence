"""بيانات السوق — كل استجابة تحمل مصدر البيانات وحالة ترخيصه."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ...agents.market_intelligence import MarketIntelligenceAgent
from ...engines import indicators as ind
from ...marketdata.registry import available_providers, get_provider

router = APIRouter(prefix="/market", tags=["market"])


def _provider(code: str | None = None):
    try:
        return get_provider(code or "synthetic")
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/providers")
def providers():
    return {
        "providers": available_providers(),
        "active": "synthetic",
        "note_ar": "بيانات تداول الحقيقية تتطلب ترخيصًا. كل بيانات المزوّد التجريبي موسومة كغير حقيقية.",
    }


@router.get("/overview")
def overview(provider_code: str | None = None, limit: int = Query(default=14, le=50)):
    provider = _provider(provider_code)
    res = MarketIntelligenceAgent().run(provider)
    return {
        "source": provider.describe(),
        "regime": res.metrics.get("regime"),
        "regime_ar": res.metrics.get("regime_ar"),
        "index_proxy_change_pct": res.metrics.get("index_proxy_change_pct"),
        "breadth": res.metrics.get("breadth"),
        "sector_performance": res.metrics.get("sector_performance"),
        "best_sectors": res.metrics.get("best_sectors"),
        "most_active": res.metrics.get("most_active", [])[:limit],
        "unusual_moves": res.metrics.get("unusual_moves", [])[:limit],
        "symbols": res.metrics.get("symbols", [])[:limit],
        "index_note": res.metrics.get("index_note"),
        "rationale_ar": res.rationale_ar,
    }


@router.get("/symbols")
def symbols(provider_code: str | None = None):
    provider = _provider(provider_code)
    out = []
    for row in provider.universe():
        q = provider.quote(row["symbol"])
        out.append({**row, "price": q.price, "change_pct": q.change_pct, "volume": q.volume})
    return {"source": provider.describe(), "symbols": out}


@router.get("/symbols/{symbol}")
def symbol_detail(symbol: str, provider_code: str | None = None, bars_limit: int = Query(default=120, le=400)):
    provider = _provider(provider_code)
    if symbol not in {r["symbol"] for r in provider.universe()}:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الرمز غير موجود في قائمة المراقبة")
    q = provider.quote(symbol)
    bars = provider.bars(symbol, "1d", 250)
    metrics = ind.compute_all(bars)
    return {
        "source": provider.describe(),
        "symbol": symbol,
        "quote": {"price": q.price, "change_pct": q.change_pct, "bid": q.bid, "ask": q.ask, "volume": q.volume,
                  "ts": q.ts.isoformat() if q.ts else None},
        "bars": [
            {"ts": b.ts.isoformat(), "open": b.open, "high": b.high, "low": b.low, "close": b.close, "volume": b.volume}
            for b in bars[-bars_limit:]
        ],
        "indicators": metrics,
        "fundamentals": provider.fundamentals(symbol),
        "news": provider.news(symbol, limit=10),
    }
