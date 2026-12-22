# NYAYAVEDA — Phase 3F: Document Security Report

## Upload Validation Controls (`backend/app/core/upload_security.py`)
- Rejects null bytes (`\x00`) and path traversal (`..` segments) with `400 Bad Request`.
- Enforces extension allowlist (`.pdf`, `.docx`, `.txt`, `.md`, `.png`, `.jpg`, `.jpeg`).
- Rejects empty uploads (`400`) and files exceeding `MAX_UPLOAD_SIZE_MB` (`413`).
- Blocks executable signatures (`MZ`, `\x7fELF`, `#!`, Mach-O) and active markup markers (`<script`, `<svg`, `<!doctype html`, `<html`).
- Verifies binary magic bytes for PDF (`%PDF-`), PNG (`\x89PNG\r\n\x1a\n`), JPEG (`\xff\xd8\xff`), DOCX (`PK\x03\x04`), and valid UTF-8 with zero NUL bytes for `.txt`/`.md`.
- Deduplicates identical documents per case via SHA-256 (`409 Conflict`).

## Live Verification Results (`phase3f_comprehensive_audit.py`)
| Check | Result |
|---|---|
| Executable upload (`evil.exe`) rejected | **PASS** (`bad_ext_rejected=true`) |
| Duplicate SHA-256 upload rejected (`409`) | **PASS** (`duplicate_rejected_409=true`) |
| Path traversal filename (`../../outside_escape.txt`) blocked / confined | **PASS** (`path_traversal_safe=true`) |
| Stored bytes encrypted on disk (`NYAYA_ENC_V1:`) | **PASS** (`doc_file_encrypted_on_disk=true`) |
| Decrypted SHA-256 matches original bytes | **PASS** (`original_sha256_match=true`) |
| `Document.extracted_text` encrypted in DB | **PASS** (`doc_extracted_text_encrypted=true`) |
| `ocr_raw_encrypted` preserves raw evidence separately | **PASS** (`ocr_raw_encrypted=true`) |
| Unauthorized user blocked from `preview-page` PNG | **PASS** (`outsider_blocked_preview=true`) |
| Legacy pre-3E doc classified `"Legacy Extraction (Not Scored)"` (amber) | **PASS** (`legacy_extraction_not_scored_badge=true`) |
