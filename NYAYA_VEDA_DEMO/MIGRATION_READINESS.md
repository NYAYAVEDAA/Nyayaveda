# PRODUCTION MIGRATION READINESS REPORT (Static Inspection Only)

> **Live Neon PostgreSQL was NOT touched, read, or modified during this task.**

## 1. Migration `015_rate_limits.sql`
- **Purpose:** Atomic fixed-window PostgreSQL rate limiter replacing Redis.
- **Additive & Reversible:** YES (`CREATE TABLE IF NOT EXISTS rate_limits`; rollback is `DROP TABLE IF EXISTS rate_limits`).
- **Dependency:** None (standalone table).
- **Status:** Reviewed & ready (`APPROVE`) — **NOT yet applied to live Neon.**

## 2. Migration `016_plki_advanced.sql`
- **Purpose:** Adds nullable `plki_grants.expires_at` + 5 additive tables (`plki_case_approvals`, `plki_verified_authorities`, `plki_research_history`, `plki_bookmarks`, `plki_drafting_styles`).
- **Dependencies:** Requires `014_private_library.sql` (already applied on live Neon), `users`, `cases`, `firms`.
- **Existing Data Preservation:** YES — zero `DROP`, `DELETE`, `TRUNCATE`, or column type mutations on existing rows.
- **Critical Deployment Order:** Apply `016_plki_advanced.sql` on Neon (after creating a verified backup branch) **BEFORE** deploying/restarting any backend running Phase 2 code pointing at Neon; otherwise ORM queries on `plki_grants` will fail with `UndefinedColumn: plki_grants.expires_at`.
- **Status:** Verified on SQLite; PostgreSQL static inspection clean — **NOT yet applied to live Neon.**
