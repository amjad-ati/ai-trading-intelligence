"""نقطة دخول المنصة (FastAPI) — REST + WebSocket، مع حدود معدل وحماية أساسية."""
from __future__ import annotations

import os
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import settings
from .db import SessionLocal, init_db
from .seed import run_seed
from .services import seed_plans, seed_settings

from .api.routers import admin, auth, brokers, market, orders, plans, portfolio, risk, signals, ws


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_plans(db)
        seed_settings(db)
        run_seed(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AI Trading Intelligence",
    version=__version__,
    description=(
        "منصة SaaS لتحليل وإدارة التداول في السوق السعودي. "
        "المرحلة الحالية: تحليل وإشارات وتداول ورقي على بيانات موسومة، بلا أي أوامر حقيقية."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_buckets: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    ip = request.client.host if request.client else "unknown"
    # حد معدل بسيط في الذاكرة (في الإنتاج: Redis)
    now = time.monotonic()
    bucket = _buckets[ip]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_per_minute:
        return JSONResponse({"detail": "تجاوزت حد الطلبات المسموح. أعد المحاولة بعد قليل."},
                            status_code=status.HTTP_429_TOO_MANY_REQUESTS)
    bucket.append(now)

    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["x-frame-options"] = "DENY"
    response.headers["referrer-policy"] = "no-referrer"
    return response


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "environment": settings.environment,
            "live_trading_enabled": settings.live_trading_enabled}


@app.get("/api/meta")
def meta():
    return {
        "name": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
        "modes": [
            {"code": "analysis", "name_ar": "وضع التحليل", "detail_ar": "تحليل وتوصيات دون أي تنفيذ"},
            {"code": "approval", "name_ar": "وضع الموافقة", "detail_ar": "يقترح الأمر وينتظر موافقة العميل"},
            {"code": "autonomous", "name_ar": "وضع التداول الآلي", "detail_ar": "تنفيذ آلي ورقي ضمن حدود المخاطر"},
        ],
        "live_trading_enabled": settings.live_trading_enabled,
        "execution_environment": "PAPER_MOCK",
        "data_provider": "synthetic",
        "disclaimers_ar": [
            "بيانات السوق الحالية مولَّدة للاختبار (SYNTHETIC) وليست بيانات تداول حقيقية.",
            "كل أوامر التنفيذ ورقيّة عبر Mock Broker، ولا تُرسَل أي أوامر حقيقية.",
            "ربط الوسيط الحقيقي وبيانات تداول يحتاجان ترخيصًا وموافقات رسمية.",
            "لا تقدّم المنصة أي وعد بعائد أو ضمان نتائج، والأرقام المعروضة نتائج تداول ورقي.",
        ],
    }


for r in (auth.router, plans.router, risk.router, brokers.router, market.router, signals.router,
          orders.router, portfolio.router, admin.router):
    app.include_router(r, prefix="/api")

app.include_router(ws.router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):  # pragma: no cover
    return JSONResponse({"detail": "خطأ داخلي غير متوقع", "type": exc.__class__.__name__}, status_code=500)

# ---------------------------------------------------------------------------
# خدمة الواجهة الأمامية (Next.js static export) من نفس عملية FastAPI.
# المسار الافتراضي: backend/static — ويمكن تغييره بـATI_STATIC_DIR.
# يُركَّب بعد كل مسارات الـAPI حتى تبقى /api و/health لها الأولوية.
# ---------------------------------------------------------------------------
STATIC_DIR = Path(os.environ.get("ATI_STATIC_DIR") or (Path(__file__).resolve().parent.parent / "static"))
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="web")
