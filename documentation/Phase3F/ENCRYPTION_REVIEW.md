# NYAYAVEDA — Phase 3F: Encryption Review

## Design (`backend/app/core/encryption.py`)
- **Algorithm:** Authenticated symmetric encryption using `cryptography.fernet.MultiFernet` (AES-128-CBC + HMAC-SHA256).
- **Ciphertext Envelope:** Explicit prefixes `NYAYA_ENC_V1:` (text & binary) prevent double-encryption and support transparent plaintext migration reads.
- **Key Rotation:** Supports `DATA_ENCRYPTION_KEY` (primary) plus comma-separated `DATA_ENCRYPTION_PREVIOUS_KEYS`, with `rotate_encrypted_bytes()` and `rotate_encrypted_text()` helpers delegating to `MultiFernet.rotate()`.
- **Storage Path Confinement:** `safe_resolve_storage_path()` resolves canonical path and enforces `.is_relative_to(settings.storage_root_path)` (`403` on escape attempts).
- **Best-Effort Secure Delete:** `secure_delete_file()` overwrites up to 64 KiB with zero bytes before unlinking (subject to OS/SSD wear-leveling limits).

## Live Encryption-at-Rest Verification (`phase3f_comprehensive_audit.py`)
| Asset | Verified Plaintext Absent? | Round-Trip Match? |
|---|---|---|
| Uploaded document bytes on disk | **PASS** (`doc_file_encrypted_on_disk=true`) | **PASS** (`original_sha256_match=true`) |
| `Document.extracted_text` DB column | **PASS** (`doc_extracted_text_encrypted=true`) | **PASS** |
| `doc_metadata_json.ocr_raw_encrypted` | **PASS** (`ocr_raw_encrypted=true`) | **PASS** |
| `DraftAutosave.encrypted_content` | **PASS** (`autosave_encrypted=true`) | **PASS** |

## Findings & Recommendations
- **Finding (Low — Dev Fallback Design):** When `DATA_ENCRYPTION_KEY` is empty in dev/test, `_get_fernet()` derives a Fernet key via SHA-256 from `JWT_SECRET_KEY`. Production startup strictly **blocks** this via `validate_runtime_security()` (`app/core/config.py:221-222`).
- **Operational Guidance:** Back up `DATA_ENCRYPTION_KEY` separately from database backups; never rotate/remove an old key until all stored rows and files are re-encrypted under the new primary key.
