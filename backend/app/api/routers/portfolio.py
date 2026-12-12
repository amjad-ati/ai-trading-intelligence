"""المحفظة والتقارير — كل الأرقام من التداول الورقي، وموسومة بذلك."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...audit import log as audit
from ...db import get_db
from ...engines.paper import PaperTradingEngine
from ...marketdata.registry import get_provider
from ...models import Alert, Order, PortfolioSnapshot, Trade, User
from ...security import get_current_user, require_trader
from ...services import platform_setting
from ...utils import utcnow

router = APIRouter(tags=["portfolio"])


def _engine(db: Session) -> PaperTradingEngine:
    provider = get_provider(platform_setting(db, "data_provider", "synthetic") or "synthetic")
    return PaperTradingEngine(db, provider)


@router.get("/portfolio")
def portfolio(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    state = _engine(db).state(user)
    db.commit()
    return state


@router.get("/portfolio/positions")
def positions(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    state = _engine(db).state(user)
    db.commit()
    return {
        "positions": state["open_positions"],
        "concentration": _concentration(state),
        "is_paper": True,
    }


def _concentration(state: dict) -> dict:
    by_sector: dict[str, float] = {}
    total = state["market_value"] or 1.0
    for p in state["open_positions"]:
        by_sector[p["sector"]] = by_sector.get(p["sector"], 0.0) + p["quantity"] * p["market_price"]
    return {
        "by_sector_pct": {k: round(v / total * 100, 2) for k, v in by_sector.items()},
        "largest_position_pct": round(
            max([p["quantity"] * p["market_price"] for p in state["open_positions"]], default=0.0) / total * 100, 2
        ),
    }


@router.post("/portfolio/positions/{symbol}/close")
def close_position(symbol: str, reason: str = "إغلاق يدوي", db: Session = Depends(get_db),
                   user: User = Depends(require_trader)):
    engine = _engine(db)
    try:
        out = engine.close_position(user, symbol, reason=reason)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    audit(db, actor=f"user:{user.id}", action="position.close", user_id=user.id, entity="position", entity_id=symbol,
          after={"reason": reason, "order_status": out.order.status})
    db.commit()
    return {"ok": out.order.status == "filled", "message": out.message,
            "order_id": out.order.id, "avg_fill_price": out.order.avg_fill_price, "fees": out.order.fees}


@router.get("/portfolio/performance")
def performance(days: int = Query(default=90, le=365), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    engine = _engine(db)
    metrics = engine.metrics(user, days=days)
    db.commit()
    return {
        "metrics": metrics,
        "disclaimer_ar": "أرقام التداول الورقي فقط. لا تمثل نتائج تداول حقيقي، ولا تُعد وعدًا بعائد.",
    }


@router.get("/portfolio/trades")
def trades(limit: int = Query(default=50, le=200), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Trade).filter(Trade.user_id == user.id).order_by(Trade.closed_at.desc()).limit(limit).all()
    return {
        "trades": [
            {
                "id": t.id,
                "symbol": t.symbol,
                "quantity": t.quantity,
                "entry_price": t.entry_price,
                "exit_price": t.exit_price,
                "pnl": t.pnl,
                "pnl_pct": t.pnl_pct,
                "fees": t.fees,
                "entry_reason": t.entry_reason,
                "exit_reason": t.exit_reason,
                "opened_at": t.opened_at.isoformat() if t.opened_at else None,
                "closed_at": t.closed_at.isoformat() if t.closed_at else None,
                "is_paper": t.is_paper,
            }
            for t in rows
        ]
    }


@router.get("/portfolio/snapshots")
def snapshots(days: int = Query(default=30, le=365), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    since = utcnow() - dt.timedelta(days=days)
    rows = (
        db.query(PortfolioSnapshot)
        .filter(PortfolioSnapshot.user_id == user.id, PortfolioSnapshot.ts >= since)
        .order_by(PortfolioSnapshot.ts)
        .all()
    )
    return {
        "snapshots": [
            {"ts": s.ts.isoformat(), "equity": s.equity, "cash": s.cash, "market_value": s.market_value,
             "drawdown_pct": s.drawdown_pct, "open_positions": s.open_positions}
            for s in rows
        ]
    }


@router.get("/alerts")
def alerts(limit: int = Query(default=30, le=200), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Alert).filter(Alert.user_id == user.id).order_by(Alert.created_at.desc()).limit(limit).all()
    return {
        "alerts": [
            {"id": a.id, "level": a.level, "code": a.code, "message_ar": a.message_ar, "payload": a.payload,
             "is_read": a.is_read, "created_at": a.created_at.isoformat() if a.created_at else None}
            for a in rows
        ]
    }


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    engine = _engine(db)
    state = engine.state(user)
    metrics = engine.metrics(user, days=30)
    last_orders = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(5).all()
    profile = user.risk_profile
    db.commit()
    return {
        "portfolio": {k: state[k] for k in ("equity", "cash", "market_value", "unrealized_pnl", "realized_pnl_today",
                                            "realized_pnl_week", "exposure_pct", "drawdown_pct", "open_positions_count",
                                            "open_risk_amount", "capital_allocated")},
        "risk_status": {
            "trading_mode": profile.trading_mode if profile else None,
            "auto_trading_enabled": profile.auto_trading_enabled if profile else False,
            "kill_switch": profile.kill_switch if profile else False,
            "drawdown_pct": state["drawdown_pct"],
            "max_drawdown_pct": profile.max_drawdown_pct if profile else None,
            "daily_pnl_pct": round(state["realized_pnl_today"] / state["equity"] * 100, 2) if state["equity"] else 0.0,
            "max_daily_loss_pct": profile.max_daily_loss_pct if profile else None,
        },
        "performance_30d": metrics,
        "recent_orders": [
            {"id": o.id, "symbol": o.symbol, "side": o.side, "quantity": o.quantity, "status": o.status,
             "avg_fill_price": o.avg_fill_price, "created_at": o.created_at.isoformat() if o.created_at else None}
            for o in last_orders
        ],
        "data_source": state["data_source"],
        "is_paper": True,
    }
