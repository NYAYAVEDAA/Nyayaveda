"""Cross-platform Encrypted PostgreSQL Backup & Disaster Recovery Script (Phase 11)."""

import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import urlparse

from cryptography.fernet import Fernet

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.config import get_settings
from app.core.encryption import _derive_dev_key


def _resolve_pg_bin(exe_name: str) -> str:
    local_bin = ROOT_DIR.parent / ".postgres" / "pgsql" / "bin" / f"{exe_name}.exe"
    if local_bin.is_file():
        return str(local_bin)
    found = shutil.which(exe_name)
    if found:
        return found
    raise FileNotFoundError(f"PostgreSQL utility '{exe_name}' not found.")


def _backup_fernet() -> Fernet:
    settings = get_settings()
    if settings.DATA_ENCRYPTION_KEY:
        return Fernet(settings.DATA_ENCRYPTION_KEY.strip().encode("utf-8"))
    return Fernet(_derive_dev_key(settings.JWT_SECRET_KEY))


def create_encrypted_backup(*, database_url: str, out_file: Path) -> Path:
    parsed = urlparse(database_url.replace("postgresql+pg8000://", "postgresql://"))
    pg_dump = _resolve_pg_bin("pg_dump")
    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = parsed.password

    cmd = [
        pg_dump,
        "-h",
        parsed.hostname or "127.0.0.1",
        "-p",
        str(parsed.port or 5432),
        "-U",
        parsed.username or "postgres",
        "-d",
        (parsed.path or "/nyaya_veda").lstrip("/"),
    ]
    res = subprocess.run(cmd, env=env, capture_output=True, check=True)
    compressed = gzip.compress(res.stdout, compresslevel=6)
    encrypted = _backup_fernet().encrypt(compressed)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_bytes(encrypted)
    return out_file


def restore_encrypted_backup(*, database_url: str, backup_file: Path) -> None:
    parsed = urlparse(database_url.replace("postgresql+pg8000://", "postgresql://"))
    psql = _resolve_pg_bin("psql")
    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = parsed.password

    decrypted = _backup_fernet().decrypt(backup_file.read_bytes())
    sql_bytes = gzip.decompress(decrypted)

    cmd = [
        psql,
        "-h",
        parsed.hostname or "127.0.0.1",
        "-p",
        str(parsed.port or 5432),
        "-U",
        parsed.username or "postgres",
        "-d",
        (parsed.path or "/nyaya_veda").lstrip("/"),
        "-v",
        "ON_ERROR_STOP=1",
    ]
    subprocess.run(cmd, input=sql_bytes, env=env, capture_output=True, check=True)
