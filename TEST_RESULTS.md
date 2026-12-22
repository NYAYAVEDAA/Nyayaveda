# Test Results — Phase 3C Fresh Verification

All tests below were freshly executed after completing Phase 3C Stage 1–3 edits.

## Summary Table
| Suite | Executed | Passed | Failed | Skipped | Duration | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Backend `pytest` (Full w/ Tesseract EN/TE/HI/TA/KN/ML/BN) | 111 | **111** | 0 | **0** | 117.38s | Includes 7 new Phase 3C tests (`test_phase3c_drafting.py`), `test_knowledge.py` OCR tests (0 skipped), `test_court_format.py`, `test_pleadings.py`, `test_phase7_drafting.py`, `test_plki_phase2_acceptance.py` |
| Frontend `Vitest` (`tests/session.test.js`) | 3 | **3** | 0 | 0 | 676ms | Session restoration & expiry unit checks |
| Frontend `vite build` | 1 | **1** | 0 | 0 | 4.81s | Clean production bundle (1,707 modules) |
| Playwright E2E — Sequential (`--workers=1`) | 22 | **22** | 0 | 0 | 1.4m | All modules incl. Auth/RBAC/CSRF/IDOR, Cases/Docs/OCR/RAG, Drafting/Export, Pleadings, PLKI, Admin, Multilingual |
| Playwright E2E — Parallel (`--workers=4`) | 22 | **22** | 0 | 0 | 41.4s | Verified zero parallel-session contention |
| Phase 3C Version A vs B Comparison | 5 | **5** | 0 | 0 | <5s | Side-by-side DOCX exported to `NYAYA_VEDA_DEMO/phase3c_comparisons/` |
| Live Demo Server & Health Probe | 3 | **3** | 0 | 0 | <2s | `/health` 200, `/health/ready` `database=true`, `:5173/login` 200 |

## Minor Benign Teardown Note
- On Windows Python 3.14, pytest's `TemporaryDirectory` cleanup printed a benign `PermissionError: [WinError 32]` on SQLite file unlink **after** exit code `0` (`111 passed`). Zero test failures or hangs occurred.
- Starlette emitted 1 deprecation warning regarding `httpx` with `TestClient`.

## Backend `.env` Integrity
- SHA-256 verified unchanged before and after Phase 3C: `C1A51B111B12D8F3B3470C21AC4EB6C7FF431B281DF978790A142DC9FA46B658`.

## Not Executed / Blocked by Safety Boundaries
- Live Neon PostgreSQL migration tests for `015`, `016`, `017` — intentionally NOT executed (require explicit user approval and verified backup branch).
- Live external LLM / legal research API calls — intentionally disabled (`ENABLE_EXTERNAL_RESEARCH=false`, `ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`).
- Neural embedding benchmarks (Phase 3B) — intentionally postponed to Future Scope.
