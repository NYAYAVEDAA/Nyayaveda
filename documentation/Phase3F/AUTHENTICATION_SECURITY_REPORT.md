# NYAYAVEDA — Phase 3F: Authentication Security Report

## Controls Inspected & Verified
| Control | Implementation Location | Live Verification Result |
|---|---|---|
| Password hashing | `bcrypt` via `app/core/security.py` | **PASS** — stored hash differs from plaintext, length > 30 (`password_hashed=true`) |
| Invalid login handling | `POST /api/v1/auth/login` | **PASS** — returns `401 Unauthorized` (`bad_login_401=true`) |
| Invalid / malformed JWT | `get_current_user` in `app/core/permissions.py` | **PASS** — returns `401` (`bad_jwt_401=true`) |
| Unauthenticated protected endpoint | `GET /api/v1/cases` | **PASS** — returns `401` (`unauth_cases_401=true`) |
| Suspended / deactivated account | `User.status != "active"` check in `app/core/permissions.py:123` | **PASS** — returns `403` (`suspended_blocked=true`) |
| Secret omission in 422 errors | `safe_validation_error` in `app/main.py:284` | **PASS** — malformed payload password NOT echoed in response (`validation_hides_password=true`) |
| OTP security & lockout | `app/services/onboarding_service.py` + `e2e/onboarding_admin_multilingual.spec.js` | **PASS** — expiry, max attempts, invalid OTP lockout, duplicate registration handled |
| Rate limiting (no Redis) | `app/core/rate_limit.py` (`memory` or atomic `postgres` upsert) | **PASS** — zero Redis dependency; atomic `ON CONFLICT ... DO UPDATE ... RETURNING count` |
| Production fail-fast validation | `validate_runtime_security()` in `app/core/config.py:181` | **PASS** — enforces HTTPS `CORS_ORIGINS`, `COOKIE_SECURE=true`, distinct `JWT_SECRET_KEY`/`OTP_PEPPER` (>=32 chars), valid `DATA_ENCRYPTION_KEY`, disables `ALLOW_DEV_OTP_PREVIEW` and `dev_sink` |

## Security Headers Verified on `/api/v1/auth/me`
- `X-Content-Type-Options: nosniff` — **PASS**
- `X-Frame-Options: DENY` — **PASS**
- `Referrer-Policy: no-referrer` — **PASS**
- `Content-Security-Policy` present — **PASS**
- `Cache-Control: no-store` on `/api/v1/*` — **PASS**
- `Permissions-Policy: geolocation=(), microphone=(), camera=()` configured in `app/main.py:323`
- `Strict-Transport-Security` added automatically when `ENVIRONMENT == "production"` or scheme is `https`

## Findings & Notes
- **Note (Informational):** Test credentials used for isolated local demos reside strictly in `demo_data/demo_credentials_local.txt` and are never printed in reports or logs.
- **Note (Low — Production Readiness):** Rate-limiting fallback in `app/core/rate_limit.py:60` warns once and degrades to per-worker in-memory limiting if `rate_limit_buckets` is missing; apply migration `015_rate_limits.sql` before setting `RATE_LIMIT_BACKEND=postgres` in multi-worker production.
