"""المصادقة والتفويض: تجزئة كلمات المرور، JWT، وأدوار RBAC.

قرار تصميمي: تجزئة كلمات المرور بـPBKDF2-HMAC-SHA256 (مكتبة بايثون القياسية)
بعدد تكرارات عالٍ، بدون تخزين أي كلمة مرور نصية.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import RefreshToken, User
from .utils import utcnow

PBKDF2_ROUNDS = 260_000
bearer = HTTPBearer(auto_error=False)

ROLE_ORDER = {"viewer": 1, "trader": 2, "admin": 3}


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("كلمة المرور يجب أن تكون 8 أحرف على الأقل")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, rounds, salt_b64, hash_b64 = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt_b64), int(rounds))
        return hmac.compare_digest(dk, base64.b64decode(hash_b64))
    except (ValueError, TypeError):
        return False


def create_access_token(user: User) -> str:
    # مهم: حساب الطوابع الزمنية بتوقيت UTC واعٍ (aware). استخدام datetime ساذج مع
    # .timestamp() يفسّره بتوقيت الخادم المحلي، فتخرج رموز منتهية فورًا على أي خادم
    # لا يعمل بتوقيت UTC.
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.id,
        "email": user.email,
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_minutes)).timestamp()),
        "typ": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(db: Session, user: User) -> str:
    raw = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw.encode()).hexdigest(),
            expires_at=utcnow() + timedelta(days=settings.refresh_token_days),
        )
    )
    return raw


def rotate_refresh_token(db: Session, raw: str) -> tuple[User, str] | None:
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if not row or row.revoked_at is not None or row.expires_at < utcnow():
        return None
    row.revoked_at = utcnow()
    user = db.get(User, row.user_id)
    if not user or not user.is_active:
        return None
    return user, create_refresh_token(db, user)


def revoke_refresh_token(db: Session, raw: str) -> bool:
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if not row:
        return False
    row.revoked_at = utcnow()
    return True


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:  # pragma: no cover - مسار خطأ
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "رمز دخول غير صالح أو منتهي") from exc


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "مطلوب تسجيل الدخول")
    payload = decode_token(creds.credentials)
    if payload.get("typ") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "نوع الرمز غير صحيح")
    user = db.get(User, payload.get("sub"))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "الحساب غير متاح")
    return user


def require_role(minimum: str):
    def _dep(user: User = Depends(get_current_user)) -> User:
        if ROLE_ORDER.get(user.role, 0) < ROLE_ORDER[minimum]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "لا تملك صلاحية لهذا الإجراء")
        return user

    return _dep


require_admin = require_role("admin")
require_trader = require_role("trader")
