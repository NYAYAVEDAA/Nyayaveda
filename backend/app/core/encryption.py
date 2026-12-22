"""Authenticated encryption-at-rest (MultiFernet key rotation) & storage path confinement helpers."""

import base64
import hashlib
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from fastapi import HTTPException, status

from app.core.config import get_settings

ENC_TEXT_PREFIX = "NYAYA_ENC_V1:"
ENC_BYTES_PREFIX = b"NYAYA_ENC_V1:"


def _derive_dev_key(secret: str) -> bytes:
    digest = hashlib.sha256(f"nyaya-data-key:{secret}".encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def generate_fernet_key() -> str:
    """Generate a new CSPRNG Fernet encryption key (never logged or applied automatically)."""
    return Fernet.generate_key().decode("ascii")


def derive_legacy_key_for_migration(jwt_secret_key: str) -> str:
    """Return the legacy dev Fernet key derived from JWT_SECRET_KEY for controlled key migration.

    Operators migrating from unset DATA_ENCRYPTION_KEY to a dedicated key should place this
    derived key temporarily in DATA_ENCRYPTION_PREVIOUS_KEYS (never in source control or logs)
    until all records are re-encrypted under the new primary key.
    """
    return _derive_dev_key(jwt_secret_key).decode("ascii")


def _get_fernet() -> MultiFernet:
    """Build MultiFernet using primary DATA_ENCRYPTION_KEY + rotated DATA_ENCRYPTION_PREVIOUS_KEYS."""
    settings = get_settings()
    keys: list[Fernet] = []
    if settings.DATA_ENCRYPTION_KEY:
        keys.append(Fernet(settings.DATA_ENCRYPTION_KEY.strip().encode("utf-8")))
    else:
        keys.append(Fernet(_derive_dev_key(settings.JWT_SECRET_KEY)))

    if settings.DATA_ENCRYPTION_PREVIOUS_KEYS:
        for prev in settings.DATA_ENCRYPTION_PREVIOUS_KEYS.split(","):
            cleaned = prev.strip()
            if cleaned:
                keys.append(Fernet(cleaned.encode("utf-8")))

    return MultiFernet(keys)


def encrypt_bytes(raw: bytes) -> bytes:
    """Encrypt binary file contents before persisting to disk using active primary key."""
    if raw.startswith(ENC_BYTES_PREFIX):
        return raw
    token = _get_fernet().encrypt(raw)
    return ENC_BYTES_PREFIX + token


def decrypt_bytes(stored: bytes) -> bytes:
    """Decrypt stored binary contents across active & rotated keys."""
    if not stored.startswith(ENC_BYTES_PREFIX):
        return stored
    token = stored[len(ENC_BYTES_PREFIX) :]
    try:
        return _get_fernet().decrypt(token)
    except InvalidToken as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to decrypt stored document.",
        ) from exc


def rotate_encrypted_bytes(stored: bytes) -> bytes:
    """Re-encrypt stored binary ciphertext under the current primary key via MultiFernet.rotate."""
    if not stored.startswith(ENC_BYTES_PREFIX):
        return encrypt_bytes(stored)
    token = stored[len(ENC_BYTES_PREFIX) :]
    try:
        return ENC_BYTES_PREFIX + _get_fernet().rotate(token)
    except InvalidToken as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to rotate ciphertext with configured keys.",
        ) from exc


def encrypt_text(plain: str | None) -> str | None:
    """Encrypt sensitive legal text before storing in PostgreSQL/SQLite."""
    if plain is None or plain == "":
        return plain
    if plain.startswith(ENC_TEXT_PREFIX):
        return plain
    token = _get_fernet().encrypt(plain.encode("utf-8")).decode("ascii")
    return ENC_TEXT_PREFIX + token


def decrypt_text(stored: str | None) -> str | None:
    """Decrypt sensitive legal text across active & previous keys transparently."""
    if stored is None or stored == "":
        return stored
    if not stored.startswith(ENC_TEXT_PREFIX):
        return stored
    token = stored[len(ENC_TEXT_PREFIX) :].encode("ascii")
    try:
        return _get_fernet().decrypt(token).decode("utf-8")
    except InvalidToken as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to decrypt stored legal record.",
        ) from exc


def rotate_encrypted_text(stored: str | None) -> str | None:
    """Re-encrypt stored text ciphertext under the current primary key via MultiFernet.rotate."""
    if stored is None or stored == "":
        return stored
    if not stored.startswith(ENC_TEXT_PREFIX):
        return encrypt_text(stored)
    token = stored[len(ENC_TEXT_PREFIX) :].encode("ascii")
    try:
        rotated = _get_fernet().rotate(token).decode("ascii")
        return ENC_TEXT_PREFIX + rotated
    except InvalidToken as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to rotate stored text ciphertext.",
        ) from exc


def safe_resolve_storage_path(file_path: str) -> Path:
    """Resolve a stored file path and ensure it remains strictly inside STORAGE_DIR."""
    settings = get_settings()
    root = settings.storage_root_path
    resolved = Path(file_path).resolve()
    if not resolved.is_relative_to(root):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid storage path reference.",
        )
    return resolved


def secure_delete_file(file_path: str | None) -> None:
    """Overwrite and remove a stored file safely within STORAGE_DIR."""
    if not file_path:
        return
    try:
        target = safe_resolve_storage_path(file_path)
    except HTTPException:
        return
    if target.exists() and target.is_file():
        try:
            size = target.stat().st_size
            if size > 0:
                target.write_bytes(b"\x00" * min(size, 65536))
        except OSError:
            pass
        target.unlink(missing_ok=True)
