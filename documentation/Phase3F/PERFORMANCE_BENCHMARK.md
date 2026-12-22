# NYAYAVEDA — Phase 3F: Performance Benchmark

## Test Environment
- **Isolation:** Local SQLite (`tmp_root/p3f.db`), FastAPI `TestClient`, in-process Python `3.14.7`.
- **Dataset Size:** **10** synthetic user accounts (`13` total rows incl. auth-test users), **55** cases, **21** PLKI references, **2** uploaded documents, **4** drafts, **6** draft versions, **1** autosave.
- **Peak Traced Python Heap (`tracemalloc`):** **1.49 MB**.

## Measured Latencies (`phase3f_comprehensive_audit.py`)
| Operation | Runs | Avg (ms) | P50 (ms) | P95 (ms) | Assessment |
|---|---:|---:|---:|---:|---|
| `GET /api/v1/cases` (`case_list`) | 10 | 23.6 | 17.1 | 42.1 | Fast |
| `POST /api/v1/cases` (`case_create`) | 5 | 35.1 | 21.5 | 43.0 | Fast |
| `PUT /api/v1/drafts/{id}/autosave` (`autosave`) | 3 | 26.1 | 25.5 | 25.5 | Fast (incl. Fernet encryption) |
| `POST /api/v1/drafts/cases/{id}/generate` (`draft_generate`) | 3 | 100.2 | 87.6 | 87.6 | Responsive (full specialized composition) |
| `POST /api/v1/knowledge/search` (`plki_search`) | 10 | **360.7** | **354.2** | **394.2** | **Moderate — optimization candidate at scale** |

## Prior Phase 3E OCR Benchmark Reference (Previously Verified)
- 60-page HarfBuzz-shaped synthetic PDFs: `0` failed, **0.294s avg / 0.365s P95**, `15.15 MB` peak (`EN 100.0%`, `TE 97.72%`, `HI 99.63%`, `Mixed 95.0%`, legal fields `73/75 (97.3%)`).

## Analysis & Scaling Notes
- `plki_search` (~`360 ms` avg across 21 references) reflects per-request in-process hybrid scoring (`hash_lexical_fallback` + BM25) over decrypted/parsed chunks on SQLite. Completely usable for solo advocates and small chambers (<100 refs), but scaling to thousands of large law books should migrate to PostgreSQL `pgvector` + GIN `tsvector` + indexed chunk vectors (already schema-provisioned in `app/main.py:201-220`!).
- These benchmarks are single-process local SQLite measurements and do **not** represent multi-user PostgreSQL/Neon network latency.
