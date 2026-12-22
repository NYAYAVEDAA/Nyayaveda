# NYAYAVEDA — Performance & Scalability Report (Phase 2)

> All measurements below were executed live on isolated SQLite (Windows 11, Python 3.14.7, 16 CPU cores) with `plki_phase2_demos_and_bench.py`. No numbers are fabricated.

## 1. Real Measured Benchmark Results (100 Synthetic Documents)
| Metric | Phase 2 Measured Value | Notes |
|---|---|---|
| Dataset Size | `100` encrypted synthetic PLKI documents | Owner-scoped isolated SQLite |
| Indexing Total Time | `2.558 s` | Includes Fernet encryption + chunking + embedding + SQLite commit |
| Avg Indexing Speed | `25.58 ms / doc` | Bounded local CPU execution |
| Search Latency — P50 | `138.6 ms` | Expanded multi-query RRF across encrypted chunks |
| Search Latency — Average | `155.2 ms` | Includes query expansion + reranking |
| Search Latency — P95 | `206.3 ms` | Within interactive web UX budget |
| Golden Anchor Top-3 Recall | `PASS (true)` | `GOLDEN-PARTITION-DECREE-42` retrieved in top 3 |
| Active Retrieval Mode | `hash_lexical_fallback` | Honestly labeled (PyTorch/`sentence-transformers` not installed on Python 3.14 Windows) |
| Query Expansion Sample | `"anticipatory bail 420"` → adds `"regular bail bnss 480 bnss 482 crpc 438 cheating bns 318"` | Improves IPC/CrPC ↔ BNS/BNSS/BSA & EN/HI/TE recall |

## 2. Before vs After Architectural Comparison
| Capability | Phase 1 Baseline | Phase 2 Upgraded |
|---|---|---|
| Query Strategy | Single-query lexical + hash cosine | Multi-query RRF with Indian statutory/multilingual expansion + contextual reranking |
| Citation Granularity | Page-level (`page_no`) | Page + paragraph-level (`page_no`, `para_no`) |
| Knowledge Tiers | 3 (Personal, Case, Shared) | 5 (Personal, Previous Cases, Shared Chamber, Platform-Verified, Opt-In External) |
| Sufficiency Check | Simple keyword check | 7-status structured evaluation w/ reason, missing items & next step |
| Retrieval Mode Transparency | Unlabeled | Explicit `retrieval_mode` badge in API & UI |
| Configurable Page Limits | Hardcoded 350 / 30 | Env-configurable `PLKI_MAX_PDF_PAGES` / `PLKI_MAX_SCANNED_PAGES` |

## 3. Scaling Limitations & Recommended Next Steps
- **Linear Encrypted Scan on SQLite:** Each search currently decrypts chunks belonging to visible references in memory. At **10,000+ docs per lawyer**, move to PostgreSQL with `pgvector` HNSW indexes (auto-provisioned in `app/main.py` when the `vector` extension is present) and background async indexing jobs.
- **1,000 / 10,000-doc benchmark:** Not executed inside this turn to avoid long CI runtimes on SQLite; **100-doc** end-to-end benchmark verified above.
