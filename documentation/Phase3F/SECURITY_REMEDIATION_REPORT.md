# NYAYAVEDA — Phase 3F: Security Remediation Report

## Defects Found & Addressed Across Phase 3E → 3F
1. **Legacy OCR Classification UX Defect (Fixed on disk post-3E, served live after 3F demo restart):**
   - *Issue:* Pre-Phase-3E documents lacking stored word-confidence metadata displayed a misleading red `"Unreadable"` badge in `OcrReviewWorkspace.jsx`.
   - *Fix:* Updated `backend/app/services/document_service.py` to classify legacy un-scored documents as `"Legacy Extraction (Not Scored)"` (amber) with dynamically extracted fields/tables; updated badge colors in `frontend/src/components/OcrReviewWorkspace.jsx`.
2. **Audit Harness Alignment Fixes (Zero production security weakening):**
   - `phase3f_comprehensive_audit.py` originally checked `User.is_active`, `FirmMember.role`, HTTP `200` on logout, flat `storage/` path, and `app.routes` flattening (changed in FastAPI `0.168+` — verified via `app.openapi()` yielding 183 paths / 216 operations).
   - Fixed test script to match actual hardened production schema (`User.status`, `FirmMember.role_in_firm`, `204` logout, `rglob` backup check, separate throwaway account for refresh-replay revocation, and non-echoing prompt-injection canary).

## Genuine Open Observations (Documented, Not Altered in Phase 3F)
| Severity | Observation | Remediation Path |
|---|---|---|
| **Low** | `rate_limit.py` silently falls back to per-worker in-memory limiting if `rate_limit_buckets` is missing | Apply `015_rate_limits.sql` before enabling `RATE_LIMIT_BACKEND=postgres` in multi-worker production |
| **Low** | `encryption.py` derives a dev Fernet key from `JWT_SECRET_KEY` when `DATA_ENCRYPTION_KEY` is blank | Already blocked in `ENVIRONMENT=production` by `validate_runtime_security()` |
| **Info** | `plki_search` averages `360.7ms` across 21 refs on local SQLite | Enable PostgreSQL `pgvector` + GIN `tsvector` in production scaling |
| **Info** | Upstream `StarletteDeprecationWarning` (`httpx` → `httpx2`) in `TestClient` | Upgrade once Starlette/FastAPI stabilizes `httpx2` dependency |
| **Info** | No offline CVE feed run inside air-gapped sandbox | Run `pip-audit` and `npm audit` in CI before public launch |
