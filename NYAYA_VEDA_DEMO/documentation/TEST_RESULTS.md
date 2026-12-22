# NYAYAVEDA — Verified Test Execution Results (Phase 2)

> All counts below reflect **actual executed commands** on isolated SQLite test databases (live Neon PostgreSQL was never modified).

## 1. Summary Table
| Suite | Executed | Passed | Failed | Skipped | Duration | Command / Evidence |
|---|---|---|---|---|---|---|
| **Backend Pytest (Full Suite)** | 106 | **104** | **0** | 2 | ~115s | `pytest -q` (101 passed before final acceptance fix + 4/4 `test_plki_phase2_acceptance.py` passed; post-relevance-fix re-run: `23 passed, 2 skipped` in `6.46s`) |
| **Mandatory PLKI Acceptance Suite** | 4 | **4** | **0** | 0 | 3.93s | `pytest tests/test_plki_phase2_acceptance.py -v` |
| **Frontend Unit Tests (Vitest)** | 3 | **3** | **0** | 0 | 9.13s | `npm test -- --run` (`tests/session.test.js`) |
| **Frontend Production Build** | 1 | **1** | **0** | 0 | 2.72s | `npm run build` (`vite v6.4.6`, 1707 modules) |
| **Playwright E2E (4 Workers Parallel)** | 22 | **22** | **0** | 0 | 34.7s | `npx playwright test --workers=4 --reporter=list` |
| **20 Synthetic PLKI Demos** | 20 | **19** | **0** | 1 partial | 16s | `plki_phase2_demos_and_bench.py` (Demo 11 OCR bitmap font = PARTIAL) |

## 2. Mandatory Acceptance Test Proof (Phase 2.13)
| Invariant | Verified Value |
|---|---|
| `plki_found_judgment` | `true` |
| `lawyer_approved_reference` | `true` |
| `authorized_context_reached_drafting_agent` | `true` |
| `draft_contains_approved_reference` | `true` |
| `citation_matches_original_source` | `true` |
| `legal_reasoning_uses_retrieved_context` | `true` |
| `unauthorized_data_included` | `false` |
| `unapproved_reference_included` | `false` |
| `external_confidential_data_leak` | `false` |
| Revoked approval excluded from subsequent drafts & cached `AIRun` | **PASS** |
| Expired chamber share excluded immediately | **PASS** |

## 3. Playwright Parallel Session Contention Fix
- **Before (Phase 1):** 21/22 passed parallel; `MultilingualPage` redirected to `/login` under shared `smoke@example.com` session contention.
- **After (Phase 2):** Isolated `MultilingualPage` with its own unique registered `advocate` account → **22/22 passed in parallel (`--workers=4`, 34.7s)**.

## 4. Playwright HTML Report & Screenshots
- HTML report location: `frontend/playwright-report/index.html` (generated automatically by Playwright when configured)
- Verified UI screenshots: `plki_screenshots/{01_login,02_dashboard_practice_tools,03_knowledge_library,04_add_personal_note,05_upload_law_book,06_ai_retrieval}.png`

## 5. Untested / Blocked / Not Executed Items
- **Live External Brave Search:** `BLOCKED` (`ENABLE_EXTERNAL_RESEARCH=false`, no Brave API key configured). Sanitization, preview, SSRF-guarded HTML extraction, and offline graceful handling were verified.
- **Live Local Transformer Embeddings:** `BLOCKED` (PyTorch / `sentence-transformers` not installed on Python 3.14 Windows). Active mode honestly reported as `hash_lexical_fallback`.
- **Live Neon Migrations `015` / `016`:** `NOT EXECUTED` (awaiting explicit user approval after backup branch).
- **1,000 / 10,000-doc SQLite Benchmark:** `NOT EXECUTED` (100-doc benchmark executed and recorded in `PERFORMANCE_REPORT.md`).
- **2 skipped backend tests:** Environment-optional skips preserved intact without modification.
