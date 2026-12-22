# NYAYAVEDA — Phase 2 PLKI Implementation Report

## 1. Executive Summary
Phase 2 resolves the core architectural gap identified by the independent PLKI verification audit:
- **Previous audit finding:** `plki_found_judgment = true`, `draft_contains_plki_judgment = false`
- **Phase 2 verified state (`test_plki_phase2_acceptance.py` & Demo 4):**
  - `plki_found_judgment = true`
  - `lawyer_approved_reference = true`
  - `authorized_context_reached_drafting_agent = true`
  - `draft_contains_approved_reference = true`
  - `citation_matches_original_source = true`
  - `legal_reasoning_uses_retrieved_context = true`
  - `unauthorized_data_included = false`
  - `unapproved_reference_included = false`
  - `external_confidential_data_leak = false`

Additionally, a live revocation defect discovered during Phase 2 acceptance testing was fixed: revoking a PLKI approval now immediately invalidates cached `AIRun` outputs that relied on that reference, even for the case owner/senior lawyer (`is_user_authorized_for_run()` checks `approved_plki_refs`).

## 2. Modified Files
- `backend/app/core/config.py` — Phase 2 feature flags (`ENABLE_VERIFIED_KNOWLEDGE`, `ENABLE_DRAFTING_STYLE_LEARNING`, `ENABLE_CITATION_VERIFICATION`, `ENABLE_LEGAL_AMENDMENT_TRACKING`, `ENABLE_KNOWLEDGE_SUFFICIENCY_CHECK`), `PLKI_MAX_PDF_PAGES`, `PLKI_MAX_SCANNED_PAGES`, `REGISTER_RATE_LIMIT_PER_HOUR`, `local_transformer` provider option.
- `backend/app/main.py` — Safe additive `plki_grants.expires_at` schema extension.
- `backend/app/db/models/knowledge.py` & `backend/app/db/models/__init__.py` — `Grant.expires_at`, `CaseApproval`, `VerifiedAuthority`, `ResearchHistory`, `Bookmark`, `DraftingStyle`.
- `backend/app/services/auth_service.py` — Registration rate limit (`register:{client_host}`).
- `backend/app/services/embedding_service.py` — Honest `get_retrieval_mode_label()` + optional lazy `local_transformer` hook.
- `backend/app/services/knowledge_index.py` — `para_no` chunking, `expand_legal_query()` (IPC/CrPC/IEA ↔ BNS/BNSS/BSA + EN/HI/TE), `content_fingerprint()`, configurable page limits.
- `backend/app/services/knowledge_access.py` — `grant_is_active()` expiry enforcement + `revoke_case_approvals_for_ref()` + `delete_grants_and_approvals()`.
- `backend/app/services/knowledge_search.py` — Delegates to centralized `plki_orchestrator`.
- `backend/app/services/draft_template_service.py` — Expanded to 30 templates covering all 20 requested petition types.
- `backend/app/schemas/rag_draft_report.py` — `DraftDocumentType`, `DraftingMode`, `KnowledgeOptions`.
- `backend/app/agents/llm_helper.py` — Live `approved_plki_refs` revocation check inside `is_user_authorized_for_run()`.
- `backend/app/agents/legal_drafting_agent.py` — `_weave_approved_plki_section()` (`Case Fact → Supporting Evidence → Provision → Approved Authority → Legal Reasoning → Relief`), `_load_approved_style()`, citation validation integration.
- `backend/app/agents/case_understanding_agent.py`, `legal_research_agent.py`, `evidence_mapper_agent.py`, `gap_contradiction_agent.py` — Consume live-authorized approved PLKI context and record `approved_plki_refs`.
- `backend/app/api/v1/knowledge.py` — Added `/stats`, `/templates`, `/external/preview`, `/history`, `/bookmarks`, `/verified`, `/cases/{case_id}/approvals`, `/styles`, `/{rid}/bookmark`, and expiring shares.
- `backend/scripts/test_server.py` — Enabled Phase 2 PLKI flags (kept `ENABLE_EXTERNAL_RESEARCH=false`).
- `frontend/src/pages/KnowledgePage.jsx` & `knowledge.css` — Stats strip, 12+ views, drag-and-drop multi-upload w/ progress %, favorites, expiring shares, case approvals, external query preview, history, verified knowledge, drafting styles. Preserved Phase 1 card & all 8 quick actions.
- `frontend/src/components/CaseDraftingNotesTabs.jsx` — 30 draft types, 4 drafting modes, 6 knowledge selection toggles, style picker, approved references list.
- `frontend/e2e/onboarding_admin_multilingual.spec.js` — Unique advocate account isolation resolving parallel contention.

## 3. Newly Created Files
- `backend/migrations/016_plki_advanced.sql`
- `backend/app/services/plki_orchestrator.py`
- `backend/app/services/external_research_service.py`
- `backend/app/services/drafting_style_service.py`
- `backend/app/services/citation_validation_service.py`
- `backend/tests/test_plki_phase2_acceptance.py`

## 4. Honest Limitations & Pending Items
- **Live Neon DB:** `015_rate_limits.sql` & `016_plki_advanced.sql` are NOT yet applied to Neon (awaiting explicit approval).
- **Neural Embeddings:** Running `hash_lexical_fallback` honestly labeled (PyTorch/`sentence-transformers` not installed on Python 3.14 Windows).
- **Live External Research:** Disabled by default (`ENABLE_EXTERNAL_RESEARCH=false`, no Brave API key configured); sanitization, preview, SSRF-guarded extraction, caching, and offline fallback are implemented and tested.
