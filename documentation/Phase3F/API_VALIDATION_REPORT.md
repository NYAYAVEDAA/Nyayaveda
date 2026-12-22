# NYAYAVEDA — Phase 3F: API Validation Report

## OpenAPI Surface Inspection
- **Total paths:** `183`
- **Total HTTP operations:** `216`
- **By Prefix:**
  - `/api/v1/admin`: 11 | `/api/v1/agents`: 7 | `/api/v1/auth`: 13 | `/api/v1/cases`: 4 | `/api/v1/compliance`: 10
  - `/api/v1/consultations`: 21 | `/api/v1/discovery`: 1 | `/api/v1/documents`: 10 | `/api/v1/drafts`: 15 | `/api/v1/evidence`: 2
  - `/api/v1/firms`: 6 | `/api/v1/knowledge`: 19 | `/api/v1/lawyers`: 4 | `/api/v1/multilingual`: 2 | `/api/v1/notes`: 4
  - `/api/v1/onboarding`: 6 | `/api/v1/orchestrator`: 7 | `/api/v1/rag`: 3 | `/api/v1/reports`: 4 | `/api/v1/system`: 4
  - `/api/v1/workflow`: 28 | `/health`: 1 | `/health/ready`: 1

## Input Validation & Error-Sanitization Checks
| Check | Endpoint | Expected | Actual |
|---|---|---|---|
| Invalid entity ID | `GET /api/v1/cases/999999` | `404` | **404 (PASS)** |
| Missing required fields | `POST /api/v1/cases` `{}` | `422` | **422 (PASS)** |
| Malformed email + password echo check | `POST /api/v1/auth/register` | `422`, password stripped | **422, password NOT echoed (PASS)** |
| Unresolved draft placeholders on approval | `POST /api/v1/drafts/{id}/review` | `422` | **422 (PASS)** |
| Stale autosave revision | `PUT /api/v1/drafts/{id}/autosave` | `409` | **409 (PASS)** |
| Duplicate SHA-256 upload | `POST /api/v1/documents/case/{cid}/upload` | `409` | **409 (PASS)** |
| Payload size limit | HTTP middleware `MAX_REQUEST_SIZE_BYTES` (`12 MiB`) | `413` | Configured in `app/main.py:302` |
| Security headers & `no-store` | Middleware `app/main.py:319-331` | Present | **PASS** |
| Dangerous pattern scan (`eval`/`exec`/`pickle`/`subprocess`/`shell=True`/`verify=False`) | `backend/app/**/*.py` | 0 hits | **0 hits (PASS)** |
| Dynamic SQL `text(f...)` scan | `backend/app/**/*.py` | 0 user-input sinks | **0 user-input sinks (2 safe DDL lines only)** |

## Observation
- No custom catch-all unhandled-exception JSON handler is registered in `app/main.py`, so unexpected 500s fall back to Starlette/FastAPI's standard non-debug plain-text 500 response (no stack trace leaked when `debug=False`).
