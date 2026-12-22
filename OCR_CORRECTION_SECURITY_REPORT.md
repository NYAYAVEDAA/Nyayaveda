# OCR Correction Security & Confidentiality Report — Phase 3E

- **Original Evidence Integrity:** Uploaded file bytes are encrypted with `encrypt_bytes()` and verified immutable (`content_sha256` identical before/after corrections & preview rotations).
- **Encrypted Raw OCR & Revision History:** `ocr_raw_encrypted` and every entry in `ocr_revisions` are Fernet-encrypted at rest (verified raw string `"Survey No. 45/4"` absent from stored DB JSON ciphertext).
- **Optimistic Concurrency:** Stale `expected_revision` returns HTTP `409 Conflict` instead of overwriting newer corrections.
- **Strict ACL & Revocation:** `GET/POST /documents/{id}/ocr-review` and `GET /documents/{id}/preview-page` enforce `get_document_with_acl()` — outsiders and revoked juniors receive HTTP `403`.
- **Zero Plaintext Browser Storage:** `OcrReviewWorkspace.jsx` never stores confidential OCR text in `localStorage`.
- **Untrusted Content Handling:** All extracted OCR text is treated strictly as untrusted data; never executed as instructions.
