"""اختبارات لوحة الإدارة وسجل التدقيق والصلاحيات."""
from tests.conftest import unique_email


def test_admin_endpoints_require_admin(client, demo_headers):
    assert client.get("/api/admin/users", headers=demo_headers).status_code == 403
    assert client.get("/api/admin/audit", headers=demo_headers).status_code == 403
    assert client.put("/api/admin/settings", json={"key": "platform_auto_trading_enabled", "value": True},
                      headers=demo_headers).status_code == 403


def test_admin_overview_and_plans(client, admin_headers):
    overview = client.get("/api/admin/overview", headers=admin_headers).json()
    assert overview["users"] >= 2
    assert len(overview["agents"]) == 8
    plans = client.get("/api/admin/plans", headers=admin_headers).json()["plans"]
    assert {p["code"] for p in plans} == {"free", "professional", "advanced", "autonomous", "enterprise"}


def test_admin_can_update_plan_price(client, admin_headers):
    r = client.put("/api/admin/plans/professional", json={"price_monthly": 179.0}, headers=admin_headers)
    assert r.status_code == 200
    plans = client.get("/api/plans").json()["plans"]
    assert next(p for p in plans if p["code"] == "professional")["price_monthly"] == 179.0


def test_live_trading_cannot_be_enabled(client, admin_headers):
    r = client.put("/api/admin/settings", json={"key": "live_trading_enabled", "value": True}, headers=admin_headers)
    assert r.status_code == 403
    assert client.get("/api/admin/settings", headers=admin_headers).json()["live_trading_enabled"] is False


def test_strategy_weights_are_validated(client, admin_headers):
    bad = client.put("/api/admin/strategy", json={"weights": {"technical": 100}}, headers=admin_headers)
    assert bad.status_code == 400
    good = client.put(
        "/api/admin/strategy",
        json={"weights": {"technical": 35, "liquidity": 15, "trend_momentum": 15, "fundamental": 10,
                          "news_sentiment": 10, "market_conditions": 15},
              "thresholds": {"buy": 68}},
        headers=admin_headers,
    )
    assert good.status_code == 200
    assert good.json()["version"] >= 2
    weights = good.json()["weights"]
    assert abs(sum(weights.values()) - 1.0) < 1e-5


def test_platform_kill_switch_blocks_cycles(client, admin_headers, demo_headers):
    on = client.post("/api/admin/kill-switch?enabled=true&reason=test", headers=admin_headers)
    assert on.status_code == 200
    blocked = client.post("/api/cycles/run", headers=demo_headers)
    assert blocked.status_code == 423
    client.post("/api/admin/kill-switch?enabled=false", headers=admin_headers)
    assert client.post("/api/cycles/run", headers=demo_headers).status_code == 200


def test_audit_trail_is_append_only(client, admin_headers):
    entries = client.get("/api/admin/audit", headers=admin_headers).json()["entries"]
    assert entries, "سجل التدقيق يجب أن يحتوي أحداثًا"
    actions = {e["action"] for e in entries}
    assert actions & {"auth.login", "cycle.completed", "risk_profile.kill_switch", "admin.setting_update"}
    paths = client.get("/openapi.json").json()["paths"]
    audit_paths = [p for p in paths if "audit" in p]
    assert audit_paths
    for path in audit_paths:
        assert set(paths[path].keys()) == {"get"}, "سجل التدقيق للقراءة فقط"


def test_role_change_requires_admin(client, admin_headers):
    email = unique_email("role")
    reg = client.post("/api/auth/register", json={"email": email, "password": "Strong#123", "full_name": "دور"}).json()
    uid = reg["user"]["id"]
    r = client.patch(f"/api/admin/users/{uid}", json={"role": "viewer"}, headers=admin_headers)
    assert r.status_code == 200
    users = client.get("/api/admin/users", headers=admin_headers).json()["users"]
    assert next(u for u in users if u["id"] == uid)["role"] == "viewer"
