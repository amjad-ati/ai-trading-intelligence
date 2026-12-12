"""الأوامر والتنفيذات — كل أمر (يدوي أو آلي) يمر عبر محرك المخاطر قبل التنفيذ."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...audit import log as audit
from ...brokers import BrokerError
from ...db import get_db
from ...engines.paper import PaperTradingEngine
from ...engines.risk import RiskEngine
from ...marketdata.registry import get_provider
from ...models import Execution, Order, User
from ...schemas import OrderIn
from ...security import get_current_user, require_trader
from ...services import platform_setting
from ...utils import utcnow

router = APIRouter(tags=["orders"])


def order_dict(o: Order) -> dict:
    return {
        "id": o.id,
        "symbol": o.symbol,
        "side": o.side,
        "order_type": o.order_type,
        "quantity": o.quantity,
        "limit_price": o.limit_price,
        "filled_quantity": o.filled_quantity,
        "avg_fill_price": o.avg_fill_price,
        "fees": o.fees,
        "slippage_bps": o.slippage_bps,
        "status": o.status,
        "is_paper": o.is_paper,
        "origin": o.origin,
        "broker_order_id": o.broker_order_id,
        "signal_id": o.signal_id,
        "error": o.error,
        "created_at": o.created_at.isoformat() if o.created_at else None,
        "filled_at": o.filled_at.isoformat() if o.filled_at else None,
    }


@router.get("/orders")
def list_orders(limit: int = Query(default=50, le=200), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(limit).all()
    return {"orders": [order_dict(o) for o in rows]}


@router.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderIn, db: Session = Depends(get_db), user: User = Depends(require_trader)):
    provider = get_provider(platform_setting(db, "data_provider", "synthetic") or "synthetic")
    paper = PaperTradingEngine(db, provider)
    quote = provider.quote(payload.symbol)
    entry = payload.limit_price or quote.price
    stop = payload.stop_loss or round(entry * 0.97, 2)
    if stop >= entry:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "وقف الخسارة يجب أن يكون أقل من سعر الدخول")

    state = paper.state(user)
    profile = user.risk_profile
    risk = RiskEngine().assess(
        profile=profile,
        symbol=payload.symbol,
        sector=next((r["sector"] for r in provider.universe() if r["symbol"] == payload.symbol), "غير محدد"),
        entry=entry,
        stop_loss=stop,
        quantity=payload.quantity,
        portfolio={**state, "adv_value": 0.0},
        atr_pct=None,
        spread_bps=abs(quote.ask - quote.bid) / max(0.01, entry) * 10_000,
    )
    if risk.verdict == "REJECT":
        audit(db, actor=f"user:{user.id}", action="order.blocked_by_risk", user_id=user.id, entity="order",
              after={"symbol": payload.symbol, "reasons": risk.reasons})
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, {"message": "رُفض الأمر من محرك المخاطر",
                                                       "risk": risk.as_dict()})
    qty = risk.approved_quantity if payload.side == "BUY" else min(payload.quantity, payload.quantity)
    try:
        outcome = paper.place_order(
            user,
            symbol=payload.symbol,
            side=payload.side,
            quantity=qty,
            price=entry,
            order_type=payload.order_type,
            origin="manual",
            client_order_id=payload.client_order_id or f"man-{uuid.uuid4().hex}",
            stop_price=stop if payload.side == "BUY" else None,
        )
    except (ValueError, BrokerError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    audit(db, actor=f"user:{user.id}", action="order.create", user_id=user.id, entity="order", entity_id=outcome.order.id,
          after={"symbol": payload.symbol, "side": payload.side, "qty": qty, "risk_verdict": risk.verdict})
    db.commit()
    return {"order": order_dict(outcome.order), "message": outcome.message, "risk": risk.as_dict(), "is_paper": True}


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, db: Session = Depends(get_db), user: User = Depends(require_trader)):
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الأمر غير موجود")
    if order.status in {"filled", "canceled"}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"لا يمكن إلغاء أمر بحالة {order.status}")
    order.status = "canceled"
    order.canceled_at = utcnow()
    audit(db, actor=f"user:{user.id}", action="order.cancel", user_id=user.id, entity="order", entity_id=order.id)
    db.commit()
    return {"ok": True, "order": order_dict(order)}


@router.get("/executions")
def list_executions(limit: int = Query(default=50, le=200), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Execution).filter(Execution.user_id == user.id).order_by(Execution.executed_at.desc()).limit(limit).all()
    return {
        "executions": [
            {
                "id": e.id,
                "order_id": e.order_id,
                "quantity": e.quantity,
                "price": e.price,
                "fees": e.fees,
                "executed_at": e.executed_at.isoformat() if e.executed_at else None,
                "is_paper": e.is_paper,
            }
            for e in rows
        ]
    }
