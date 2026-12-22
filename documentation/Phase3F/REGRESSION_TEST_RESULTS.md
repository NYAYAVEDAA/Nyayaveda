# NYAYAVEDA — Phase 3F: Regression Test Results

Single fresh complete regression run executed after final edits (zero code changes after run).

| Suite | Command | Result | Duration | Notes |
|---|---|---|---|---|
| **Backend `pytest`** | `pytest -q` (with Tesseract 5.4 + 7 packs) | **134 passed, 0 failed** | `139.03s` (`0:02:19`) | 1 upstream `StarletteDeprecationWarning` (`httpx` → `httpx2` in `TestClient`) |
| **Frontend `Vitest`** | `npm test -- --run` | **3 passed, 0 failed** (1 file) | `530ms` | `tests/session.test.js` |
| **Frontend Production Build** | `npm run build` | **PASS** (`1,708` modules) | `2.52s` | Clean Vite 6.4.6 production bundle |
| **Playwright E2E (Sequential)** | `npx playwright test --workers=1` | **22 passed, 0 failed, 0 skipped** | `1.1m` | Full Chromium + live FastAPI/Vite + Tesseract |
| **Playwright E2E (Parallel)** | `npx playwright test --workers=4` | **22 passed, 0 failed, 0 skipped** | `29.5s` | Zero parallel session contention! |
| **Phase 3F Comprehensive Audit** | `phase3f_comprehensive_audit.py` | **40/40 acceptance checks PASS** | `15s` | Auth, RBAC, Sr-Jr, encryption, uploads, OCR, drafting/export, prompt injection, perf, backup |

## Comparison vs Prior Phase 3E Baseline
- Backend pytest: `134/134` (matches baseline `134/134`, 0 regressions)
- Frontend Vitest: `3/3` (matches baseline `3/3`, 0 regressions)
- Production build: PASS (`2.52s`, matches baseline)
- Playwright E2E sequential: `22/22` (matches baseline, 0 regressions)
- Playwright E2E parallel: `22/22` (`29.5s`, faster and 0 contention!)
