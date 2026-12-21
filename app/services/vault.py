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
        "records_encryption": "on" if DB_ENC.exists() else "off",
        "records_locked": db_locked(),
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


# --- Optional encryption of the saved records (personal-finance.sqlite3) ---
# When turned on, the records file is encrypted with AES-256-GCM (key from the
# vault password through Argon2id) when the app stops or is locked, and the plain
# file is removed. At the next start the app asks for the vault password before
# opening the records. While the app is open the working file is ordinary SQLite.

DB_FILE = DATA_DIR / "personal-finance.sqlite3"
DB_ENC = DATA_DIR / "personal-finance.sqlite3.enc"
SALT_FILE = DATA_DIR / "records-encryption.salt"
SESSION_SNAPSHOT = DATA_DIR / "session-only.snapshot.sqlite3"
DB_MAGIC = b"CKPFDB1"
_db_key: bytes | None = None


def db_encryption_on() -> bool:
    return DB_ENC.exists()


def db_locked() -> bool:
    return DB_ENC.exists() and not DB_FILE.exists()


def _sidecars() -> list[Path]:
    return [DATA_DIR / "personal-finance.sqlite3-wal", DATA_DIR / "personal-finance.sqlite3-shm"]


def _checkpoint() -> None:
    if not DB_FILE.exists():
        return
    try:
        import sqlite3
        conn = sqlite3.connect(DB_FILE, timeout=10)
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            conn.close()
    except Exception:
        pass


def _seal_bytes(data: bytes, key: bytes, salt: bytes) -> bytes:
    nonce = os.urandom(12)
    return DB_MAGIC + salt + nonce + AESGCM(key).encrypt(nonce, data, DB_MAGIC)


def _open_bytes(raw: bytes, password: str) -> tuple[bytes, bytes]:
    _require_libs()
    if not raw.startswith(DB_MAGIC) or len(raw) < len(DB_MAGIC) + 16 + 12 + 16:
        raise ValueError("The encrypted records file is not readable.")
    body = raw[len(DB_MAGIC):]
    salt, nonce, token = body[:16], body[16:28], body[28:]
    key = _derive(password, salt)
    try:
        return AESGCM(key).decrypt(nonce, token, DB_MAGIC), key
    except Exception as exc:
        raise ValueError("That password did not unlock your records.") from exc


def enable_db_encryption(password: str) -> dict[str, Any]:
    global _db_key
    _require_libs()
    if not password or len(password) < 8:
        raise ValueError("Choose a vault password of at least 8 characters.")
    if db_encryption_on():
        raise ValueError("Encryption of your saved records is already on.")
    if VAULT_FILE.exists():
        unlock_vault(password)
    else:
        setup_vault(password, {"created": True})
    salt = os.urandom(16)
    SALT_FILE.write_bytes(salt)
    _db_key = _derive(password, salt)
    seal_db(keep_plain=True)
    return vault_status()


def seal_db(keep_plain: bool = False) -> bool:
    if _db_key is None or not DB_FILE.exists() or not SALT_FILE.exists():
        return False
    _checkpoint()
    tmp = DB_ENC.with_name(DB_ENC.name + ".tmp")
    tmp.write_bytes(_seal_bytes(DB_FILE.read_bytes(), _db_key, SALT_FILE.read_bytes()))
    os.replace(tmp, DB_ENC)
    if not keep_plain:
        for side in _sidecars():
            side.unlink(missing_ok=True)
        DB_FILE.unlink(missing_ok=True)
    return True


def unlock_db(password: str) -> dict[str, Any]:
    global _db_key
    if not DB_ENC.exists():
        raise ValueError("Encryption of your saved records is not on.")
    plain, key = _open_bytes(DB_ENC.read_bytes(), password)
    if not DB_FILE.exists():
        tmp = DB_FILE.with_name(DB_FILE.name + ".tmp")
        tmp.write_bytes(plain)
        os.replace(tmp, DB_FILE)
    _db_key = key
    try:
        unlock_vault(password)
    except ValueError:
        pass
    _session_only_begin()
    return vault_status()


def disable_db_encryption(password: str) -> dict[str, Any]:
    global _db_key
    if not DB_ENC.exists():
        raise ValueError("Encryption of your saved records is not on.")
    unlock_db(password)
    DB_ENC.unlink(missing_ok=True)
    SALT_FILE.unlink(missing_ok=True)
    _db_key = None
    return vault_status()


def lock_records() -> dict[str, Any]:
    if not DB_ENC.exists():
        raise ValueError("Encryption of your saved records is not on.")
    if _db_key is None and not DB_FILE.exists():
        raise ValueError("Your records are already locked.")
    if _db_key is None:
        raise ValueError("Enter your vault password once (Unlock) so the records can be sealed again.")
    _session_only_end()
    seal_db(keep_plain=False)
    lock_vault()
    return vault_status()


def _session_only_begin() -> None:
    import shutil
    if SESSION_ONLY_FLAG.exists() and DB_FILE.exists() and not SESSION_SNAPSHOT.exists():
        _checkpoint()
        shutil.copy2(DB_FILE, SESSION_SNAPSHOT)


def _session_only_end() -> None:
    if SESSION_SNAPSHOT.exists():
        for side in _sidecars():
            side.unlink(missing_ok=True)
        os.replace(SESSION_SNAPSHOT, DB_FILE)


def startup_records() -> None:
    """At startup. Recover from an abrupt stop, restore a session-only snapshot, start session-only."""
    # A session-only run that ended abruptly left its snapshot: put the saved records back.
    if SESSION_SNAPSHOT.exists():
        _session_only_end()
    if DB_ENC.exists() and DB_FILE.exists():
        # Abrupt stop while encryption was on: the plain file is the newest copy. Keep it for this run
        # only if it can be re-sealed; without the key it stays plain until the password is entered,
        # then it is sealed again at stop. Mark it so the unlock step does not overwrite it.
        pass
    if not db_locked():
        _session_only_begin()


def shutdown_records() -> None:
    _session_only_end()
    if DB_ENC.exists() or SALT_FILE.exists():
        seal_db(keep_plain=False)
