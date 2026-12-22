# NYAYAVEDA — Phase 3F: Dependency Review

## Verification Policy
- Read-only inspection via `pip list --format=json` and `npm list --depth=0 --json` (zero package upgrades, zero installs, zero network vulnerability lookups executed inside offline sandbox).

## Prohibited Package Verification
| Package | Installed? |
|---|---|
| `redis` | **NO (`False`)** |
| `torch` | **NO (`False`)** |
| `sentence-transformers` | **NO (`False`)** |
| `transformers` | **NO (`False`)** |

## Core Backend Dependencies (`backend/requirements.txt` & Installed Venv)
- Web/API: `fastapi 0.168.3`, `starlette 1.11.1`, `uvicorn 0.58.0`, `pydantic 2.14.4`, `pydantic-settings 2.16.4`, `python-multipart 0.0.37`
- Database: `SQLAlchemy 2.0.59`, `alembic 1.20.1`, `pg8000 1.31.8`
- Security/Auth: `bcrypt 5.1.0`, `cryptography 51.0.1`, `PyJWT 2.15.1`, `email-validator 2.4.0`
- Documents/OCR/Fonts: `pypdf 7.4.1`, `pypdfium2 4.30.0`, `python-docx 1.2.0`, `pillow 13.0.0`, `pytesseract 0.3.13`, `reportlab 5.1.3`, `fpdf2 2.9.0`, `uharfbuzz 0.57.0`, `fonttools 4.69.1`
- HTTP/Testing: `httpx 0.29.0`, `pytest 9.2.0`, `socksio 1.0.0`
- **Upstream Warning Observed:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` (test-client only; zero runtime impact; left untouched to avoid speculative installs).

## Core Frontend Dependencies (`frontend/package.json` & Installed)
- Runtime: `react 19.3.1`, `react-dom 19.3.1`, `react-router-dom 7.18.7`, `axios 1.22.0`, `lucide-react 0.469.0`
- Tooling/Tests: `vite 6.4.6`, `tailwindcss 4.3.5`, `@tailwindcss/vite 4.3.5`, `@vitejs/plugin-react 4.7.0`, `vitest 3.2.7`, `@playwright/test 1.66.1`

## Limitations
- Offline sandbox prevents querying live CVE advisories (`pip-audit` / `npm audit`). Operators should run `pip-audit` and `npm audit` in CI before public production deployment.
