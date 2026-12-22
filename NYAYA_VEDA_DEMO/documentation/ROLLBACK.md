# NYAYAVEDA — Backup & Rollback Guide

## 1. Source-Code Backup Created Before Phase 2
- **Backup Archive:** `Nyaya_Veda_Phase1_Backup.zip` (292 source files, `7,087 KB`; excludes `.env`, secrets, databases, `node_modules`, and `.venv`).
- **Location:** Conversation scratch folder (`scratch/Nyaya_Veda_Phase1_Backup.zip`).

## 2. Reverting Application Code
If any Phase 2 module needs to be rolled back:
1. Stop running FastAPI / Vite processes.
2. Restore affected files from `Nyaya_Veda_Phase1_Backup.zip` (do NOT overwrite `backend/.env` unless intentionally changing flags).
3. Restart backend and frontend; run `pytest -q` and `npm test -- --run`.

## 3. Disabling New Features Instantly (Zero Code Rollback)
Set any feature flag in `backend/.env` to `false` and restart:
- `ENABLE_KNOWLEDGE_DRAFTING=false` (reverts drafts to exclude PLKI references)
- `ENABLE_VERIFIED_KNOWLEDGE=false` (hides Priority 4 baseline/DB authorities)
- `ENABLE_DRAFTING_STYLE_LEARNING=false` (disables structural style extraction)
- `ENABLE_EXTERNAL_RESEARCH=false` (blocks all external web research)

## 4. Database Rollback for Additive Migrations
All Phase 2 schema changes are strictly additive. If ever needed on a **staging** database (never run destructive SQL on production without a verified backup branch):
```sql
-- Rollback 016_plki_advanced.sql (ONLY on non-production or after backup)
DROP TABLE IF EXISTS plki_drafting_styles;
DROP TABLE IF EXISTS plki_bookmarks;
DROP TABLE IF EXISTS plki_research_history;
DROP TABLE IF EXISTS plki_verified_authorities;
DROP TABLE IF EXISTS plki_case_approvals;
ALTER TABLE plki_grants DROP COLUMN IF EXISTS expires_at;

-- Rollback 015_rate_limits.sql
DROP TABLE IF EXISTS rate_limits;
```
**Live Neon Safety:** Neither `015_rate_limits.sql` nor `016_plki_advanced.sql` has been executed on live Neon PostgreSQL.
