# ROLLBACK CHECKPOINT REPORT — Batch 1 (Phase 3A + Phase 3B Eval)

| Checkpoint | Archive Path | Files | Size | `backend/.env` SHA-256 | Notes |
|---|---|---|---|---|---|
| **Pre-Phase-3A Backup** | `scratch/Nyaya_Veda_PrePhase3A_Backup.zip` | `313` | `7,174.1 KB` | `c1a51b111b12d8f3` | Clean snapshot taken immediately before any Phase 3A edits |
| **Phase 3A Verified Checkpoint** | `scratch/Nyaya_Veda_Phase3A_Verified.zip` | `313` | `7,179.0 KB` | `c1a51b111b12d8f3` | Taken after Phase 3A build, Vitest, mobile `0px` overflow fix, and live UI verification |

## Zero-Side-Effect Guarantees Verified
- `backend/.env` SHA-256 unchanged (`c1a51b111b12d8f3`).
- Production Neon PostgreSQL never contacted or modified.
- Redis not installed or referenced.
- Zero AI models or heavyweight Python dependencies downloaded or installed.
- Both local isolated demo servers (`http://127.0.0.1:5173` and `http://127.0.0.1:8000`) remain actively running.

## How to Roll Back Phase 3A
If needed, restore `frontend/src/components/CaseDraftingNotesTabs.jsx` from `Nyaya_Veda_PrePhase3A_Backup.zip`, then run `npm run build` in `frontend/`.
