# NYAYAVEDA — Phase 3F: Backup & Recovery Report

## Test Execution (Strictly Isolated, Zero ZIPs)
- **Source:** Temporary isolated SQLite database (`tmp_root/p3f.db`) + temporary encrypted `storage/` directory (`phase3f_comprehensive_audit.py`).
- **Backup Method:** SQLite online backup API (`sqlite3.Connection.backup()`) to `backup_restore_test/p3f_backup.db` + `shutil.copytree(storage_dir, bk_storage)`.
- **Production Safety:** Production Neon database and live `backend/.env` were **never** touched.

## Verified Recovery Results
| Check | Result |
|---|---|
| Backup DB file created & non-empty | **PASS** (`sqlite_backup_ok=true`) |
| Encrypted document binary present under restored storage tree (`rglob`) | **PASS** (`encrypted_storage_copied=true`) |
| Restored row counts verified via fresh SQLite connection | **PASS** (`users=13`, `cases=55`, `documents=2`, `ai_drafts=4`, `draft_versions=6`, `draft_autosaves=1`, `plki_references=21`) |
| Temporary test directory cleaned after verification | **PASS** (`temp_cleaned=true`) |

## Production Recovery Procedure (PostgreSQL / Neon)
1. Use Neon branching / PITR snapshots before every migration (`015`, `016`, `017`).
2. Back up encrypted object storage alongside the database snapshot **and** retain `DATA_ENCRYPTION_KEY` + any `DATA_ENCRYPTION_PREVIOUS_KEYS` in a separate secrets manager. Losing the Fernet key renders encrypted documents and autosaves permanently unrecoverable.
3. Periodically run restore drills into a staging branch and verify row counts + sample document decryption.
