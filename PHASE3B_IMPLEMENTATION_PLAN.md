# PHASE 3B — BACKWARD-COMPATIBLE NEURAL SEMANTIC SEARCH PLAN

> **Status: PLAN ONLY.** Zero models installed, zero downloads executed, `hash_lexical_fallback` remains active and honestly labeled until Phase 3B acceptance tests pass.

## 1. Exact Gaps Found in Current Codebase Inspection
1. **`backend/app/services/embedding_service.py` line 260 (`embed_texts`):**
   - Currently handles `provider == "openai_compatible"` and falls straight through to `_embed_local_multilingual_dense` (hash fallback).
   - `_get_local_transformer_model()` exists at line 95, and `get_retrieval_mode_label()` exists at line 85, **but `embed_texts()` does not yet call `_get_local_transformer_model()`!**
   - Also needs **`"query: "` / `"passage: "`** prefix support when `model_name` contains `e5` (required for optimal `multilingual-e5-small` retrieval quality).
2. **`backend/app/services/knowledge_index.py`:**
   - Currently calls `embed(text, DIM=256)`. For `multilingual-e5-small` (`384` dims), switch PLKI chunk dimension cleanly to `get_settings().EMBEDDING_DIM` (`384`) **while storing `embedding_model` and `embedding_dim` per chunk** so old `256`-dim hash chunks remain readable without crashing until re-indexed!
3. **PostgreSQL `pgvector` vs SQLite (Honest Boundary):**
   - `rag_service.py` already detects `pgvector` dynamically (`_pg_has_vector_extension()`, line 72) and syncs `document_embeddings.embedding_vec` (`vector(384)`) when running on PostgreSQL with the `vector` extension.
   - **SQLite does NOT support `pgvector`.** In the isolated SQLite demo, vector similarity will run over L2-normalized dense `384`-dim JSON vectors in Python (fast up to ~1,000–2,000 chunks).
   - Separate **local Docker/PostgreSQL+pgvector** integration testing should be used before ever touching production Neon.

## 2. Step-by-Step Implementation Plan (Upon Approval)
1. Set cache dirs on `D:\` (`PIP_CACHE_DIR`, `HF_HOME`, `TORCH_HOME`) to protect `C:\` (`8.8 GB` free).
2. Install CPU PyTorch (or CUDA if approved) + `sentence-transformers` into `backend\.venv`.
3. Download & verify `intfloat/multilingual-e5-small` once, then support `LOCAL_FILES_ONLY=true` offline mode.
4. Wire `elif provider == "local_transformer":` into `embed_texts()` & `embed_query()` with automatic `"query: "` / `"passage: "` prefixing and **honest fallback** to `hash_lexical_fallback` if unavailable (never mislabeling fallback as neural!).
5. Update `knowledge_index.py` to record `embedding_model` & `embedding_dim` per chunk and support `384`-dim vectors (keeping `256`-dim backward compat for existing encrypted editions).
6. Run **same-dataset v1 (`hash_lexical_fallback`) vs v2 (`neural_local_transformer`) benchmark** across English, Telugu, and Hindi legal queries (measuring Recall@K, MRR, P50/P95 latency, RAM/VRAM).
7. Preserve existing `BM25 + RRF + metadata filtering + permission checks + live revocation` untouched.
8. Gate rollout behind `EMBEDDING_PROVIDER=local_transformer` — instant rollback to `local_multilingual_dense` if any regression occurs.

## 3. Acceptance Criteria Before Calling Neural Search "Operational"
- Actual `384`-dim vectors produced by `intfloat/multilingual-e5-small` verified non-hash & L2-normalized.
- `get_retrieval_mode_label()` returns `"neural_local_transformer"` ONLY when the model is genuinely loaded and encoding queries.
- Improved Recall@3 on paraphrased English, Telugu, and Hindi queries vs `hash_lexical_fallback`.
- Zero regressions across existing pytest, PLKI acceptance (9 invariants + 7 negatives), and Playwright E2E tests.
