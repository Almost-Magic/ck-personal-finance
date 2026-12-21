"""Optional encrypted vault: AES-256-GCM with Argon2id. Password is never stored."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

try:
    from argon2.low_level import Type, hash_secret_raw
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    VAULT_LIBS = True
except ImportError:  # bundled runtime without the optional libraries
    VAULT_LIBS = False
    Type = hash_secret_raw = AESGCM = None

from app.config import DATA_DIR, init_data_dir

VAULT_FILE = DATA_DIR / "vault.bin"
SESSION_ONLY_FLAG = DATA_DIR / "session-only.flag"
_unlocked_key: bytes | None = None


def _derive(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=3,
        memory_cost=64 * 1024,
        parallelism=2,
        hash_len=32,
        type=Type.ID,
    )


def _require_libs() -> None:
    if not VAULT_LIBS:
        raise ValueError("Vault encryption libraries are not installed in this copy.")


def vault_status() -> dict[str, Any]:
    init_data_dir()
    return {
        "encryption_available": VAULT_LIBS,
        "vault_present": VAULT_FILE.exists(),
        "unlocked": _unlocked_key is not None,
        "session_only": SESSION_ONLY_FLAG.exists(),
        "algorithm": "AES-256-GCM",
        "kdf": "Argon2id",
        "password_stored": False,
        "recovery": "If the password is forgotten, the vault cannot be recovered.",
    }


def setup_vault(password: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    _require_libs()
    if not password or len(password) < 8:
        raise ValueError("Choose a vault password of at least 8 characters.")
    init_data_dir()
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = _derive(password, salt)
    data = json.dumps(payload or {"created": True}, ensure_ascii=False).encode("utf-8")
    token = AESGCM(key).encrypt(nonce, data, None)
    VAULT_FILE.write_bytes(b"CKPF1" + salt + nonce + token)
    global _unlocked_key
    _unlocked_key = key
    return vault_status()


def unlock_vault(password: str) -> dict[str, Any]:
    _require_libs()
    if not VAULT_FILE.exists():
        raise ValueError("No vault has been set up yet.")
    raw = VAULT_FILE.read_bytes()
    if not raw.startswith(b"CKPF1") or len(raw) < 5 + 16 + 12 + 16:
        raise ValueError("The vault file is not readable.")
    salt = raw[5:21]
    nonce = raw[21:33]
    token = raw[33:]
    key = _derive(password, salt)
    try:
        plain = AESGCM(key).decrypt(nonce, token, None)
    except Exception as exc:
        raise ValueError("That password did not unlock the vault.") from exc
    global _unlocked_key
    _unlocked_key = key
    return {"unlocked": True, "payload": json.loads(plain.decode("utf-8")), **vault_status()}


def lock_vault() -> dict[str, Any]:
    global _unlocked_key
    _unlocked_key = None
    return vault_status()


def save_vault(password: str, payload: dict[str, Any]) -> dict[str, Any]:
    unlock_vault(password)
    return setup_vault(password, payload)


def set_session_only(enabled: bool) -> dict[str, Any]:
    init_data_dir()
    if enabled:
        SESSION_ONLY_FLAG.write_text("1\n", encoding="utf-8")
    elif SESSION_ONLY_FLAG.exists():
        SESSION_ONLY_FLAG.unlink()
    return vault_status()
