# HARDWARE CAPABILITY REPORT — Phase 3B Evaluation (Read-Only)

> Measured directly from this Windows machine on 2026-12-19 (`winreg`, `GlobalMemoryStatusEx`, `shutil.disk_usage`, `nvidia-smi`). **Zero models or packages were downloaded or installed.**

## 1. Actual Measured Specifications
| Component | Measured Value | Practical Impact |
|---|---|---|
| **Operating System** | `Windows-11-10.0.26300-SP0` (`AMD64`) | Modern Windows 11 64-bit |
| **CPU** | `13th Gen Intel(R) Core(TM) i5-13450HX` (**16 logical threads**) | Strong modern CPU for batched inference if needed |
| **Total RAM** | **`15.69 GB`** | Adequate for small/base multilingual models |
| **Available RAM (at probe time)** | **`2.52 GB` free (`83%` memory load)** | **Tight headroom** while browser/IDE/servers are open! Avoid multi-GB RAM models |
| **Dedicated GPU** | **`NVIDIA GeForce RTX 3050 6GB Laptop GPU`** | **Excellent news!** Hardware CUDA acceleration is possible |
| **GPU VRAM** | **`6,144 MiB` total / `6,001 MiB` free** (`Driver 616.87`) | Comfortably fits `e5-small` (~0.5 GB) or `e5-base` (~1.1 GB) in FP16/FP32, tight for `bge-m3` |
| **Integrated GPU** | `Intel(R) UHD Graphics` | Fallback display adapter |
| **Disk `C:\`** | `181.5 GB` total / **`8.8 GB` free** | **CRITICAL CONSTRAINT:** Never store PyTorch/HuggingFace caches on `C:\`! |
| **Disk `D:\`** | `170.9 GB` total / **`113.6 GB` free** | **Store venv, `PIP_CACHE_DIR`, `HF_HOME`, and models on `D:\` only!** |
| **Python & Venv** | `Python 3.14.7` (`D:\final astra\Nyaya_Veda\backend\.venv`) | Only Python detected (`py -0p` found no other global Python) |
| **Redis** | Not installed (`False`) | Zero Redis — compliant with architecture rules |

## 2. Key Operational Constraints Discovered
1. **`C:\` has only `8.8 GB` free.** Before any future model installation, set:
   - `HF_HOME=D:\ai_cache\huggingface`
   - `TORCH_HOME=D:\ai_cache\torch`
   - `PIP_CACHE_DIR=D:\ai_cache\pip`
2. **System RAM is at `83%` (`2.52 GB` free)** during active dev sessions. Selecting a compact model (`multilingual-e5-small`) — optionally running on the `6 GB` RTX 3050 GPU (leaving host RAM untouched!) — is dramatically safer than `bge-m3`.
3. **Python `3.14.7` is compatible** with the latest PyPI binary wheels checked today (see `DEPENDENCY_COMPATIBILITY_REPORT.md`).
