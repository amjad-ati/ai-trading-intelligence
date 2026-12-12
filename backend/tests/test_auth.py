from tests.conftest import unique_email


def test_register_login_and_me(client):
    email = unique_email("reg")
    r = client.post("/api/auth/register", json={"email": email, "password": "Strong#123", "full_name": "مستخدم اختبار"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["user"]["email"] == email
    assert body["user"]["role"] == "trader"
    token = body["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    # الخطة الافتراضية والمخاطر أُنشئتا تلقائيًا
    prof = client.get("/api/risk-profile", headers={"Authorization": f"Bearer {token}"})
    assert prof.status_code == 200
    assert prof.json()["trading_mode"] == "analysis"


def test_duplicate_email_rejected(client):
    email = unique_email("dup")
    payload = {"email": email, "password": "Strong#123", "full_name": "تكرار"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_wrong_password_rejected(client):
    email = unique_email("wrong")
    client.post("/api/auth/register", json={"email": email, "password": "Strong#123", "full_name": "خطأ"})
    r = client.post("/api/auth/login", json={"email": email, "password": "bad-password"})
    assert r.status_code == 401


def test_refresh_rotates_and_revokes(client):
    email = unique_email("ref")
    reg = client.post("/api/auth/register", json={"email": email, "password": "Strong#123", "full_name": "تجديد"}).json()
    r = client.post("/api/auth/refresh", json={"refresh_token": reg["refresh_token"]})
    assert r.status_code == 200
    new_token = r.json()["refresh_token"]
    assert new_token != reg["refresh_token"]
    # الرمز القديم صار مُبطلاً
    assert client.post("/api/auth/refresh", json={"refresh_token": reg["refresh_token"]}).status_code == 401


def test_viewer_cannot_run_cycle(client):
    email = unique_email("viewer")
    reg = client.post("/api/auth/register", json={"email": email, "password": "Strong#123", "full_name": "مشاهد"}).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    # نغيّر الدور إلى viewer من قاعدة البيانات مباشرة (محاكاة إعداد إداري)
    from app.db import SessionLocal
    from app.models import User

    db = SessionLocal()
    user = db.query(User).filter(User.email == email).first()
    user.role = "viewer"
    db.commit()
    db.close()
    assert client.post("/api/cycles/run", headers=headers).status_code == 403


def test_unauthenticated_access_blocked(client):
    assert client.get("/api/portfolio").status_code == 401
    assert client.get("/api/admin/users").status_code == 401


def test_access_token_is_not_expired_on_issue(client):
    """حماية من خطأ المناطق الزمنية: رمز صادر الآن يجب أن يكون صالحًا فورًا."""
    import jwt

    from app.config import settings

    email = unique_email("tz")
    reg = client.post("/api/auth/register", json={"email": email, "password": "Strong#123", "full_name": "توقيت"}).json()
    payload = jwt.decode(reg["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    assert payload["exp"] > payload["iat"]
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {reg['access_token']}"})
    assert r.status_code == 200
