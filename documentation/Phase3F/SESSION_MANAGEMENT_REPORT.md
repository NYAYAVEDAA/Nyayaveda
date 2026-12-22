# NYAYAVEDA — Phase 3F: Session Management Report

## Session Architecture
- **Cookie-First Browser Auth (`frontend/src/api/client.js`):** Sends `X-Session-Mode: cookie` with `withCredentials: true`. Zero tokens written to `localStorage` or `sessionStorage` (confirmed by recursive frontend scan).
- **HttpOnly / SameSite / Secure Cookies (`backend/app/api/v1/auth.py:46-78`):**
  - `nyaya_access_token` (`HttpOnly=True`, `path=/`)
  - `nyaya_refresh_token` (`HttpOnly=True`, `path=/api/v1/auth`)
  - `nyaya_csrf_token` (`HttpOnly=False`, double-submit CSRF cookie paired with `X-CSRF-Token`)
- **Cross-Tab Refresh Serialization:** `navigator.locks.request("nyaya-refresh", ...)` prevents concurrent tab refresh races.
- **Server-Side Session Validation (`app/core/permissions.py:117-129`):** Checks `token_version` AND active `UserSession` (`require_session()`), honoring `SESSION_IDLE_MINUTES` (default `30`).

## Live Execution Results (`phase3f_comprehensive_audit.py` + Playwright E2E)
| Scenario | Result |
|---|---|
| `GET /api/v1/auth/sessions` lists active devices with `current` flag | **PASS** |
| `POST /api/v1/auth/logout` returns `204` and clears cookies | **PASS** |
| Access token rejected (`401`) immediately after logout | **PASS** |
| `POST /api/v1/auth/sessions/{id}/revoke` immediately invalidates target device (`401`) | **PASS** |
| Refresh token rotation issues a distinct new refresh token | **PASS** |
| Replaying an already-rotated refresh token returns `401` AND bumps `token_version` (verified live when replay revoked an earlier session token) | **PASS** |
| CSRF validation rejects cookie-auth mutation missing `X-CSRF-Token` (`403`) | **PASS** (Playwright `auth_security.spec.js`) |
| Inactivity warning and automatic browser sign-out | **PASS** (Playwright `dashboard.spec.js`) |
| Session restoration across expired access token | **PASS** (Playwright `session.spec.js`) |

## Residual Notes
- `COOKIE_SECURE` defaults to `False` for local HTTP `127.0.0.1` development and is strictly required to be `True` when `ENVIRONMENT == "production"` (`validate_runtime_security()`).
