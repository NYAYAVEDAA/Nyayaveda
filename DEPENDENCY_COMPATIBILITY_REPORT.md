# DEPENDENCY COMPATIBILITY REPORT — Python 3.14.7 Windows

> Live PyPI metadata queried read-only via `https://pypi.org/pypi/<pkg>/json` on 2026-12-19. **Zero packages installed or downloaded.**

| Package | Latest PyPI Version | `requires_python` | `cp314-win_amd64` Wheels | `cp312-win_amd64` Wheels | Pure Python Wheel | Status on Python `3.14.7` |
|---|---|---|---|---|---|---|
| `torch` | `2.16.0` | `>=3.11` | **`2`** | `1` | `0` | **Compatible** *(verify CPU vs CUDA wheel index size before install)* |
| `sentence-transformers` | `6.3.0` | `>=3.10` | `0` | `0` | **`1`** (`py3-none-any`) | **Compatible** |
| `transformers` | `5.27.1` | `>=3.11.0` | `0` | `0` | **`1`** (`py3-none-any`) | **Compatible** |
| `numpy` | `2.5.5` | `>=3.12` | **`2`** | `1` | `0` | **Compatible** |
| `onnxruntime` | `1.32.0` | `>=3.11` | **`1`** | `1` | `0` | **Compatible** *(lightweight alternative runtime if avoiding full CUDA PyTorch)* |

## Important Existing Environment Findings
- **Active venv:** `D:\final astra\Nyaya_Veda\backend\.venv` (`Python 3.14.7`, Windows `AMD64`).
- **Currently installed:** `fastapi 0.168.3`, `uvicorn 0.58.0`, `SQLAlchemy 2.0.59`, `pydantic 2.14.4`, `pg8000 1.31.8`, `pypdf 7.4.1`, `pypdfium2 4.30.0`, `pytesseract 0.3.13`, `python-docx 1.2.0`.
- **Not yet installed:** `torch`, `sentence-transformers`, `transformers`, `numpy`, `onnxruntime`, `psycopg`.
- **No Python downgrade required** based on PyPI wheel metadata — however, **disk risk remains on `C:\` (`8.8 GB` free)**! Any future install MUST redirect caches to `D:\` (`PIP_CACHE_DIR`, `HF_HOME`, `TORCH_HOME`).
- **Recommended Install Footprint (After User Approval):**
  - *Option A (Lightweight CPU PyTorch — recommended first):* `pip install torch --index-url https://download.pytorch.org/whl/cpu` + `pip install sentence-transformers` (~`1.2–2.0 GB` total including `multilingual-e5-small` weights).
  - *Option B (RTX 3050 CUDA PyTorch):* `torch` CUDA wheel is substantially larger (~`2.5–3.5 GB` download alone); best only if indexing thousands of PDFs locally.
  - **Do NOT install Redis.**
