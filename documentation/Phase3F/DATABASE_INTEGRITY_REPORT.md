# NYAYAVEDA — Phase 3F: Database Integrity Report

## Architecture & Environment Boundary
- **Production Architecture:** PostgreSQL (Neon) with additive SQL migrations (`002`–`017`), SQLAlchemy `2.0.59`, `pg8000` driver.
- **Phase 3F Test Environment:** Strictly isolated temporary SQLite databases (`tmp_root/p3f.db`, test server SQLite, `demo_data/nyaya_demo.db`). **Zero connections to production Neon.**

## Model Inventory (`backend/app/db/models/`)
13 model modules registered in `app.db.models`: `ai.py`, `audit.py`, `case.py`, `communication.py`, `compliance.py`, `consultation.py`, `document.py`, `evidence.py`, `firm.py`, `knowledge.py`, `note.py`, `user.py`, `workflow.py`.

## Key Schema & Relational Integrity Checks Verified
- `FirmMember` uses `role_in_firm` with `UniqueConstraint("firm_id", "user_id")` and index `ix_firm_members_firm_user_status`.
- `CaseMember` enforces `UniqueConstraint("case_id", "user_id")` and index `ix_case_members_case_user_status`.
- `plki_references`, `plki_editions`, `plki_grants` enforce owner/digest uniqueness, edition number uniqueness, and composite `(ref, reader)` PK with `ON DELETE CASCADE`.
- `plki_case_approvals` enforces `uq_plki_case_approval_ref_rev (case_id, ref_id, revision, approved_by)`.
- `plki_bookmarks` enforces `uq_plki_bookmark_owner_ref (owner_id, ref_id)`.
- `draft_autosaves` enforces `uq_draft_autosave_draft_owner (draft_id, owner_id)` and keeps working drafts separate from immutable `draft_versions`.
- Transaction rollback & consistency verified via `134/134` backend `pytest` runs + isolated SQLite `conn.backup()` snapshot check (`users=13, cases=55, documents=2, ai_drafts=4, draft_versions=6, draft_autosaves=1, plki_references=21`).

## Static SQL Injection Audit
Recursive scan of `backend/app/**/*.py` for `text(f...)` found only **2** DDL statements in `app/main.py`:
- Line 166: `ALTER TABLE plki_grants ADD COLUMN expires_at {col_type} NULL` (`col_type` is hardcoded `"TIMESTAMPTZ"` or `"TIMESTAMP"`).
- Line 213: `ALTER TABLE document_embeddings ADD COLUMN embedding_vec vector({int(settings.EMBEDDING_DIM)})` (integer cast from typed setting).
**Zero dynamic user-controlled SQL concatenation sinks identified.**
