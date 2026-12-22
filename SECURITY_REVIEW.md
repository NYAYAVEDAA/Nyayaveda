# Security Review — Phase 3C

## Safety Boundaries Verified
- **Production `.env`:** Never modified. SHA-256 preserved (`c1a51b111b12d8f3`).
- **Live Neon PostgreSQL:** Never connected to, read from, modified, or migrated during Phase 3C.
- **Redis:** Strictly absent — zero Redis dependencies, URLs, or services added.
- **Neural Models / PyTorch:** Strictly absent — Phase 3B remains postponed to Future Scope.
- **External AI & Research Flags:** `ENABLE_EXTERNAL_RESEARCH=false`, `ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`, `ALLOW_EXTERNAL_EMBEDDINGS=false`.

## Security Controls Added / Preserved
1. **Encrypted Backend Autosave (`draft_autosaves`):** Fernet encryption at rest; strict `(draft_id, owner_id)` isolation; `409 Conflict` optimistic concurrency; legacy plaintext `localStorage` recovery & purge; zero plaintext confidential draft persistence in browser storage.
2. **Confidentiality & ACL Enforcement:** Every new Phase 3C endpoint (`intelligence`, `quality`, `tools`, `autosave`, `export-report`) requires `ADVOCATE/SENIOR/JUNIOR/ADMIN` role + `assert_case_access` / `_assert_draft_access`.
3. **PLKI Approval & Revocation Isolation:** Unapproved private notes, outsider references, and revoked `CaseApproval` rows are excluded from generated drafts, case intelligence, and drafting tools.
4. **Court Copy Separation:** `=== INTERNAL ADVOCATE REVIEW NOTES ===` and `=== INTERNAL AUTHORITY TRACE ===` are automatically stripped from court-facing DOCX/PDF exports; internal lawyer review data exports separately via `GET /drafts/{draft_id}/export-report`.
5. **Approval Invalidation on Edit:** Any committed manual edit or restore invalidates prior approval (`review_status != approved`) and preserves immutable `DraftVersion` snapshots.
6. **Privacy-Safe Audit Trail:** `AI_DRAFT_TOOL_RUN`, `AI_DRAFT_AUTOSAVED`, and `AI_DRAFT_INTERNAL_REPORT_EXPORTED` log metadata only — zero draft text or secrets.

## Known Residual Security Items (Before Production Cutover)
- Live Neon PostgreSQL migrations `015_rate_limits.sql`, `016_plki_advanced.sql`, and `017_draft_autosaves.sql` remain **pending explicit user approval** and a verified backup branch.
- Production hardening (`COOKIE_SECURE=true`, explicit HTTPS `CORS_ORIGINS`, `RATE_LIMIT_BACKEND=postgres`) must be applied in the production deployment environment only.
