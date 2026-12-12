"""سجل تدقيق إلحاقي — كل تغيير حساس يُكتب هنا ولا يُعدَّل ولا يُحذف."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from .models import AuditLog


def _safe(value: Any) -> Any:
    if value is None or isinstance(value, (int, float, bool, str)):
        return value
    if isinstance(value, dict):
        return {str(k): _safe(v) for k, v in value.items() if k not in {"password", "password_hash", "secret", "api_secret"}}
    if isinstance(value, (list, tuple)):
        return [_safe(v) for v in value[:50]]
    return str(value)[:300]


def log(
    db: Session,
    *,
    actor: str,
    action: str,
    user_id: str | None = None,
    entity: str = "",
    entity_id: str | None = None,
    before: Any = None,
    after: Any = None,
    ip: str | None = None,
    request_id: str | None = None,
) -> AuditLog:
    row = AuditLog(
        user_id=user_id,
        actor=actor,
        action=action,
        entity=entity,
        entity_id=entity_id,
        before=_safe(before),
        after=_safe(after),
        ip=ip,
        request_id=request_id,
    )
    db.add(row)
    return row


def serialize(row: AuditLog) -> dict:
    return {
        "id": row.id,
        "ts": row.ts.isoformat() if row.ts else None,
        "actor": row.actor,
        "action": row.action,
        "entity": row.entity,
        "entity_id": row.entity_id,
        "before": row.before,
        "after": row.after,
        "user_id": row.user_id,
        "ip": row.ip,
    }


__all__ = ["log", "serialize", "json"]
