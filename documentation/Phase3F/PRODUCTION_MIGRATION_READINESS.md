# NYAYAVEDA — Phase 3F: Production Migration Readiness (Read-Only)

> [!IMPORTANT]
> **NO migrations were executed against live Neon PostgreSQL during Phase 3F.** This report is strictly a read-only schema alignment review.

## Existing Migration Files (`backend/migrations/`)
`002_phase2_security_hardening.sql` through `014_private_library.sql` (already applied on Neon per project history), plus **3 pending additive migrations** awaiting explicit approval & verified Neon backup branch before production rollout:

### 1. `015_rate_limits.sql` (484 bytes)
- **Creates:** `rate_limit_buckets (bucket_key VARCHAR(255) PRIMARY KEY, window_start DOUBLE PRECISION, count INTEGER, expires_at DOUBLE PRECISION)` + `ix_rate_limit_buckets_expires_at`.
- **Idempotency / Safety:** `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`. Zero changes to existing tables.
- **Reversibility:** `DROP TABLE IF EXISTS rate_limit_buckets;`
- **Operational Note:** Must be applied **before** switching `RATE_LIMIT_BACKEND=postgres` in multi-worker production. Without it, `app/core/rate_limit.py` logs one warning and silently falls back to per-worker in-memory limiting.
- **Readiness Recommendation:** **APPROVE (additive & safe)**

### 2. `016_plki_advanced.sql` (4,210 bytes)
- **Alters:** `ALTER TABLE plki_grants ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ NULL;`
- **Creates:** `plki_case_approvals`, `plki_verified_authorities`, `plki_research_history`, `plki_bookmarks`, `plki_drafting_styles` + 5 additive indexes (`ix_plki_case_approvals_case_user`, `ix_plki_verified_auth_status_domain`, `ix_plki_research_history_owner`, `ix_plki_bookmarks_owner`, `ix_plki_styles_owner`).
- **Model Alignment:** Verified 1:1 column, FK (`ON DELETE CASCADE` / `SET NULL`), type, and unique-constraint parity against `backend/app/db/models/knowledge.py`.
- **Reversibility:** Additive only; rollback drops the 5 new tables and optional `expires_at` column.
- **Readiness Recommendation:** **APPROVE (additive & safe; take Neon branch backup first)**

### 3. `017_draft_autosaves.sql` (931 bytes)
- **Creates:** `draft_autosaves` (`autosave_id`, `draft_id`, `case_id`, `owner_id`, `base_version_number`, `encrypted_content`, `change_summary`, `revision_seq`, `updated_at`, `uq_draft_autosave_draft_owner`, `ix_draft_autosaves_case_owner`).
- **Model Alignment:** Verified 1:1 parity against `DraftAutosave` in `backend/app/db/models/ai.py:132-157`.
- **Reversibility:** `DROP TABLE IF EXISTS draft_autosaves;` (never touches immutable `draft_versions`).
- **Readiness Recommendation:** **APPROVE (additive & safe)**

## Pre-Rollout Checklist (Deferred Pending User Approval)
1. Create and verify a fresh Neon backup branch.
2. Apply `015_rate_limits.sql`, `016_plki_advanced.sql`, `017_draft_autosaves.sql` in order on a staging branch first.
3. Verify row counts of `users`, `cases`, `documents`, `document_embeddings`, `plki_references`, `plki_editions`, `plki_grants` remain unchanged.
4. Confirm `RATE_LIMIT_BACKEND=postgres` and `/health/ready` report healthy before promoting.
