# NYAYAVEDA — Phase 3F: Rollback Guide

## No-ZIP Local Checkpoints (No `.git` Repository Present)
Because `D:\final astra\Nyaya_Veda\` has no `.git` repository and Phase 3F strictly prohibited creating new ZIP archives, recoverable checkpoints are stored as organized local directories outside the project folder:

- **Pre-Audit Checkpoint (Stage 0):** `C:\Users\YATHIPATHI SATHYA\.gemini\antigravity\brain\25f15aa4-2bf1-491c-8c28-20cc082fe26c\scratch\phase3f_checkpoints\stage0_pre_audit\` (`360` files)
- **Final Verified Checkpoint (Stage 4):** `C:\Users\YATHIPATHI SATHYA\.gemini\antigravity\brain\25f15aa4-2bf1-491c-8c28-20cc082fe26c\scratch\phase3f_checkpoints\stage4_final\`

## Preserved Historical ZIP Archives (Untouched)
Eight prior archives remain unchanged in `D:\final astra\` (including `NYAYA_VEDA_AI_PHASE3E_VERIFIED.zip`).

## How to Roll Back Source Files
1. Stop running `demo_server.py` and Vite processes.
2. Copy the target checkpoint directory back over `D:\final astra\Nyaya_Veda\` (excluding `backend\.env`, `demo_data\`, and `node_modules\`).
3. Verify `backend\.env` SHA-256 matches `C1A51B111B12D8F3B3470C21AC4EB6C7FF431B281DF978790A142DC9FA46B658`.
4. Re-run `pytest -q`, `npm test -- --run`, and `npx playwright test --workers=1`.

## Database Rollback (When Future Production Migrations Are Approved)
- `015_rate_limits.sql`: `DROP TABLE IF EXISTS rate_limit_buckets;`
- `016_plki_advanced.sql`: Drop the 5 new tables (`plki_case_approvals`, `plki_verified_authorities`, `plki_research_history`, `plki_bookmarks`, `plki_drafting_styles`) and optionally `ALTER TABLE plki_grants DROP COLUMN IF EXISTS expires_at;`
- `017_draft_autosaves.sql`: `DROP TABLE IF EXISTS draft_autosaves;` (never affects immutable `draft_versions`).
