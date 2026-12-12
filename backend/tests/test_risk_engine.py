"""اختبارات محرك المخاطر — أهم مكوّن في النظام: يجب أن يرفض ما يجب رفضه بدقة."""
from types import SimpleNamespace

import pytest

from app.engines.risk import RiskEngine


def profile(**over):
    base = dict(
        capital_allocated=100_000.0,
        max_risk_per_trade_pct=1.0,
        max_daily_loss_pct=3.0,
        max_weekly_loss_pct=6.0,
        max_drawdown_pct=15.0,
        max_open_positions=3,
        max_single_stock_pct=20.0,
        max_sector_pct=35.0,
        max_portfolio_risk_pct=6.0,
        max_correlation=0.8,
        min_daily_value=1_000_000.0,
        max_slippage_bps=50.0,
        allow_gap_risk=False,
        max_gap_pct=4.0,
        block_high_news_risk=True,
        commission_bps=15.5,
        kill_switch=False,
    )
    base.update(over)
    return SimpleNamespace(**base)


def portfolio(**over):
    base = dict(
        equity=100_000.0,
        cash=100_000.0,
        open_positions=[],
        realized_pnl_today=0.0,
        realized_pnl_week=0.0,
        peak_equity=100_000.0,
        open_risk_amount=0.0,
        adv_value=50_000_000.0,
    )
    base.update(over)
    return base


def assess(**over):
    kwargs = dict(
        profile=profile(),
        symbol="2222",
        sector="الطاقة",
        entry=100.0,
        stop_loss=95.0,
        quantity=0,
        portfolio=portfolio(),
        atr_pct=2.0,
        spread_bps=5.0,
        news_high_impact=False,
    )
    kwargs.update(over)
    return RiskEngine().assess(**kwargs)


def test_approves_sane_trade_and_sizes_by_risk():
    d = assess()
    assert d.verdict == "APPROVE"
    # 1% من 100,000 = 1,000 ريال ÷ 5 ريال مخاطرة للسهم = 200 سهم
    assert d.approved_quantity == 200
    assert d.risk_amount == pytest.approx(1_000.0)
    assert d.risk_pct_of_capital == pytest.approx(1.0)


def test_kill_switch_blocks_everything():
    d = assess(profile=profile(kill_switch=True))
    assert d.verdict == "REJECT"
    assert d.approved_quantity == 0
    assert any(c.code == "kill_switch" and c.status == "fail" for c in d.checks)


def test_invalid_stop_above_entry_rejected():
    d = assess(stop_loss=105.0)
    assert d.verdict == "REJECT"


def test_resizes_for_concentration_limit():
    # سقف السهم 20% = 20,000 ريال = 200 سهم عند 100 ريال، لكن المخاطرة تسمح بـ200 سهم فقط
    d = assess(profile=profile(max_single_stock_pct=5.0))
    assert d.verdict == "RESIZE"
    assert d.approved_quantity == 50  # 5% من 100,000 ÷ 100


def test_rejects_when_max_open_positions_reached():
    positions = [
        {"symbol": "1120", "sector": "البنوك", "quantity": 10, "avg_price": 50.0, "market_price": 50.0},
        {"symbol": "2010", "sector": "المواد الأساسية", "quantity": 10, "avg_price": 50.0, "market_price": 50.0},
        {"symbol": "7010", "sector": "الاتصالات", "quantity": 10, "avg_price": 50.0, "market_price": 50.0},
    ]
    d = assess(portfolio=portfolio(open_positions=positions))
    assert d.verdict == "REJECT"
    assert any(c.code == "max_open_positions" for c in d.checks)


def test_rejects_on_daily_loss_limit():
    d = assess(portfolio=portfolio(realized_pnl_today=-3_500.0))
    assert d.verdict == "REJECT"
    assert any(c.code == "daily_loss" and c.status == "fail" for c in d.checks)


def test_rejects_on_drawdown_limit():
    d = assess(portfolio=portfolio(equity=84_000.0, peak_equity=100_000.0))
    assert d.verdict == "REJECT"
    assert any(c.code == "drawdown" for c in d.checks)


def test_rejects_low_liquidity_stock():
    d = assess(portfolio=portfolio(adv_value=200_000.0))
    assert d.verdict == "REJECT"
    assert any(c.code == "liquidity" for c in d.checks)


def test_rejects_high_correlation_with_open_position():
    positions = [{"symbol": "1120", "sector": "البنوك", "quantity": 10, "avg_price": 50.0, "market_price": 50.0}]
    same = [0.01, -0.02, 0.015, 0.005, -0.01, 0.02, 0.0, 0.012]
    d = assess(
        portfolio=portfolio(open_positions=positions),
        returns_by_symbol={"1120": same},
        candidate_returns=same,
    )
    assert d.verdict == "REJECT"
    assert any(c.code == "correlation" for c in d.checks)


def test_rejects_high_impact_news_when_configured():
    d = assess(news_high_impact=True)
    assert d.verdict == "REJECT"
    assert any(c.code == "news_risk" for c in d.checks)


def test_gap_risk_halves_size():
    d = assess(atr_pct=6.0)
    assert d.verdict == "RESIZE"
    assert d.approved_quantity == 100


def test_rejects_when_slippage_above_limit():
    d = assess(spread_bps=90.0)
    assert d.verdict == "REJECT"
    assert any(c.code == "slippage" for c in d.checks)


def test_portfolio_risk_cap_resizes():
    d = assess(portfolio=portfolio(open_risk_amount=5_900.0))
    assert d.verdict == "RESIZE"
    assert d.portfolio_risk_pct <= 6.0
