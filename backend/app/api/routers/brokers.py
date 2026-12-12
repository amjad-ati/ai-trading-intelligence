"""حسابات الوسطاء — الربط عبر طبقة تكامل رسمية فقط، بدون كلمات مرور وسطاء."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...audit import log as audit
from ...brokers import BrokerError, available_brokers, get_adapter
from ...db import get_db
from ...models import BrokerAccount, User
from ...schemas import BrokerConnectIn
from ...secretbox import encrypt_json, fingerprint
from ...security import get_current_user
from ...utils import utcnow

router = APIRouter(tags=["brokers"])


@router.get("/brokers")
def list_brokers():
    return {
        "brokers": available_brokers(),
        "note_ar": "الوسيط الحقيقي غير متاح: يحتاج وثائق API رسمية وموافقة تكامل. لا تُخترع واجهات وسطاء.",
    }


@router.get("/broker-accounts")
def list_accounts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(BrokerAccount).filter(BrokerAccount.user_id == user.id).all()
    return {
        "accounts": [
            {
                "id": a.id,
                "broker_code": a.broker_code,
                "label": a.label,
                "environment": a.environment,
                "status": a.status,
                "account_number_masked": a.account_number_masked,
                "cash_balance": a.cash_balance,
                "permissions": a.permissions,
                "last_sync_at": a.last_sync_at.isoformat() if a.last_sync_at else None,
            }
            for a in rows
        ]
    }


@router.post("/broker-accounts", status_code=status.HTTP_201_CREATED)
def connect_account(payload: BrokerConnectIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    adapter = get_adapter(payload.broker_code)
    credentials = {"api_key": payload.api_key, "api_secret": payload.api_secret or ""}
    try:
        info = adapter.connect_account(credentials, label=payload.label)
    except BrokerError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    account = BrokerAccount(
        user_id=user.id,
        broker_code=payload.broker_code,
        label=payload.label,
        environment="paper",
        status="connected",
        credentials_enc=encrypt_json(credentials),
        credentials_fingerprint=fingerprint(credentials),
        permissions=info["permissions"],
        account_number_masked=info["account_number_masked"],
        cash_balance=info["balance"]["cash"],
        last_sync_at=utcnow(),
    )
    db.add(account)
    audit(db, actor=f"user:{user.id}", action="broker.connect", user_id=user.id, entity="broker_account",
          entity_id=account.id, after={"broker_code": payload.broker_code, "environment": "paper",
                                       "fingerprint": account.credentials_fingerprint})
    db.commit()
    return {"ok": True, "account_id": account.id, "account_number_masked": account.account_number_masked,
            "broker": "MOCK", "is_paper": True}


@router.post("/broker-accounts/{account_id}/sync")
def sync_account(account_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    account = db.get(BrokerAccount, account_id)
    if not account or account.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الحساب غير موجود")
    if account.status == "revoked":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "الحساب مُبطل")
    adapter = get_adapter(account.broker_code)
    try:
        result = adapter.sync_account(account.account_number_masked or "")
    except BrokerError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    account.last_sync_at = utcnow()
    db.commit()
    return result


@router.delete("/broker-accounts/{account_id}")
def revoke_account(account_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    account = db.get(BrokerAccount, account_id)
    if not account or account.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "الحساب غير موجود")
    account.status = "revoked"
    account.revoked_at = utcnow()
    account.credentials_enc = None  # إبطال فوري للسر
    audit(db, actor=f"user:{user.id}", action="broker.revoke", user_id=user.id, entity="broker_account", entity_id=account.id)
    db.commit()
    return {"ok": True, "status": account.status}
