# Remaining Work & Future Scope — Post Phase 3C

## Pending Production Operations (Require Explicit Approval)
1. **Neon PostgreSQL Migrations (after verified backup branch):**
   - `backend/migrations/015_rate_limits.sql`
   - `backend/migrations/016_plki_advanced.sql`
   - `backend/migrations/017_draft_autosaves.sql`
2. **Production Deployment Configuration:**
   - Enable `COOKIE_SECURE=true`, explicit HTTPS `CORS_ORIGINS`, `RATE_LIMIT_BACKEND=postgres`.
   - Rotate / store backups of `DATA_ENCRYPTION_KEY`, `JWT_SECRET_KEY`, and `OTP_PEPPER` safely outside source control.
3. **External Live Legal Research (Disabled):**
   - Requires verified external legal search/reporter API credentials and explicit user authorization before setting `ENABLE_EXTERNAL_RESEARCH=true`.
4. **Phase 3B Neural Semantic Embeddings (Intentionally Postponed):**
   - Current hardware (`i5-13450HX`, `15.69 GB RAM`, `RTX 3050 6 GB`, `Python 3.14.7`) evaluated earlier; recommended model is `intfloat/multilingual-e5-small` (384-dim) when Python wheel compatibility and user approval are ready.
   - Until then, retrieval honestly uses `hash_lexical_fallback` + BM25 + RRF.
5. **Multilingual Legal Drafting Translation:**
   - `explain_draft` supports English, Telugu, and Hindi plain-language summaries locally. Full native Telugu/Hindi court pleading drafting requires a verified multilingual LLM/translation workflow with advocate review.
6. **Live Legal Authority Currency Verification:**
   - Without live court reporter APIs, subsequent overruling/amendment status must be independently checked by counsel prior to filing.
