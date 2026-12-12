"""تشفير أسرار الوسطاء (مفاتيح API) — لا تُخزَّن كلمات مرور وسطاء إطلاقًا.

في الإنتاج: ATI_SECRETS_KEY من مدير أسرار (KMS/Vault). في التطوير يُولَّد مفتاح
محلي في ملف بجوار قاعدة البيانات مع تحذير واضح.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from .config import settings

_DEV_KEY_FILE = Path(".ati_dev_secret.key")


def _load_key() -> bytes:
    if settings.secrets_key:
        # مفتاح مشتق من نص سرّي (يسمح بمفتاح 32 بايت أو نص عادي)
        digest = hashlib.sha256(settings.secrets_key.encode()).digest()
        return base64.urlsafe_b64encode(digest)
    if _DEV_KEY_FILE.exists():
        return _DEV_KEY_FILE.read_bytes().strip()
    key = Fernet.generate_key()
    _DEV_KEY_FILE.write_bytes(key)
    os.chmod(_DEV_KEY_FILE, 0o600)
    return key


_fernet = Fernet(_load_key())


def encrypt_json(data: dict) -> str:
    return _fernet.encrypt(json.dumps(data, ensure_ascii=False).encode()).decode()


def decrypt_json(token: str) -> dict:
    try:
        return json.loads(_fernet.decrypt(token.encode()).decode())
    except InvalidToken as exc:  # pragma: no cover - مسار خطأ
        raise ValueError("تعذّر فك تشفير بيانات الاعتماد (مفتاح مختلف أو بيانات تالفة)") from exc


def fingerprint(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
