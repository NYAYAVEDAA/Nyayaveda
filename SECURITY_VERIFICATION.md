# Security Verification — Phase 3C.1

## Production & Safety Boundaries Verified
- **`backend/.env`:** Unmodified — SHA-256 confirmed `C1A51B111B12D8F3B3470C21AC4EB6C7FF431B281DF978790A142DC9FA46B658`.
- **Live Neon PostgreSQL:** Zero connections, zero reads/writes, zero migrations (`015`, `016`, `017` remain pending approval after backup branch).
- **Redis:** Strictly absent (zero dependencies or configuration).
- **Neural Embeddings / PyTorch:** Strictly absent (Phase 3B remains postponed).
- **External AI / Legal Research:** `ENABLE_EXTERNAL_RESEARCH=false`, `ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`, `ALLOW_EXTERNAL_EMBEDDINGS=false`.
- **Credentials:** Demo passwords rotated in Phase 3C audit and stored locally only in `demo_data/demo_credentials_local.txt`; deep regex scan verifies **`0` credential leaks** in reports and ZIP archives.

## Application Security Controls Re-Verified Fresh
- **Authentication, RBAC, CSRF, Replay Detection, IDOR:** Verified via Playwright E2E `auth_security.spec.js` (sequential & parallel) and backend `pytest`.
- **PLKI Approval & Cross-Case Isolation:** Verified across all 90 scenarios (`18 × 5`) — unapproved, outsider, and cross-case references strictly excluded from every template.
- **Encrypted Backend Autosave:** Ciphertext at rest, immutable `DraftVersion` isolation, optimistic `409 Conflict`, revoked junior denied (`403/404`), outsider denied (`403/404`), post-logout token rejected (`401`).
- **Court Export Separation:** `docx_leaks=[]`, `pdf_leaks=[]`; internal review appendix strictly confined to separate `GET /export-report` DOCX.
