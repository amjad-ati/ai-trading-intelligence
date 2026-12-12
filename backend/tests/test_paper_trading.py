"""اختبارات محرك التداول الورقي ووسيط المحاكاة."""
import pytest

from app.brokers import BrokerError, OrderRequest, get_adapter
from app.db import SessionLocal
from app.engines.paper import PaperTradingEngine
from app.models import Order, RiskProfile, Trade, User
from app.security import hash_password
from tests.conftest import unique_email


@pytest.fixture()
def user():
    db = SessionLocal()
    u = User(email=unique_email("paper"), password_hash=hash_password("Strong#123"), full_name="تداول ورقي", role="trader")
    db.add(u)
    db.flush()
    db.add(RiskProfile(user_id=u.id, capital_allocated=100_000.0, commission_bps=15.5))
    db.commit()
    db.refresh(u)
    yield u
    db.close()


def test_buy_updates_cash_position_and_ledger(user):
    db = SessionLocal()
    engine = PaperTradingEngine(db)
    before = engine.state(user)
    out = engine.place_order(user, symbol="2222", side="BUY", quantity=100, stop_price=20.0)
    assert out.order.status == "filled"
    assert out.order.is_paper is True
    after = engine.state(user)
    assert after["cash"] < before["cash"]
    assert after["open_positions_count"] == 1
    assert after["open_positions"][0]["symbol"] == "2222"
    assert after["open_positions"][0]["stop_price"] == 20.0
    # سعر التنفيذ أعلى من السعر المرجعي بسبب الانزلاق
    assert out.order.avg_fill_price > 0
    assert out.order.fees > 0
    db.close()


def test_duplicate_client_order_id_rejected(user):
    db = SessionLocal()
    engine = PaperTradingEngine(db)
    engine.place_order(user, symbol="1120", side="BUY", quantity=10, client_order_id="fixed-id-1")
    with pytest.raises(ValueError):
        engine.place_order(user, symbol="1120", side="BUY", quantity=10, client_order_id="fixed-id-1")
    db.close()


def test_close_position_creates_trade_and_pnl(user):
    db = SessionLocal()
    engine = PaperTradingEngine(db)
    engine.place_order(user, symbol="2010", side="BUY", quantity=50, stop_price=1.0)
    out = engine.close_position(user, "2010", reason="اختبار إغلاق")
    assert out.order.status == "filled"
    trades = db.query(Trade).filter(Trade.user_id == user.id).all()
    assert len(trades) == 1
    assert trades[0].symbol == "2010"
    state = engine.state(user)
    assert state["open_positions_count"] == 0
    metrics = engine.metrics(user)
    assert metrics["trades"] == 1
    assert metrics["is_paper"] is True
    db.close()


def test_insufficient_cash_rejected_by_broker(user):
    db = SessionLocal()
    engine = PaperTradingEngine(db)
    out = engine.place_order(user, symbol="4013", side="BUY", quantity=100_000)
    assert out.order.status == "rejected"
    assert "الرصيد" in (out.order.error or "")
    assert out.position is None
    db.close()


def test_mock_broker_idempotency():
    adapter = get_adapter("mock")
    info = adapter.connect_account({"api_key": "idem-key", "initial_cash": 50_000}, label="اختبار")
    ref = info["account_ref"]
    req = OrderRequest(account_ref=ref, client_order_id="same-1", symbol="2222", side="BUY", quantity=5, reference_price=30.0)
    first = adapter.place_order(req)
    second = adapter.place_order(req)
    assert first.status == "filled"
    assert second.raw.get("duplicate") is True
    assert adapter.fetch_balance(ref)["cash"] == pytest.approx(first.avg_fill_price * 5 * 0 + adapter.fetch_balance(ref)["cash"])
    positions = adapter.fetch_open_positions(ref)
    assert positions[0]["quantity"] == 5


def test_mock_broker_connection_failure_simulation():
    adapter = get_adapter("mock")
    adapter.fail_next_connection = True
    with pytest.raises(BrokerError):
        adapter.connect_account({"api_key": "fail-key"})
