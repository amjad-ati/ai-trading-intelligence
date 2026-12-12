"""المصادقة: تسجيل، دخول، تحديث رمز، خروج، بيانات المستخدم الحالي."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ...audit import log as audit
from ...config import settings
from ...db import get_db
from ...models import User
from ...schemas import LoginIn, RefreshIn, RegisterIn, TokenOut, UserOut, UserUpdateIn
from ...security import (
    create_access_token,
    create_refresh_token,
    get_current_user,
    hash_password,
    revoke_refresh_token,
    rotate_refresh_token,
    verify_password,
)
from ...services import ensure_risk_profile, ensure_subscription
from ...utils import utcnow

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens(db: Session, user: User) -> TokenOut:
    return TokenOut(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(db, user),
        expires_in_minutes=settings.access_token_minutes,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "البريد مستخدم بالفعل")
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        locale=payload.locale,
        role="trader",
    )
    db.add(user)
    db.flush()
    ensure_subscription(db, user, "free")
    ensure_risk_profile(db, user)
    audit(db, actor=f"user:{user.id}", action="auth.register", user_id=user.id, entity="user", entity_id=user.id,
          ip=request.client.host if request.client else None)
    out = _tokens(db, user)
    db.commit()
    return out


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    ip = request.client.host if request.client else None
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "بيانات الدخول غير صحيحة")
    if user.locked_until and user.locked_until > utcnow():
        raise HTTPException(status.HTTP_423_LOCKED, "الحساب مقفل مؤقتًا بسبب محاولات دخول متكررة")
    if not verify_password(payload.password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.max_login_attempts:
            user.locked_until = utcnow() + timedelta(minutes=settings.login_lock_minutes)
            audit(db, actor="system", action="auth.locked", user_id=user.id, entity="user", entity_id=user.id, ip=ip)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "بيانات الدخول غير صحيحة")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "الحساب موقوف")
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = utcnow()
    ensure_subscription(db, user)
    ensure_risk_profile(db, user)
    audit(db, actor=f"user:{user.id}", action="auth.login", user_id=user.id, entity="user", entity_id=user.id, ip=ip)
    out = _tokens(db, user)
    db.commit()
    return out


@router.post("/refresh", response_model=TokenOut)
def refresh(payload: RefreshIn, db: Session = Depends(get_db)):
    result = rotate_refresh_token(db, payload.refresh_token)
    if not result:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "رمز التحديث غير صالح")
    user, _ = result
    out = _tokens(db, user)
    db.commit()
    return out


@router.post("/logout")
def logout(payload: RefreshIn, db: Session = Depends(get_db)):
    revoke_refresh_token(db, payload.refresh_token)
    db.commit()
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut)
def update_me(payload: UserUpdateIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    before = {"full_name": user.full_name, "locale": user.locale, "mfa_enabled": user.mfa_enabled}
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    audit(db, actor=f"user:{user.id}", action="user.update", user_id=user.id, entity="user", entity_id=user.id,
          before=before, after=payload.model_dump(exclude_none=True))
    db.commit()
    return UserOut.model_validate(user)
