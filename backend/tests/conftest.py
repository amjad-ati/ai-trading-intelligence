import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TEST_DB = ROOT / "test_ati.db"
for suffix in ("", "-wal", "-shm"):
    p = pathlib.Path(str(TEST_DB) + suffix)
    if p.exists():
        p.unlink()

os.environ["ATI_ENV"] = "test"
os.environ["ATI_DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["ATI_JWT_SECRET"] = "test-secret-key"
os.environ["ATI_SECRETS_KEY"] = "test-secrets-key"
os.environ["ATI_RATE_LIMIT_PER_MINUTE"] = "100000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database():
    """تهيئة قاعدة الاختبار مرة واحدة، حتى تعمل اختبارات الوحدات بدون TestClient."""
    from app.db import SessionLocal, init_db
    from app.seed import run_seed

    init_db()
    db = SessionLocal()
    try:
        run_seed(db)
    finally:
        db.close()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def demo_token(client):
    r = client.post("/api/auth/login", json={"email": "demo@ati.local", "password": "Demo#2026"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture()
def demo_headers(demo_token):
    return {"Authorization": f"Bearer {demo_token}"}


@pytest.fixture()
def admin_headers(client):
    r = client.post("/api/auth/login", json={"email": "admin@ati.local", "password": "Admin#2026"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def unique_email(prefix: str = "user") -> str:
    import uuid

    return f"{prefix}-{uuid.uuid4().hex[:8]}@test.example.com"
