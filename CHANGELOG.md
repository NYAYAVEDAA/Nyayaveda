# CHANGELOG — NYAYAVEDA

## Phase 2 — Advanced Personal Legal Knowledge Intelligence (2026-12-19)
### Added
- Centralized 5-level `plki_orchestrator.py` (Personal → Previous Cases → Shared Chamber → Verified Legal Knowledge → Opt-in External).
- 7-status Knowledge Sufficiency Engine (`sufficient`, `partially_sufficient`, `insufficient`, `potentially_outdated`, `conflicting_references`, `additional_facts_required`, `professional_verification_required`).
- Revision-pinned `plki_case_approvals` gate fixing `draft_contains_plki_judgment = false`.
- Additive SQL migration `backend/migrations/016_plki_advanced.sql` and ORM models (`CaseApproval`, `VerifiedAuthority`, `ResearchHistory`, `Bookmark`, `DraftingStyle`, `Grant.expires_at`).
- Dynamic `external_research_service.py` (14 legal domains, PII stripper, official-domain priority, SSRF-guarded `lxml` extraction, TTL cache, retries, rate limiting).
- Consent-gated `drafting_style_service.py` (structural profile only — zero client data leakage).
- `citation_validation_service.py` for `[S#]` and reporter citation verification.
- 16 new dedicated petition templates (total **30 templates**, covering all 20 requested types) + 4 drafting modes + `KnowledgeOptions`.
- New `/knowledge` API endpoints: `/stats`, `/templates`, `/external/preview`, `/history`, `/bookmarks`, `/verified`, `/cases/{id}/approvals`, `/styles`, `/{rid}/bookmark`, expiring `expires_in_days` on share.
- Upgraded `KnowledgePage.jsx` & `CaseDraftingNotesTabs.jsx` preserving all Phase 1 quick actions and dashboard card.
- Comprehensive `backend/tests/test_plki_phase2_acceptance.py` suite.

### Fixed
- **Live Revocation Security Fix:** `AIRun.input_ref` now stores `approved_plki_refs`; `is_user_authorized_for_run()` enforces live approval & visibility checks so revoking an approval immediately invalidates cached agent outputs.
- **Query Expansion & Verified Baseline Relevance:** Matched `INDIAN_LEGAL_KNOWLEDGE` only against original user query terms rather than coarse domain labels.
- **Playwright Parallel Contention:** Isolated `MultilingualPage` E2E test with its own registered advocate account.
- **Registration Rate Limiting:** Added `register:{client_host}` check in `auth_service.py`.

## Phase 1 & Phase 3 Hardening (Prior Milestones)
- Removed all Redis dependencies; implemented atomic PostgreSQL/memory rate limiter (`015_rate_limits.sql`).
- Added pure-Pillow OCR deskew preprocessing for 7 languages (English, Telugu, Hindi, Tamil, Kannada, Malayalam, Bengali).
- Added Fernet `DATA_ENCRYPTION_PREVIOUS_KEYS` rotation support.
- Added permanent `My Legal Knowledge` Practice tools card and 8 quick actions.
