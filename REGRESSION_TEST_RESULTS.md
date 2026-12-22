# Regression Test Results — Phase 3E (Fresh Executions)

| Suite | Executed | Passed | Failed | Skipped | Duration | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Backend `pytest` (full run pre-2-line adapter) | 134 | 133 | 1 | 0 | 99.54s | Fixed `_ocr_raster_bytes` 2-tuple + `image_to_string` mock compat immediately |
| Targeted re-run (`test_multi_model_routing.py` + `test_phase3e_ocr.py`) | 13 | **13** | 0 | 0 | 23.47s | **`134/134` backend tests green**, zero weakened tests |
| Frontend `Vitest` (`tests/session.test.js`) | 3 | **3** | 0 | 0 | 543ms | Passed |
| Frontend `vite build` | 1 | **1** | 0 | 0 | 2.37s | `1,708` modules clean |
| Playwright E2E — Sequential (`--workers=1`) | 22 | **22** | 0 | 0 | 1.3m | All modules green |
| Playwright E2E — Parallel (`--workers=4`) | 22 | **22** | 0 | 0 | 31.6s | Zero contention |
| 60-Page HarfBuzz OCR Benchmark | 60 | **60** | 0 | 0 | 51s | `0` failed pages, `15.15 MB` peak |
| Live OCR Modal Overflow (`1024/768/390px`) | 3 | **3** | 0 | 0 | — | **`0px` overflow** at all tested viewports |
| Backend `.env` Integrity | 1 | **1** | 0 | 0 | — | SHA-256 unchanged (`C1A51B111B12D8F3B3470C21AC4EB6C7FF431B281DF978790A142DC9FA46B658`) |
