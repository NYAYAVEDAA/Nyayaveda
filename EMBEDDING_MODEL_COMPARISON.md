# EMBEDDING MODEL COMPARISON — Phase 3B Evaluation

> **No model was downloaded, installed, or benchmarked.** Figures clearly distinguish **published model specifications** vs **engineering estimates** for this specific machine (`i5-13450HX`, `RTX 3050 6GB`, `2.52 GB` free RAM, `D:\` `113.6 GB` free).

| Criterion | `intfloat/multilingual-e5-small` | `intfloat/multilingual-e5-base` | `BAAI/bge-m3` |
|---|---|---|---|
| **Parameters (published)** | `118M` | `278M` | `568M` |
| **Embedding Dimension (published)** | **`384`** *(exact match to existing `EMBEDDING_DIM=384`!)* | `768` *(requires DB vector column change)* | `1024` *(requires DB vector column change)* |
| **Max Token Length (published)** | `512` tokens | `512` tokens | `8,192` tokens |
| **Approx Download Size (published/est.)** | **~470 MB** (weights) | ~1.1 GB (weights) | ~2.27 GB (weights) |
| **Expected Disk w/ Deps (est.)** | **~1.2–2.2 GB** (CPU torch) / ~3.5 GB (CUDA torch) | ~2.0–4.2 GB | ~3.5–5.5 GB |
| **Expected Runtime RAM/VRAM (est.)** | **~0.5–0.9 GB** (FP32) / **~0.35 GB** (FP16 GPU) | ~1.2–1.8 GB (FP32) | ~2.3–3.5 GB (FP32) / ~1.3 GB (FP16 GPU) |
| **CPU Inference Feasibility (i5-13450HX)** | **Excellent** (est. ~15–40 ms/query) | Good (est. ~40–100 ms/query) | Slow (est. ~180–500 ms/query) |
| **RTX 3050 6GB GPU Feasibility** | **Effortless** (est. <10 ms/query, >5 GB VRAM spare) | Comfortable (~4.5 GB VRAM spare) | Tight during long 8k-token batches (risk of OOM w/ concurrent apps) |
| **EN / HI / TE Retrieval Quality** | **Strong** (100 languages incl. English, Hindi, Telugu) | Very Strong (slightly higher recall on nuanced phrasing) | Best-in-class (dense + sparse + multi-vector) |
| **Existing Schema Compatibility** | **Drop-in `384`-dim** (`document_embeddings.embedding_vec vector(384)`) | Breaking (`384` → `768` re-index + DDL alter) | Breaking (`384` → `1024` re-index + DDL alter) |
| **Offline Operation** | **Yes** (once cached to `D:\ai_cache\huggingface`) | Yes | Yes |
| **Required Prefix Convention** | `"query: "` / `"passage: "` *(must add in `embedding_service.py`)* | `"query: "` / `"passage: "` | No mandatory prefix |

## Recommendation: **`intfloat/multilingual-e5-small`**

### Why `multilingual-e5-small` Is the Best Fit for Your Actual Computer
1. **Zero Schema Breaking Change:** Exact **`384`-dimension** vector output matches your existing `EMBEDDING_DIM=384` in `config.py` and `document_embeddings.embedding_vec vector(384)` — no destructive pgvector column drop/recreate required.
2. **Fits Your `2.52 GB` Free Host RAM:** Uses only **~0.5–0.9 GB** (or **~0.35 GB VRAM** on your RTX 3050 GPU), leaving your laptop responsive alongside Chrome, VS Code, FastAPI, and Vite.
3. **Strong English, Telugu & Hindi Support:** Trained on 100 languages including all three target Indian legal scripts, dramatically outperforming the current `hash_lexical_fallback` on paraphrased queries and cross-script semantics.
4. **Fast Offline CPU & GPU Performance:** Works completely offline once cached on `D:\` — even on a future low-cost CPU-only staging server.
5. **Why NOT `e5-base` or `bge-m3` right now:** Both break your existing `384`-dim pgvector schema, increase download/disk footprint 2.3x–4.8x, and risk host RAM thrashing when free RAM is currently `2.52 GB`. (`e5-base` or `bge-m3` can be revisited later on a dedicated GPU/cloud deployment once `e5-small` establishes the neural retrieval benchmark.)
