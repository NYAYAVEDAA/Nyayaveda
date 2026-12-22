# NYAYAVEDA — Commercial Readiness Assessment

## Current Readiness Verdict: **Staging-Ready (with clearly documented Production Checklist)**

### What Is Ready Now
- Complete privacy-first FastAPI + React + PostgreSQL architecture (**zero Redis**).
- Full authentication, rotating refresh tokens, CSRF, HttpOnly cookies, RBAC, audit logging, and Fernet encryption at rest with previous-key rotation.
- Advanced PLKI Phase 2 core: 5-level priority retrieval, 7-status sufficiency engine, revision-pinned case approvals, live `AIRun` revocation enforcement, 30 legal templates, 4 drafting modes, consent-gated structural styles, citation validation, PII-sanitized external query preview, bookmarks, history, stats, expiring shares.
- Verified Tesseract 5.4.0 local OCR with deskew across English + 6 Indic scripts (`tel`, `hin`, `tam`, `kan`, `mal`, `ben`).
- Automated tests green across backend pytest (`104 passed`), Vitest (`3 passed`), Vite production build, and Playwright E2E.

### Mandatory Blockers Before Real-Lawyer Production Launch
1. **Apply approved additive migrations on production Neon** after creating a backup branch: `015_rate_limits.sql` and `016_plki_advanced.sql`.
2. **Production environment hardening:** `ENVIRONMENT=production`, `COOKIE_SECURE=true`, explicit HTTPS `CORS_ORIGINS`, `RATE_LIMIT_BACKEND=postgres`, dedicated `DATA_ENCRYPTION_KEY` stored in a secret manager.
3. **Qualified Legal Validation:** Have licensed advocates review the 30 drafting templates, statutory cross-references (IPC/CrPC/IEA ↔ BNS/BNSS/BSA 2023), and Indic PDF exports before filing any real court instrument.
4. **Enterprise Scale Search (if >10,000 docs/lawyer):** Enable PostgreSQL `pgvector` HNSW indexes + optional `local_transformer` multilingual embeddings on a GPU/Linux Python 3.12 container.
5. **External Research Licensing (optional):** If enabling `ENABLE_EXTERNAL_RESEARCH=true`, provision a licensed Brave Search or official legal database API key.
6. **Legal/Compliance Formalities:** DPDP Act 2023 privacy policy review, SLA/backup drill, incident response plan, and independent penetration test.
