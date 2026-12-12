"""اختبار تكامل: دورة تداول كاملة عبر الـAPI — من بيانات السوق إلى أمر ورقي مسجّل."""
from tests.conftest import unique_email


def test_meta_reports_paper_only(client):
    meta = client.get("/api/meta").json()
    assert meta["live_trading_enabled"] is False
    assert meta["execution_environment"] == "PAPER_MOCK"
    assert len(meta["modes"]) == 3
    assert any("SYNTHETIC" in d for d in meta["disclaimers_ar"])


def test_market_data_is_labelled(client):
    overview = client.get("/api/market/overview").json()
    assert overview["source"]["is_synthetic"] is True
    assert overview["source"]["license_status"] == "synthetic"
    detail = client.get("/api/market/symbols/2222").json()
    assert detail["indicators"]["rsi14"] is not None
    assert detail["source"]["is_synthetic"] is True


def test_full_cycle_records_agents_and_signals(client, demo_headers):
    r = client.post("/api/cycles/run", headers=demo_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed"
    assert "risk_management" in body["summary"]["agents"]
    assert "opportunity_scanner" in body["summary"]["agents"]
    assert body["summary"]["scanned"] > 0

    detail = client.get(f"/api/cycles/{body['cycle_id']}", headers=demo_headers).json()
    codes = {run["agent_code"] for run in detail["agent_runs"]}
    assert {"market_intelligence", "technical", "fundamental", "news_sentiment",
            "opportunity_scanner", "trading_decision", "risk_management"} <= codes

    signals = client.get("/api/signals", headers=demo_headers).json()["signals"]
    assert signals, "يجب أن تُنشأ إشارة واحدة على الأقل من بيانات الاختبار"
    for s in signals:
        assert s["decision"] is not None and s["risk"] is not None
        assert s["risk"]["checks"], "كل تقييم مخاطر يجب أن يحتوي فحوصاته"
        assert s["data_source"].startswith("SYNTHETIC")
        # لا تنفيذ إذا رفض محرك المخاطر
        if s["risk"]["verdict"] == "REJECT":
            assert s["status"] != "executed"


def test_dashboard_reports_paper_portfolio(client, demo_headers):
    d = client.get("/api/dashboard", headers=demo_headers).json()
    assert d["is_paper"] is True
    assert "equity" in d["portfolio"]
    assert d["risk_status"]["trading_mode"] in {"analysis", "approval", "autonomous"}
    assert d["data_source"]["is_synthetic"] is True


def test_kill_switch_stops_execution(client, demo_headers):
    on = client.post("/api/risk-profile/kill-switch", json={"enabled": True, "reason": "اختبار"}, headers=demo_headers)
    assert on.status_code == 200
    assert on.json()["kill_switch"] is True
    r = client.post("/api/cycles/run", headers=demo_headers)
    assert r.status_code == 200
    assert r.json()["summary"]["executed"] == 0
    off = client.post("/api/risk-profile/kill-switch", json={"enabled": False}, headers=demo_headers)
    assert off.json()["kill_switch"] is False


def test_approval_mode_creates_pending_signal_and_executes_on_approval(client):
    email = unique_email("approve")
    reg = client.post("/api/auth/register", json={"email": email, "password": "Strong#123", "full_name": "موافقة"}).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    client.post("/api/subscription/change", json={"plan_code": "professional"}, headers=headers)
    prof = client.put("/api/risk-profile", json={"trading_mode": "approval", "capital_allocated": 300000},
                      headers=headers)
    assert prof.status_code == 200
    assert prof.json()["auto_trading_enabled"] is False

    run = client.post("/api/cycles/run", headers=headers)
    assert run.status_code == 200
    assert run.json()["summary"]["executed"] == 0  # وضع الموافقة لا ينفّذ تلقائيًا

    signals = client.get("/api/signals", headers=headers).json()["signals"]
    pending = [s for s in signals if s["status"] == "new" and s["risk"]["verdict"] != "REJECT"]
    if pending:
        res = client.post(f"/api/signals/{pending[0]['id']}/approve", json={"note": "موافقة اختبار"}, headers=headers)
        assert res.status_code == 200
        assert res.json()["execution"]["agent_code"] == "execution"
        orders = client.get("/api/orders", headers=headers).json()["orders"]
        assert orders and orders[0]["is_paper"] is True


def test_rejected_signal_cannot_be_approved(client, demo_headers):
    signals = client.get("/api/signals", headers=demo_headers).json()["signals"]
    rejected = [s for s in signals if s["risk"]["verdict"] == "REJECT"]
    if rejected:
        res = client.post(f"/api/signals/{rejected[0]['id']}/approve", headers=demo_headers)
        assert res.status_code in {400, 409}


def test_manual_order_goes_through_risk_engine(client, demo_headers):
    bad = client.post("/api/orders", json={"symbol": "2222", "side": "BUY", "quantity": 10, "stop_loss": 9999},
                      headers=demo_headers)
    assert bad.status_code == 400
    ok = client.post("/api/orders", json={"symbol": "2222", "side": "BUY", "quantity": 10, "stop_loss": 1.0},
                     headers=demo_headers)
    assert ok.status_code in {201, 409}
    if ok.status_code == 201:
        body = ok.json()
        assert body["is_paper"] is True
        assert body["risk"]["checks"]
        assert body["order"]["is_paper"] is True


def test_portfolio_and_performance_endpoints(client, demo_headers):
    p = client.get("/api/portfolio", headers=demo_headers).json()
    assert p["broker"] == "MOCK"
    assert p["is_paper"] is True
    perf = client.get("/api/portfolio/performance", headers=demo_headers).json()
    assert perf["metrics"]["is_paper"] is True
    pos = client.get("/api/portfolio/positions", headers=demo_headers).json()
    assert "concentration" in pos
