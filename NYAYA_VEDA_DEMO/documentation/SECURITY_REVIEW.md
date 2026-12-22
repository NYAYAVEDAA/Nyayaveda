# NYAYAVEDA — Security & Confidentiality Review (Phase 2)

## 1. Key Controls Implemented & Verified
| Control Area | Implementation | Status |
|---|---|---|
| **Authentication & Sessions** | JWT access + rotating refresh tokens, HttpOnly/SameSite/Secure cookie enforcement in production, device session revocation, CSRF header check. | Verified (`test_device_privacy.py`, `test_phase3_hardening.py`) |
| **Rate Limiting (Zero Redis)** | Fixed-window atomic limiter (`memory` dev / `postgres` via `015_rate_limits.sql`). Registration rate limit added to `auth_service.py` (`REGISTER_RATE_LIMIT_PER_HOUR=120`). | Verified |
| **Encryption at Rest** | Fernet encryption for PLKI editions, chunks, pages, notes, and research history; `DATA_ENCRYPTION_PREVIOUS_KEYS` rotation support; dedicated `DATA_ENCRYPTION_KEY` required in production. | Verified |
| **Lawyer-Level Isolation** | `visible()` & `get_ref()` enforce owner-only access unless an active, non-expired `Grant` exists in an active firm with active memberships. | Verified (Demo 10 + acceptance suite) |
| **Live Revocation Enforcement** | **Critical Phase 2 Fix:** `AIRun.input_ref` records `approved_plki_refs`. `is_user_authorized_for_run()` re-verifies live `CaseApproval` and `visible()` even for case owners/admins — revoking an approval immediately invalidates cached agent outputs. | Verified (`test_plki_phase2_acceptance.py`) |
| **Expiring Chamber Shares** | `plki_grants.expires_at` enforced on every read/search/draft call via `grant_is_active()`. | Verified |
| **Prompt-Injection Defense** | Approved PLKI passages injected into LLM prompts are wrapped in `<untrusted_legal_source>` delimiters with explicit system prompt instructions to treat them as data only. | Implemented |
| **External Privacy Controls** | `ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`, `ALLOW_EXTERNAL_EMBEDDINGS=false`, `ENABLE_EXTERNAL_RESEARCH=false` by default. `sanitize_external_query()` strips emails, phones, Aadhaar, PAN, case/FIR numbers, addresses, INR amounts, and client names before preview/approval. | Verified (Demo 6 + acceptance suite) |
| **SSRF Protection** | `fetch_permitted_official_text()` enforces HTTPS allowlist of official Indian legal domains + `validate_external_url()` + `follow_redirects=False`. | Implemented |
| **Drafting Style Isolation** | `POST /knowledge/styles` rejects without `consent_confirmed=true` and extracts structural conventions only — old client identities never persist or leak. | Verified (Demo 13) |
| **Hallucination / Citation Gate** | `citation_validation_service.validate_draft_citations()` flags unverified reporter citations and `[S#]` markers as `high` hallucination risk. | Verified (Demo 14) |
| **Verified Authority Governance** | Only `admin` can publish `status='verified'` in `plki_verified_authorities`; personal `Reviewed` label remains strictly separate. | Verified (`test_plki_phase2_acceptance.py`) |

## 2. Production Key Provisioning Procedure
Generate a dedicated Fernet key without printing it to logs or committing it to Git:
```powershell
.\backend\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
1. Store the output securely in your secret manager / hosting env as `DATA_ENCRYPTION_KEY`.
2. Back up any existing key before rotation inside `DATA_ENCRYPTION_PREVIOUS_KEYS` (comma-separated).
3. Never regenerate `JWT_SECRET_KEY` or `OTP_PEPPER` without coordinating active session invalidation.

## 3. Remaining Production Blockers (Honest Disclosure)
1. **Live Neon Migrations Pending Approval:** `015_rate_limits.sql` and `016_plki_advanced.sql` are NOT yet applied to live Neon. Do NOT restart a backend configured for Neon on Phase 2 code until approved and applied after a verified backup branch.
2. **Production `backend/.env` Hardening:** Set `ENVIRONMENT=production`, `COOKIE_SECURE=true`, explicit HTTPS `CORS_ORIGINS`, `RATE_LIMIT_BACKEND=postgres`, and dedicated `DATA_ENCRYPTION_KEY`.
3. **Optional Live Neural Embeddings & Brave API:** Currently running local `hash_lexical_fallback` (honestly labeled) and `ENABLE_EXTERNAL_RESEARCH=false` (no Brave API key configured).
