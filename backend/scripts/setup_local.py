"""Create a private local configuration once without touching existing data."""
import os
from pathlib import Path
from secrets import token_urlsafe
from cryptography.fernet import Fernet

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists() or (root / "nyaya_veda.db").exists() or any((root / "storage").glob("**/*.*")):
    raise SystemExit("Existing configuration or data found. Keep the original database and encryption keys. Setup stopped.")
password = "Ny#" + token_urlsafe(18) + "7a"
values = {
    "ENVIRONMENT": "development",
    "ENABLE_PLKI": "true", "ENABLE_SHARED_LIBRARY": "true", "ENABLE_KNOWLEDGE_DRAFTING": "true",
    "DATABASE_URL": "sqlite:///./nyaya_veda.db",
    "REDIS_URL": "",
    "JWT_SECRET_KEY": token_urlsafe(48),
    "OTP_PEPPER": token_urlsafe(48),
    "DATA_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    "SEED_DEFAULT_ADMIN": "true",
    "DEFAULT_ADMIN_EMAIL": "admin@nyayaveda.in",
    "DEFAULT_ADMIN_PASSWORD": password,
    "OTP_DELIVERY_CHANNEL": "dev_sink",
    "ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS": "false",
    "OCR_LANGUAGES": "eng+tel+hin+tam+kan+mal+ben",
}
with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as fp:
    for key, value in values.items():
        fp.write(f"{key}='{value}'\n")
print("Created backend/.env. Use admin@nyayaveda.in and DEFAULT_ADMIN_PASSWORD from that file. Keep it private.")
