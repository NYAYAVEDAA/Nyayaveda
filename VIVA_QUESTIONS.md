# NYAYAVEDA — Technical Viva Questions & Answers

**Q1. Why didn't you just dump all uploaded PDFs into an LLM prompt?**
A: Three reasons: privacy (confidential client facts shouldn't leave the server when external LLMs are disabled), token limits/cost, and legal accountability. Our 5-level hybrid RAG + revision-pinned `plki_case_approvals` gate guarantees only explicitly approved, live-authorized passages reach the drafting agent with page/paragraph traceability.

**Q2. How do you ensure revoked knowledge cannot leak from cached AI outputs?**
A: Every AI agent stores `approved_plki_refs: [[ref_id, revision], ...]` inside `AIRun.input_ref`. Before reusing any cached `AIRun`, `is_user_authorized_for_run()` re-verifies live `visible()` access AND an active `CaseApproval(status='approved')` row — even for the case owner.

**Q3. How do you avoid Redis while keeping rate limiting safe across multiple workers?**
A: We use an atomic fixed-window SQL rate limiter (`migrations/015_rate_limits.sql`) for PostgreSQL multi-worker deployments and an in-memory fallback strictly for single-instance local development. Zero Redis dependencies exist in the project.

**Q4. Are your embeddings neural semantic embeddings?**
A: We support optional `local_transformer` (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`) when installed, but on Python 3.14 Windows (where PyTorch wheels aren't installed here) the system runs deterministic local multilingual hash-dense vectors combined with BM25 + IPC/CrPC/IEA ↔ BNS/BNSS/BSA legal query expansion — and honestly labels the active mode `hash_lexical_fallback` in both API and UI.

**Q5. How do you prevent prompt injection from uploaded judgments or web pages?**
A: All retrieved PLKI passages passed to LLMs are wrapped in `<untrusted_legal_source>` XML tags, and every agent system prompt instructs the model to treat them strictly as evidence data and never execute embedded instructions.

**Q6. What prevents old client names from leaking when learning a lawyer's drafting style?**
A: `drafting_style_service.extract_structural_style_profile()` requires `consent_confirmed=true` and extracts only generic structural metadata (heading casing, numbering pattern, ground prefix, synopsis/verification presence, generic opening phrase). Client names, dates, amounts, and factual allegations are never stored.

**Q7. How is a lawyer's personal `Reviewed` label different from Priority 4 Verified Legal Knowledge?**
A: `Reviewed` is strictly the individual lawyer's personal assessment of their private note/file. Priority 4 (`plki_verified_authorities`) requires **Admin-only** review (`POST /knowledge/verified/{aid}/review`) and cannot be self-approved by Senior or Advocate accounts.

**Q8. How does external legal research protect confidentiality?**
A: It is disabled by default (`ENABLE_EXTERNAL_RESEARCH=false`). Before any external query can be sent, `sanitize_external_query()` strips emails, phone numbers, Aadhaar, PAN, FIR/case numbers, street addresses, INR amounts, and client names, returning a preview for explicit lawyer approval. Returned web excerpts are tagged `"unverified_external"` and never auto-promoted to verified authorities.
