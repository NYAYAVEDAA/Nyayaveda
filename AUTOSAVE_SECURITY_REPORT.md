# Encrypted Backend Autosave Security Report — Phase 3C

## Problem Solved
Phase 3A temporarily persisted confidential working drafts in browser `localStorage` as plaintext. In Phase 3C, persistent working autosaves moved exclusively to an **encrypted, per-user backend table** (`draft_autosaves`).

## Architecture & Controls
- **Migration:** `backend/migrations/017_draft_autosaves.sql` (additive & reversible; NOT yet applied to live Neon PostgreSQL).
- **ORM Model:** `DraftAutosave` in `backend/app/db/models/ai.py` (`UNIQUE(draft_id, owner_id)`).
- **Encryption at Rest:** Content is encrypted via `encrypt_text()` (Fernet symmetric encryption using `DATA_ENCRYPTION_KEY`) before database storage; verified in `test_encrypted_backend_autosave_isolation_conflict_and_versions` that raw plaintext secret markers do NOT exist in `draft_autosaves.encrypted_content`.
- **Immutable Version Separation:** Autosaves NEVER overwrite `ai_drafts` or immutable `draft_versions` rows and NEVER invalidate or alter approved versions until the advocate explicitly clicks **Save as New Version** or **Save & Submit for Approval**.
- **Optimistic Concurrency (`409 Conflict`):** Validates both `base_version_number >= draft.current_version` and `expected_revision_seq == row.revision_seq`. Stale concurrent edits fail safely with HTTP `409` instead of silently overwriting newer text.
- **Strict Ownership & Isolation:** Scoped strictly by `(draft_id, owner_id == current_user.user_id)` after passing `_assert_draft_access()`. Cross-user reads/writes return `403`/`404`.
- **Legacy Plaintext Recovery & Purge:** On opening the editor, `CaseDraftingNotesTabs.jsx` detects any legacy `nyaya_draft_autosave_${caseId}_${draftId}` `localStorage` entry and offers a one-time **Recover & Purge Local** or **Purge Local** action. Nothing new is ever written back to `localStorage`.

## API Endpoints
- `GET /api/v1/drafts/{draft_id}/autosave` (returns `200 null` when none exists)
- `PUT /api/v1/drafts/{draft_id}/autosave` (encrypted upsert + `409` conflict guard + audit `AI_DRAFT_AUTOSAVED`)
- `DELETE /api/v1/drafts/{draft_id}/autosave` (cleanup on commit/discard)

## Verification
- Automated test `test_encrypted_backend_autosave_isolation_conflict_and_versions` in `backend/tests/test_phase3c_drafting.py`: **PASSED**.
  - Verified initial `null` fetch, encrypted DB ciphertext check, immutable `DraftVersion` count stayed `1`, decrypted restore, stale `expected_revision_seq=0` → `409 Conflict`, outsider isolation (`403`/`404`), and cleanup delete.
